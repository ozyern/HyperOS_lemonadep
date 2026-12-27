"""Build the shared library that lets an unmodified OplusCamera run without ColorOS.

OplusCamera calls ~130 classes of ColorOS's oplus-framework.jar. A HyperOS donor
has none of them. They are regenerated here from the ColorOS build's own jar:

  * KEEP classes (value types, wrappers around plain Android APIs, drawing
    helpers) keep their original code;
  * every other class talks to a ColorOS system service that does not exist here.
    It keeps its shape, but its methods return a harmless default;
  * a method whose code touches something this donor does not have is defaulted
    too, so nothing can hit NoSuchMethodError / NoClassDefFoundError.

The APK stays untouched, so its original signature stays valid.
"""
import os
import re
import shutil
import subprocess
import zipfile

from dex import Index, references

KEEP = re.compile(r"^L(?:%s)" % "|".join((
    r"com/oplus/wrapper/",
    r"com/oplus/inner/",
    r"com/oplus/graphics/(?!OplusRenderEffect|OplusBlur)",
    r"com/oplus/graphics/OplusBlurParam",
    r"com/oplus/view/OplusSmoothRoundedManager",
    r"com/oplus/view/ViewRootManager;",  # frosted glass, on Android's own background blur
    r"com/oplus/view/material/OplusMaterial\w+Params",
    r"com/oplus/os/(?:WaveformEffect|OplusVibratorConstant|OplusUsbEnvironment|OplusBuild)",
    r"com/oplus/osense/eventinfo/",
    r"com/oplus/uah/info/",
    r"com/oplus/app/Oplus(?:AppInfo|AppEnterInfo|AppExitInfo|AppSwitchConfig)",
    r"com/oplus/util/Oplus(?:NetworkUtil|TypeCastingHelper|PackageFreezeData)",
    r"com/oplus/dynamicframerate/AnimationVelocityCalculator",
    r"com/aiunit/aon/utils/core/",
    r"android/hardware/camera2/OplusCameraManager;",
    r"android/hardware/camera2/IOplusCameraManager",
    r"android/hardware/camera2/OplusCameraMetadata",
    r"android/os/OplusSystemProperties",
    r"android/os/OplusBaseEnvironment",
    r"oplus/content/res/OplusExtraConfiguration",
    r"[\w/]+\$(?:Stub|Default|Proxy)[$;]",
)))

REF = re.compile(r"(L[\w/$\-]+;)->([\w$<>\-]+)(\([^)]*\)\[*(?:L[\w/$\-]+;|[VZBCSIJFD])|:\[*(?:L[\w/$\-]+;|[ZBCSIJFD]))")
TYPE = re.compile(r"L[\w/$\-]+;")


HIDDEN = re.compile(r" (?:whitelist|greylist(?:-max-[a-z])?|blacklist|core-platform-api|test-api|lo-prio|unsupported)(?= )")


class CompatError(Exception):
    pass


def default_body(ret, own, static, has_ctor):
    """(registers, code) returning something callers can use without a null check."""
    if ret == "V":
        return 0, ["return-void"]
    if ret in "JD":
        return 2, ["const-wide/16 v0, 0x0", "return-wide v0"]
    if ret in "ZBCSIF":
        return 1, ["const/4 v0, 0x0", "return v0"]
    if ret == "Ljava/lang/String;":
        return 1, ['const-string v0, ""', "return-object v0"]
    if ret[0] == "[":
        return 1, ["const/4 v0, 0x0", "new-array v0, v0, " + ret, "return-object v0"]
    made = {"Ljava/util/List;": "Ljava/util/ArrayList;", "Ljava/util/ArrayList;": "Ljava/util/ArrayList;",
            "Ljava/util/Map;": "Ljava/util/HashMap;"}.get(ret)
    if ret == own and static and has_ctor:
        made = own
    if made:
        return 1, ["new-instance v0, " + made, "invoke-direct {v0}, %s-><init>()V" % made, "return-object v0"]
    return 1, ["const/4 v0, 0x0", "return-object v0"]


# Features the camera asks OplusFeatureConfigManager about. Only those that the
# 9 Pro's own vendor implements; the haptic, dimming and side-key ones need
# ColorOS services, and without them the camera uses the plain Android paths.
FEATURES = ("oplus.software.video.surround_record_support", "oplus.software.video.wnr_support")


def has_feature_code():
    code = []
    for i, f in enumerate(FEATURES):
        code += ['const-string v0, "%s"' % f, "invoke-virtual {v0, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z",
                 "move-result v0", "if-eqz v0, :next%d" % i, "return v0", ":next%d" % i]
    return 1, code + ["const/4 v0, 0x0", "return v0"]


# Hand-written bodies: {(class, method): (registers besides arguments, code)}
_R = "Landroid/graphics/RectF;"
_D = "Landroid/graphics/Path$Direction;"
_P = "Lcom/oplus/graphics/OplusPathSmooth;"
_O = "Lcom/oplus/graphics/OplusOutlineSmooth;"
_PATH = "iget-object p0, p0, %s->mPath:Landroid/graphics/Path;" % _P
_OUTL = "iget-object p0, p0, %s->mOutline:Landroid/graphics/Outline;" % _O
_ADD = "invoke-virtual/range {p0 .. p7}, Landroid/graphics/Path;->addRoundRect(FFFFFF%s)V" % _D
_ADDR = "invoke-virtual {p0, p1, p2, p3}, Landroid/graphics/Path;->addRoundRect(%s[F%s)V" % (_R, _D)
_SET = "invoke-virtual/range {p0 .. p5}, Landroid/graphics/Outline;->setRoundRect(IIIIF)V"


_CONF = "Landroid/content/res/OplusBaseConfiguration;"
_EXTRA = "Loplus/content/res/OplusExtraConfiguration;"


def _new(cls, name, arg):
    """A static factory that returns an instance instead of null."""
    return {(cls, "%s(%s)%s" % (name, arg, cls)): (1, [
        "new-instance v0, " + cls, "invoke-direct {v0, p0}, %s-><init>(%s)V" % (cls, arg), "return-object v0"])}


BODIES = {
    # would load a ColorOS-only library; UnsatisfiedLinkError is not caught there
    ("Landroid/hardware/camera2/OplusCameraManager;", "checkLoadLibrary()V"): (0, ["return-void"]),
    ("Lcom/oplus/content/OplusFeatureConfigManager;", "hasFeature(Ljava/lang/String;)Z"): has_feature_code(),
    # Font settings: the camera casts Android's Configuration to ColorOS's class and
    # reads its extras unchecked. Here it is not one, so hand out an empty one.
    ("Lcom/oplus/util/OplusTypeCastingHelper;", "typeCasting(Ljava/lang/Class;Ljava/lang/Object;)Ljava/lang/Object;"): (1, [
        "if-eqz p1, :none", "invoke-virtual {p0, p1}, Ljava/lang/Class;->isInstance(Ljava/lang/Object;)Z",
        "move-result v0", "if-eqz v0, :other", "return-object p1", ":other",
        "const-class v0, %s" % _CONF, "if-ne p0, v0, :none", "new-instance v0, %s" % _CONF,
        "invoke-direct {v0}, %s-><init>()V" % _CONF, "return-object v0",
        ":none", "const/4 v0, 0x0", "return-object v0"]),
    (_CONF, "<init>()V"): (1, [
        "invoke-direct {p0}, Ljava/lang/Object;-><init>()V", "new-instance v0, %s" % _EXTRA,
        "invoke-direct {v0}, %s-><init>()V" % _EXTRA,
        "iput-object v0, p0, %s->mOplusExtraConfiguration:%s" % (_CONF, _EXTRA), "return-void"]),
    # The camera uses these without a null check
    ("Lcom/oplus/view/OplusRenderNodeAnimator;", "createRtAnimator(Lcom/oplus/view/IRtAnimationTarget;"
     "Landroid/view/View;)Landroid/animation/Animator;"): (1, [
         "const/4 v0, 0x2", "new-array v0, v0, [F",
         "invoke-static {v0}, Landroid/animation/ValueAnimator;->ofFloat([F)Landroid/animation/ValueAnimator;",
         "move-result-object v0", "return-object v0"]),
    ("Lcom/oplus/graphics/OplusRenderEffect;", "createGradientBlurEffect(FFZFIII)Landroid/graphics/RenderEffect;"): (1, [
        "const/4 v0, 0x0",
        "invoke-static {v0, v0}, Landroid/graphics/RenderEffect;->createOffsetEffect(FF)Landroid/graphics/RenderEffect;",
        "move-result-object v0", "return-object v0"]),
    **_new("Landroid/os/customize/OplusCustomizeRestrictionManager;", "getInstance", "Landroid/content/Context;"),
    **_new("Landroid/os/DynamicEffect;", "create", "Ljava/lang/String;"),
    **_new("Lcom/oplus/osense/OsenseResClient;", "get", "Ljava/lang/Class;"),
    (_P, "addSmoothRoundRect(FFFFFF%s)V" % _D): (0, [_PATH, _ADD, "return-void"]),
    (_P, "addSmoothRoundRect(FFFFFFF%s)V" % _D): (0, ["move-object p7, p8", _PATH, _ADD, "return-void"]),
    (_P, "addSmoothRoundRect(%s[F%s)V" % (_R, _D)): (0, [_PATH, _ADDR, "return-void"]),
    (_P, "addSmoothRoundRect(%s[F%sF)V" % (_R, _D)): (0, [_PATH, _ADDR, "return-void"]),
    (_O, "setSmoothRoundRect(IIIIF)V"): (0, [_OUTL, _SET, "return-void"]),
    (_O, "setSmoothRoundRect(IIIIFF)V"): (0, [_OUTL, _SET, "return-void"]),
}

# ColorOS's drawing helpers already contain a plain round-rect path for when the
# "smooth radius" switch is off. Drop the smooth branch, which needs its framework.
SMOOTH = re.compile(r"iget-boolean (\w+), \w+, \S+->mIsSmoothOn:Z\s+if-eqz \1, (:\w+)\s.*?(?=^\s*\2$)", re.M | re.S)


def arg_words(sig, static):
    n = 0 if static else 1
    for t in re.findall(r"\[*(?:L[^;]+;|[ZBCSIJFD])", sig[1:sig.index(")")]):
        n += 2 if t in "JD" else 1
    return n


class Builder:
    def __init__(self, donor, smali_dirs, log, overrides=None):
        self.donor, self.dirs, self.log = donor, smali_dirs, log
        self.overrides = overrides or {}
        self.out, self.defaulted = {}, {}

    def source(self, cls):
        for d in self.dirs:
            p = os.path.join(d, cls[1:-1] + ".smali")
            if os.path.exists(p):
                return p
        return None

    def ok(self, cls, member=None):
        """Will this resolve on the phone? Queues ColorOS classes we can supply."""
        cls = cls.lstrip("[")
        if cls in self.donor.c:
            return member is None or self.donor.has(cls, member) is not False
        if self.source(cls):
            self.add(cls)
            return True
        # Not in the donor's plain jars and not ColorOS's: an APEX module class.
        return "oplus" not in cls.lower()

    def add(self, cls):
        if cls in self.out or cls in self.donor.c:
            return
        self.out[cls] = None
        if cls in self.overrides:
            self.out[cls] = self.overrides[cls]
            for t in TYPE.findall(self.overrides[cls]):
                self.ok(t)
            return
        path = self.source(cls)
        if not path:
            raise CompatError("no ColorOS class " + cls)
        with open(path, encoding="utf-8") as fh:
            self.out[cls] = self.convert(cls, fh.read())

    def convert(self, cls, text):
        # hidden-API markers only mean something on the boot class path
        text = re.sub(r"^(\.(?:field|method) .*)$", lambda m: HIDDEN.sub("", m.group(1)), text, flags=re.M)
        keep = bool(KEEP.match(cls))
        head = re.search(r"^\.class ([^\n]*)", text, re.M).group(1)
        sup = re.search(r"^\.super (\S+)", text, re.M).group(1)
        enum = " enum " in " " + head
        for t in [sup] + re.findall(r"^\.implements (\S+)", text, re.M):
            if not self.ok(t):
                raise CompatError("%s needs %s, which nobody has" % (cls, t))
        has_ctor = "constructor <init>()V" in text

        def method(m):
            decl, body = m.group(1), m.group(2)
            flags, sig = decl.split(" ")[:-1], decl.split(" ")[-1]
            name = sig[:sig.index("(")]
            if "abstract" in flags:
                return m.group(0)
            static = "static" in flags
            whole = m.group(0)
            if (cls, sig) in BODIES:
                n, code = BODIES[(cls, sig)]
                return ".method %s\n    .registers %d\n    %s\n.end method" % (
                    decl, n + arg_words(sig[sig.index("("):], static), "\n    ".join(code))
            if "mIsSmoothOn" in body and name != "<init>":
                whole = SMOOTH.sub("", whole)
                body = whole.split("\n", 1)[1]
            bad = None
            if keep or enum or name == "<clinit>" or name == "<init>":
                code = re.sub(r"^\s*\.(?:line|local|end local|restart local|param)\b.*$", "", body, flags=re.M)
                for c, n, d in REF.findall(code):
                    if not keep and not enum and c != cls and "oplus" in c.lower() and c != sup:
                        bad = c
                    elif not self.ok(c, n + (d[1:] and d if d[0] == ":" else d)):
                        bad = "%s->%s%s" % (c, n, d)
                    if bad:
                        break
                if not bad:
                    for t in re.findall(r"(?:new-instance|check-cast|const-class|instance-of)[^\n]*?(\[*L[^;]+;)", code):
                        if not self.ok(t):
                            bad = t
                            break
                if not bad and "native" not in flags:
                    return whole
                bad = bad or "native code"
                self.defaulted.setdefault(cls, []).append("%s: %s" % (sig, bad))
            if name == "<clinit>":
                return ""
            decl = " ".join([f for f in flags if f != "native"] + [sig])
            if name == "<init>":
                if self.ok(sup, "<init>()V") and (sup in self.donor.c and self.donor.has(sup, "<init>()V")
                                                  or self.source(sup)):
                    n, code = 0, ["invoke-direct/range {p0 .. p0}, %s-><init>()V" % sup, "return-void"]
                else:
                    raise CompatError("%s: cannot default constructor %s" % (cls, sig))
            else:
                n, code = default_body(sig[sig.index(")") + 1:], cls, static, has_ctor)
            return ".method %s\n    .registers %d\n    %s\n.end method" % (
                decl, n + arg_words(sig[sig.index("("):], static), "\n    ".join(code))

        if cls == _CONF:
            text = re.sub(r"^(\.class .*?)abstract ", r"\1", text, count=1, flags=re.M)
            self.add(_EXTRA)
        text = re.sub(r"^\.method ([^\n]*)\n(.*?)^\.end method", method, text, flags=re.M | re.S)
        return text


def sources_from(jars, baksmali, out):
    """Disassemble jars once; returns the dirs to look classes up in."""
    dirs = []
    for jar in jars:
        d = os.path.join(out, os.path.basename(jar))
        with zipfile.ZipFile(jar) as z:
            dexes = [n for n in z.namelist() if n.endswith(".dex")]
        for n in dexes:
            subprocess.run(["java", "-Xmx1500m", "-jar", baksmali, "d", "--debug-info", "false", "-o", d, jar + "/" + n],
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        dirs.append(d)
    return dirs


def unresolved(paths, donor, compat):
    """ColorOS classes/members paths use that neither the donor nor compat has."""
    own, bad = Index(paths), []
    everything = Index()
    everything.c = dict(donor.c)
    everything.c.update(compat.c)
    everything.c.update(own.c)
    for p in paths:
        for cls, members in references(p)[0].items():
            if cls in own.c or cls not in compat.c:
                continue
            bad += ["%s->%s" % (cls, m) for m in members if everything.has(cls, m) is False]
    return bad


def assemble(classes, smali, out_dex, tmp, api=34):
    """api 34 = DEX 040. smali 3.0.5 writes 041 with a 112 byte header, which ART
    refuses (it wants 120), and then none of the classes exist."""
    src = os.path.join(tmp, "compat_smali")
    shutil.rmtree(src, ignore_errors=True)
    for cls, text in classes.items():
        p = os.path.join(src, cls[1:-1] + ".smali")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    dex = os.path.join(tmp, "classes.dex")
    r = subprocess.run(["java", "-Xmx1500m", "-jar", smali, "a", "-a", str(api), "-o", dex, src],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode or not os.path.exists(dex):
        raise CompatError("smali failed:\n" + r.stdout[-3000:])
    with open(dex, "rb") as fh:
        data = fh.read()
    if data[:7] not in (b"dex\n039", b"dex\n040") or data[36:40] != b"\x70\0\0\0":
        raise CompatError("smali wrote a dex Android would refuse: %r" % data[:8])
    if os.path.abspath(dex) != os.path.abspath(out_dex):
        shutil.copyfile(dex, out_dex)
