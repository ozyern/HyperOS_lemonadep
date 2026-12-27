#!/usr/bin/env bash
# Check a HyperOS donor against the OnePlus 9 Pro (lemonadep) before a full build.
#   ./vet_donor.sh <donor.zip|fastboot.tgz|payload.bin|images-dir>
# Exit status: 0 usable, 1 not usable or unreadable.
set -euo pipefail
B="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export TMPDIR="${TMPDIR:-$B/tmp}"; mkdir -p "$TMPDIR"
export OTATOOLS="${OTATOOLS:-${BRINA:-$HOME/BrinaOS}/otatools}"
SRC="${1:?usage: vet_donor.sh <donor.zip|fastboot.tgz|payload.bin|images-dir>}"
[ -e "$SRC" ] || { echo "not found: $SRC" >&2; exit 1; }
V=$(mktemp -d "$TMPDIR/vet.XXXXXX")
trap 'rm -rf "$V"' EXIT

echo "== extracting and unpacking the donor (a few minutes) =="
python3 - "$B" "$SRC" "$V" <<'PY'
import glob, os, sys
B, src, V = sys.argv[1:]
sys.path[:0] = [B, os.path.join(B, "lib")]
import port
import legacy_bridge as lb

port.log = lambda msg: None
parts = port.FROM_HYPEROS_REQUIRED
resolved = port.resolve_input(os.path.abspath(src), os.path.join(V, "in"), "donor")
imgs = port.get_required_images(resolved, os.path.join(V, "img"), parts, "donor")
mi_ext = port.get_optional_image(resolved, os.path.join(V, "mi"), "mi_ext")
size = sum(os.path.getsize(p) for p in imgs.values())
port.unpack_all([(p, V) for p in imgs.values()] + ([(mi_ext, V)] if mi_ext else []))
if mi_ext:
    # the HyperOS version lives here until the port folds it into product
    bp = os.path.join(V, "mi_ext/etc/build.prop")
    if os.path.exists(bp):
        with open(os.path.join(V, "product/etc/build.prop"), "a") as f:
            f.write("\n" + port.read_text(bp))

w = lambda *p: os.path.join(V, *p)
info = port.rom_info(V)
sdk = int(info["sdk"])
print("\n  HyperOS   %(version)s  (%(region)s)\n  Android   %(android)s (SDK %(sdk)s)"
      "\n  Device    %(device)s" % info)
print("  Images    %.2f GiB for system + system_ext + product\n" % (size / 2**30))

bad = 0
def row(state, name, detail):
    print("  [%-6s] %-18s %s" % (state, name, detail))

if info["major"] == "unknown":
    row("WARN", "HyperOS version", "no ro.mi.os.version.incremental; is this a HyperOS ROM?")
elif info["major"] != "4":
    row("WARN", "HyperOS version", "this is HyperOS %s, not 4" % info["major"])
else:
    row("OK", "HyperOS version", "HyperOS 4")
if info["region"] == "China":
    row("WARN", "region", "CN build: no Google services out of the box")
elif info["region"] != "unknown":
    row("OK", "region", info["region"])

def bridged(ok, name, have, graft):
    row("OK" if ok else "BRIDGE", name, have if ok else graft)

has32 = os.path.lexists(w("system/system/bin/linker")) and \
    os.path.exists(w("system/system/lib/libutils.so"))
bridged(has32, "32-bit runtime", "in the donor",
        "64-bit only; needs a BrinaOS build that is also SDK %d" % sdk)
bridged(os.path.exists(w("system_ext/apex/com.android.vndk.v30.apex")),
        "VNDK 30", "in the donor", "grafted from the ColorOS side")
hw = any(os.path.isfile(w(p)) and not os.path.islink(w(p)) for p in
         ("system_ext/bin/hwservicemanager", "system/system/bin/hwservicemanager"))
bridged(hw, "hwservicemanager", "in the donor", "grafted from the ColorOS side")
bridged(os.path.exists(w("system/system/etc/selinux/mapping/30.0.cil")),
        "sepolicy 30.0", "in the donor", "mapping built from the ColorOS side")
bridged(os.path.exists(w("system/system/etc/vintf/compatibility_matrix.5.xml")),
        "FCM level 5", "in the donor", "grafted from the ColorOS side")

apps = w("product/data-app")
if os.path.isdir(apps):
    n = sum(os.path.getsize(f) for f in glob.glob(apps + "/**/*", recursive=True)
            if os.path.isfile(f))
    row("INFO", "preinstalled apps", "DEBLOAT=1 would drop %d apps, %.2f GiB unpacked"
        % (len(os.listdir(apps)), n / 2**30))
if size > 9.5 * 2**30:
    bad += 1
    row("FAIL", "size", "will not fit in the 10.4 GiB super next to vendor and odm")
elif size > 7.5 * 2**30:
    row("WARN", "size", "tight next to vendor and odm; you may need DEBLOAT=1")
else:
    row("OK", "size", "fits")
print("\n  %s\n" % ("not usable" if bad else "usable; BRIDGE rows are handled by make_rom.sh"))
sys.exit(bool(bad))
PY
