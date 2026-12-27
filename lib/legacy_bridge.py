#!/usr/bin/env python3
"""Make an Android 17 (HyperOS 4) system side boot on the Android 11 vendor.

lemonadep's vendor is VNDK 30 / FCM level 5 / sepolicy 30.0 with HIDL HALs and
a 32-bit audio HAL. Android 17 donors no longer carry the pieces that serves:

  VNDK 30 apex, hwservicemanager, 30.0 sepolicy mapping, FCM level 5 matrix,
  a 32-bit runtime, and a vold that understands HIDL boot control.

BrinaOS boots Android 17 on this exact vendor, so its own system/system_ext
images hold a matching copy of every one of them. Nothing is bundled here: each
piece is copied from those images, and only when the donor does not have it, so
an older donor (HyperOS 3) passes through almost untouched.

`hw` below is that unpacked BrinaOS system side; `work` is the port tree.
"""

import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile

from erofs_config import (fc_escape, load_file_contexts, load_fs_config)

HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR_API = "30"
FCM_LEVEL = "5"


class BridgeError(Exception):
    pass


def _read(path):
    # odm links manifests to per-SKU files that only exist on the device
    if os.path.islink(path) and not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def get_prop(path, key):
    if os.path.exists(path):
        for line in _read(path).splitlines():
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip()
    return None


def system_sdk(tree):
    v = get_prop(os.path.join(tree, "system", "system", "build.prop"),
                 "ro.build.version.sdk")
    return int(v) if v and v.isdigit() else 0


def _declared(text):
    """Names a CIL file declares as a type or an attribute."""
    return set(re.findall(r"\((?:type|typeattribute|typealias) ([^\s()]+)\)", text))


def _unmapped(tree, vers, vendor=None):
    """Versioned names (foo_30_0) the vendor uses that no mapping file fills.

    The vendor declares these attributes itself, so an unmapped one still
    compiles; its rules just apply to nothing and the HAL is denied at runtime.
    """
    tag = re.escape("_" + vers.replace(".", "_"))
    hals, maps = vendor or tree, ""
    text = "".join(_read(f) for part in ("vendor", "odm")
                   for f in glob.glob(os.path.join(hals, part, "etc/selinux/*.cil"))
                   if "debug" not in os.path.basename(f))
    for part in ("system/system", "system_ext", "product"):
        f = os.path.join(tree, part, "etc/selinux/mapping/%s.cil" % vers)
        maps += _read(f) if os.path.exists(f) else ""
    used = set(re.findall(r"[^\s()]+%s(?=[\s()])" % tag, text))
    return used - set(re.findall(r"\(typeattributeset ([^\s()]+%s) " % tag, maps))


class Bridge:
    def __init__(self, work, hw, log):
        self.work, self.hw, self.log = work, hw, log
        self.sdk, self.hw_sdk = system_sdk(work), system_sdk(hw)
        self.cfg, self.hwcfg = {}, {}

    # ------------------------------------------------------------ config I/O
    def _cfg(self, tree, cache, part):
        if part not in cache:
            base = os.path.join(tree, "config", part)
            fs, order = load_fs_config(base + "_fs_config")
            _lines, fc = load_file_contexts(base + "_file_contexts")
            cache[part] = {"fs": fs, "order": order, "fc": fc}
        return cache[part]

    def label(self, rel, label, mode="0644", gid="0"):
        """Pin owner/mode/label for work/<rel> (rel starts with the partition)."""
        c = self._cfg(self.work, self.cfg, rel.split("/")[0])
        if rel not in c["fs"]:
            c["order"].append(rel)
        c["fs"][rel] = ["0", gid, mode]
        c["fc"]["/" + rel] = "%s u:object_r:%s:s0" % (fc_escape("/" + rel), label)

    def save(self):
        for part, c in self.cfg.items():
            base = os.path.join(self.work, "config", part)
            _write(base + "_fs_config",
                   "".join(" ".join([k] + c["fs"][k]) + "\n" for k in c["order"]))
            _write(base + "_file_contexts",
                   "".join(line + "\n" for line in c["fc"].values()))
        self.cfg.clear()

    # --------------------------------------------------------------- grafting
    def graft(self, rel, required=True, overwrite=False):
        """Copy hw/<rel> with its ownership, mode and SELinux label."""
        src, dst = os.path.join(self.hw, rel), os.path.join(self.work, rel)
        if not os.path.lexists(src):
            if required:
                raise BridgeError("the ColorOS side has no /%s to graft" % rel)
            return False
        if os.path.isdir(src) and not os.path.islink(src):
            self._copy_cfg(rel)
            os.makedirs(dst, exist_ok=True)
            for name in sorted(os.listdir(src)):
                self.graft(rel + "/" + name, required, overwrite)
            return True
        if os.path.lexists(dst):
            if not overwrite:
                return False
            os.remove(dst)
        parent = os.path.dirname(rel)
        while parent and not os.path.isdir(os.path.join(self.work, parent)):
            self._copy_cfg(parent)
            parent = os.path.dirname(parent)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst, follow_symlinks=False)
        self._copy_cfg(rel)
        return True

    def _copy_cfg(self, rel):
        part = rel.split("/")[0]
        theirs = self._cfg(self.hw, self.hwcfg, part)
        ours = self._cfg(self.work, self.cfg, part)
        if rel in theirs["fs"]:
            if rel not in ours["fs"]:
                ours["order"].append(rel)
            ours["fs"][rel] = theirs["fs"][rel]
        if "/" + rel in theirs["fc"]:
            ours["fc"]["/" + rel] = theirs["fc"]["/" + rel]

    def w(self, *p):
        return os.path.join(self.work, *p)

    # ------------------------------------------------------------------ steps
    def vndk(self):
        apex = "system_ext/apex/com.android.vndk.v%s.apex" % VENDOR_API
        if os.path.exists(self.w(apex)):
            self.log("      VNDK %s: donor ships it" % VENDOR_API)
        else:
            self.graft(apex)
            self.log("      VNDK %s: grafted the apex" % VENDOR_API)

        # linkerconfig and libvintf both want the version declared as well.
        path = self.w("system_ext/etc/vintf/manifest.xml")
        have = "".join(_read(p) for p in (
            path, self.w("system/system/etc/vintf/manifest.xml")) if os.path.exists(p))
        if re.search(r"<vendor-ndk>\s*<version>%s</version>" % VENDOR_API, have):
            return
        entry = ("    <vendor-ndk>\n        <version>%s</version>\n"
                 "    </vendor-ndk>\n" % VENDOR_API)
        if os.path.exists(path):
            text = _read(path)
            if "</manifest>" in text:
                text = text.replace("</manifest>", entry + "</manifest>")
            else:  # self-closing <manifest ... />
                text, n = re.subn(r"(<manifest\b[^>]*?)\s*/>",
                                  lambda m: m.group(1) + ">\n" + entry + "</manifest>", text)
                if not n:
                    raise BridgeError("cannot parse " + path)
        else:
            text = '<manifest version="1.0" type="framework">\n%s</manifest>\n' % entry
        _write(path, text)
        self.log("      VNDK %s: declared in the framework manifest" % VENDOR_API)

    def hidl(self):
        """Every OPlus/QTI HAL on this vendor registers through hwservicemanager."""
        names = ["system_ext/bin/hwservicemanager", "system/system/bin/hwservicemanager"]
        real = [n for n in names if os.path.isfile(self.w(n)) and not os.path.islink(self.w(n))]
        if real:
            self.log("      hwservicemanager: donor ships it")
        else:
            for n in names:
                self.graft(n, overwrite=True)
            self.graft("system_ext/etc/init/hwservicemanager.rc")
            self._needed("system_ext/bin/hwservicemanager")
            self.log("      hwservicemanager: grafted")
        alloc = "system_ext/bin/hw/android.hidl.allocator@1.0-service"
        if not (os.path.exists(self.w(alloc)) or
                os.path.exists(self.w(alloc.replace("system_ext", "system/system", 1)))):
            self.graft(alloc)
            self.graft("system_ext/etc/init/android.hidl.allocator@1.0-service.rc")
            self.graft("system_ext/etc/vintf/manifest/android.hidl.allocator@1.0-service.xml")
            self.graft("system_ext/lib64/hw/android.hidl.memory@1.0-impl.so", required=False)
            self._needed(alloc)
            self.log("      HIDL allocator: grafted")

    def _needed(self, rel):
        """Bring along shared libraries the donor does not have."""
        todo, seen = [os.path.join(self.hw, rel)], set()
        while todo:
            out = subprocess.run(["readelf", "-dW", todo.pop()], check=True,
                                 capture_output=True, text=True).stdout
            for lib in re.findall(r"\(NEEDED\).*\[(.+?)\]", out):
                if lib in seen:
                    continue
                seen.add(lib)
                dirs = ("system/system/lib64", "system_ext/lib64")
                if any(os.path.lexists(self.w(d, lib)) for d in dirs):
                    continue
                for d in dirs:
                    if self.graft(d + "/" + lib, required=False):
                        self.log("        + /%s/%s" % (d, lib))
                        todo.append(os.path.join(self.hw, d, lib))
                        break
                else:
                    raise BridgeError("%s needs %s, found on neither side" % (rel, lib))

    def fcm(self):
        rel = "system/system/etc/vintf/compatibility_matrix.%s.xml" % FCM_LEVEL
        if self.graft(rel, required=False):
            self.log("      VINTF: grafted the FCM level %s matrix" % FCM_LEVEL)

    def runtime32(self):
        """The audio HAL is ELF32. Without /system/bin/linker it cannot exec,
        audioserver never comes up and Watchdog reboots system_server forever."""
        if os.path.lexists(self.w("system/system/bin/linker")) and \
                os.path.exists(self.w("system/system/lib/libutils.so")):
            self.log("      32-bit runtime: donor ships it")
            return
        if self.sdk != self.hw_sdk:
            raise BridgeError(
                "the donor is 64-bit only (SDK %d) and the ColorOS side is SDK %d. The "
                "32-bit runtime the audio HAL needs has to match the donor's Android "
                "version; use a BrinaOS build of the same Android version"
                % (self.sdk, self.hw_sdk))
        self.graft("system/system/lib")
        self.graft("system/system/bin/linker")
        # The 32-bit bionic itself lives in this apex. The donor's is 64-bit
        # only, so it is replaced; both come from the same Android release.
        for old in glob.glob(self.w("system/system/apex/com.*android.runtime.*")):
            os.remove(old)
        self.graft("system/system/apex/com.android.runtime.apex", overwrite=True)
        self.log("      32-bit runtime: grafted /system/lib, linker and the runtime apex")
        self.log("        (HALs only; the zygote stays 64-bit, so no 32-bit apps)")

    def boot_marker(self):
        """A17 vold refuses HIDL IBootControl, so no boot is ever marked good and
        the bootloader drops the slot after seven of them."""
        if self.sdk < 37:
            return
        for root in ("vendor", "odm"):
            for f in glob.glob(self.w(root, "etc/vintf/**/*.xml"), recursive=True):
                if re.search(r'format="aidl"[^>]*>\s*<name>android\.hardware\.boot<', _read(f)):
                    return
        self.graft("system/system/bin/bootctl_hidl")
        self.graft("system/system/etc/init/brina_mark_boot.rc")
        self.log("      boot control: grafted the HIDL mark-boot-successful helper")

    def kernel_and_qti(self):
        if self.sdk < 37:
            return
        def patch(tool, rel, ok):
            path = self.w(rel)
            if not os.path.exists(path):
                return
            p = subprocess.run([sys.executable, os.path.join(HERE, tool), path],
                               capture_output=True, text=True)
            if p.returncode == 0:
                self.log("      %s: %s" % (os.path.basename(rel), ok))
            elif p.returncode != 2:   # 2 = nothing to patch
                self.log("      WARNING: %s not patched: %s"
                         % (rel, (p.stderr or p.stdout).strip()))
        patch("patch_netd_spawn_cloexec.py", "system/system/bin/netd",
              "hotspot works without close_range")
        for lib in ("libupdateprof.qti.so", "libtrigger-handler.so"):
            path = self.w("system_ext/lib64", lib)
            if os.path.exists(path) and b"qspmhal" in open(path, "rb").read():
                patch("patch_qspm_waitforservice.py", "system_ext/lib64/" + lib,
                      "no longer blocks on the AIDL qspmhal")

    def omapi(self):
        """SecureElement crash-loops when no VINTF manifest declares its service."""
        if not glob.glob(self.w("system*/**/SecureElement.apk"), recursive=True):
            return
        for part in ("system/system", "system_ext", "product", "vendor", "odm"):
            for f in glob.glob(self.w(part, "etc/vintf/**/*.xml"), recursive=True):
                if "compatibility_matrix" not in f and "android.se.omapi" in _read(f):
                    return
        rel = "system_ext/etc/vintf/manifest/android.se.omapi.xml"
        _write(self.w(rel), '<manifest version="1.0" type="framework">\n'
               '    <hal format="aidl">\n        <name>android.se.omapi</name>\n'
               '        <fqname>ISecureElementService/default</fqname>\n'
               '    </hal>\n</manifest>\n')
        self.label(rel, "system_file")
        self.log("      VINTF: declared android.se.omapi")

    # ---------------------------------------------------------------- SELinux
    def sepolicy_mapping(self):
        """Give the donor policy a valid 30.0 mapping.

        init compiles plat + mapping/30.0.cil + vendor CIL on every boot of a
        mixed system/vendor pair; a missing mapping or a single unresolved name
        means no policy and a reset in first stage init.

        The ColorOS mapping names types only the ColorOS policy defines, and the
        vendor policy also uses some of them directly (system_oplus_radio_prop).
        Any the donor lacks are declared next to the mapping.
        """
        vers = _read(self.w("vendor/etc/selinux/plat_sepolicy_vers.txt")).strip()
        name = "mapping/%s.cil" % vers
        sysdir = "system/system/etc/selinux"
        policies = [sysdir, "system_ext/etc/selinux", "product/etc/selinux",
                    "vendor/etc/selinux", "odm/etc/selinux"]
        source = self._statements(name)
        target = "%s/%s" % (sysdir, name)

        def donor_text(skip=None):
            text = []
            for d in policies:
                for f in glob.glob(self.w(d, "*.cil")):
                    if "debug" not in os.path.basename(f):
                        text.append(_read(f))
                f = self.w(d, name)
                if os.path.exists(f) and f != skip:
                    text.append(_read(f))
            return "\n".join(text)

        vendor = "\n".join(_read(f) for d in policies[3:]
                           for f in glob.glob(self.w(d, "*.cil"))
                           if "debug" not in os.path.basename(f))
        path = self.w(target)
        fresh = not os.path.exists(path) or not os.path.getsize(path)
        others = _declared(donor_text(skip=path))
        if fresh:
            body = list(source)
        else:
            wanted = _unmapped(self.work, vers)
            body = [s for s in source
                    if (m := re.match(r"\((?:typeattribute|typeattributeset|"
                                      r"expandtypeattribute) \(?([^\s()]+)", s))
                    and m.group(1) in wanted]

        # A type declaration is only valid once and only if the donor lacks it.
        body = [s for s in body
                if not re.match(r"\((type|roletype) ", s)]
        known = others | _declared("\n".join(body))
        if not fresh:
            known |= _declared(_read(path))
        refs = set()
        for s in body:
            m = re.match(r"\(typeattributeset [^\s()]+ (.*)\)$", s, re.S)
            if m:
                refs |= set(re.findall(r"[^\s()]+", m.group(1)))
            m = re.match(r"\(typeattributeset ([^\s()]+)", s)
            if m:
                refs.add(m.group(1))
        hw = "\n".join(_read(f) for d in policies[:3]
                       for f in glob.glob(os.path.join(self.hw, d, "*.cil"))
                       if "debug" not in os.path.basename(f))
        hw_attrs = set(re.findall(r"\(typeattribute ([^\s()]+)\)", hw))
        refs |= set(re.findall(r"[^\s()]+", vendor)) & _declared(hw)
        missing = sorted(refs - known - {"and", "or", "not", "xor", "all"})
        if not body and not missing:
            self.log("      sepolicy: donor's %s mapping covers the vendor" % vers)
            return
        decl = ["(typeattribute %s)" % t if t in hw_attrs else
                "(type %s)\n(roletype object_r %s)" % (t, t) for t in missing]
        text = "\n".join(decl + body) + "\n"
        if fresh:
            _write(path, text)
            self._copy_cfg(target)
        else:
            with open(path, "a", encoding="utf-8") as f:
                f.write("\n" + text)
        self.log("      sepolicy: %s the %s mapping (%d statements, %d ColorOS-only types declared)"
                 % ("built" if fresh else "extended", vers, len(body), len(missing)))

    def _statements(self, name):
        """Top-level CIL statements of the ColorOS mapping, all partitions, deduplicated."""
        out, seen = [], set()
        for d in ("system/system", "system_ext", "product"):
            f = os.path.join(self.hw, d, "etc/selinux", name)
            if not os.path.exists(f):
                continue
            text = re.sub(r"(?m)^\s*;.*$", "", _read(f))
            depth = start = 0
            for m in re.finditer(r"[()]", text):
                if m.group() == "(":
                    if depth == 0:
                        start = m.start()
                    depth += 1
                else:
                    depth -= 1
                    if depth == 0:
                        s = re.sub(r"\s+", " ", text[start:m.end()])
                        s = s.replace("( ", "(").replace(" )", ")")
                        if s not in seen:
                            seen.add(s)
                            out.append(s)
        if not out:
            raise BridgeError("the ColorOS side has no sepolicy " + name)
        return out

    def property_contexts(self):
        """init rejects the whole property database if two partitions declare the
        same entry, which QTI blobs on both sides like to do. Vendor wins."""
        def key(line):
            f = line.split()
            if len(f) < 2 or f[0].startswith("#"):
                return None
            return (f[0], len(f) > 2 and f[2] == "exact")
        taken = set()
        for f in ("vendor/etc/selinux/vendor_property_contexts",
                  "odm/etc/selinux/odm_property_contexts"):
            if os.path.exists(self.w(f)):
                taken |= {key(x) for x in _read(self.w(f)).splitlines()}
        taken.discard(None)
        plat = self.w("system/system/etc/selinux/plat_property_contexts")
        clash = {key(x) for x in _read(plat).splitlines()} & taken
        clash.discard(None)
        if clash:
            self.log("      WARNING: platform and vendor both declare: "
                     + ", ".join(sorted(k[0] for k in clash)))
        for f in ("system_ext/etc/selinux/system_ext_property_contexts",
                  "product/etc/selinux/product_property_contexts"):
            path = self.w(f)
            if not os.path.exists(path):
                continue
            lines = _read(path).splitlines()
            keep = [x for x in lines if key(x) not in taken]
            if len(keep) != len(lines):
                _write(path, "\n".join(keep) + "\n")
                self.log("      %s: dropped %d entries the vendor also declares"
                         % (os.path.basename(f), len(lines) - len(keep)))

    def check_labels(self):
        """A label whose type the donor policy lacks leaves the file unlabeled."""
        types = set()
        for d in ("system/system", "system_ext", "product"):
            for f in glob.glob(self.w(d, "etc/selinux/*.cil")):
                types |= _declared(_read(f))
        for rel, want in (("system_ext/bin/hwservicemanager", "hwservicemanager_exec"),
                          ("system/system/bin/bootctl_hidl", "update_verifier_exec"),
                          ("system/system/bin/linker", "system_linker_exec")):
            if os.path.lexists(self.w(rel)) and want not in types:
                self.log("      WARNING: donor policy has no %s for /%s" % (want, rel))

    def run(self):
        self.log("      donor SDK %d, ColorOS side SDK %d" % (self.sdk, self.hw_sdk))
        for step in (self.vndk, self.hidl, self.fcm, self.runtime32, self.boot_marker,
                     self.kernel_and_qti, self.omapi, self.sepolicy_mapping,
                     self.property_contexts, self.check_labels):
            step()
        self.save()


def relax_daemons(work, log):
    """Make every non-app domain permissive.

    The 9 Pro's Android 11 vendor under BrinaOS's 6.18 kernel relies on
    androidboot.selinux=permissive: sysfs nodes moved, vendor_dsp_device and
    firmware are unlabelled for it. BrinaOS's init honours that switch, a user
    build of HyperOS's init does not. Enforcing gives 0% battery, no sensors and
    no firmware loading. Apps (untrusted, privileged, isolated, sdk) stay
    enforcing; the few app domains that drive hardware do not.
    """
    text = {}
    for d in ("system/system", "system_ext", "product", "vendor", "odm"):
        for f in glob.glob(os.path.join(work, d, "etc/selinux", "*.cil")):
            if "debug" not in os.path.basename(f):
                text[f] = _read(f)
        for f in glob.glob(os.path.join(work, d, "etc/selinux/mapping/30.0.cil")):
            text[f] = _read(f)
    every = "\n".join(text.values())
    types = set(re.findall(r"^\(type ([^\s()]+)\)", every, re.M))

    def members(attr):
        out = set()
        for m in re.findall(r"\(typeattributeset %s \(([^()]*)\)\)" % attr, every):
            out |= set(m.split())
        return out
    hardware_apps = {"nfc", "bluetooth", "radio", "system_app"}
    done = set(re.findall(r"^\(typepermissive ([^\s()]+)\)", every, re.M))
    relaxed = sorted((members("domain") & types) - (members("appdomain") - hardware_apps) - done)
    if not {"kernel", "init", "system_server"} <= set(relaxed):
        raise BridgeError("could not work out the policy's daemon domains")
    path = os.path.join(work, "system_ext/etc/selinux/system_ext_sepolicy.cil")
    with open(path, "a", encoding="utf-8") as f:
        f.write("\n;; op9p port: see relax_daemons()\n" + "\n".join("(typepermissive %s)" % t for t in relaxed) + "\n")
    log("      sepolicy: %d system and hardware daemons permissive, apps stay confined" % len(relaxed))


def compile_sepolicy(work, hw, secilc, log):
    """Compile the policy the way init will, so a bad mapping fails here and
    not as a bootloop. Returns True when it compiled, None when not checkable."""
    if not secilc or not os.path.exists(secilc):
        log("      secilc not found (set OTATOOLS); policy NOT verified offline")
        return None
    vers = _read(os.path.join(work, "vendor/etc/selinux/plat_sepolicy_vers.txt")).strip()
    if not os.path.exists(os.path.join(
            work, "system/system/etc/selinux/mapping/%s.cil" % vers)):
        raise BridgeError("no %s sepolicy mapping in /system; init would refuse to boot" % vers)
    # Many vendor names map to nothing even on ColorOS; only a name ColorOS maps
    # and this tree does not is a fault.
    lost = sorted(_unmapped(work, vers) - _unmapped(hw, vers, vendor=work))
    if lost:
        raise BridgeError("%d vendor sepolicy names lost their mapping: %s"
                          % (len(lost), " ".join(lost[:8])))
    files = []
    for part, stem in (("system/system", "plat"), ("system_ext", "system_ext"),
                       ("product", "product")):
        d = os.path.join(work, part, "etc/selinux")
        files += [d + "/%s_sepolicy.cil" % stem, d + "/mapping/%s.cil" % vers,
                  d + "/mapping/%s.compat.cil" % vers]
    files += [os.path.join(work, "vendor/etc/selinux", f)
              for f in ("plat_pub_versioned.cil", "vendor_sepolicy.cil")]
    files.append(os.path.join(work, "odm/etc/selinux/odm_sepolicy.cil"))
    files = [f for f in files if os.path.exists(f)]
    # Host secilc builds predate the netlink extended permissions Android 17
    # uses. Leave those rules out of the checked copy; they define no names.
    too_new = re.compile(r"(?m)^\((?:(?:\w*allowx|permissionx) .*\(nlmsg .*"
                         r"|policycap \S+\))$")
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        copies = []
        for i, f in enumerate(files):
            copies.append(os.path.join(tmp, "%02d_%s" % (i, os.path.basename(f))))
            _write(copies[-1], too_new.sub("", _read(f)))
        p = subprocess.run([secilc, "-m", "-M", "true", "-G", "-N", "-c", "30",
                            "-o", os.path.join(tmp, "policy"), "-f", os.devnull] + copies,
                           capture_output=True, text=True)
    if p.returncode:
        raise BridgeError("the combined sepolicy does not compile; this would bootloop:\n"
                          + "\n".join((p.stderr or p.stdout).strip().splitlines()[-15:]))
    log("      sepolicy compiles against the vendor (%d CIL files)" % len(files))
    return True
