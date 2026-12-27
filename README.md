# HyperOS → OnePlus 9 Pro (lemonadep) fastboot ROM builder

Builds a fastboot-flashable `super.img` for a OnePlus 9 Pro by pairing a HyperOS
donor's **system side** with a BrinaOS (ColorOS) **hardware side**.

| Donor | Hardware side | Status |
|---|---|---|
| HyperOS 3, ishtar (Xiaomi 13 Ultra) | BrinaOS / ColorOS 16 | confirmed booting 2026-08-21 |
| HyperOS 4 global (Android 17) | BrinaOS / ColorOS 17 | builds; **not yet booted on a phone** |

## Build

    ./make_rom.sh <brinaos-ota.zip|IMAGES-dir> <hyperos-donor.zip|dir>
    SKIP_PORT=1 ./make_rom.sh        # repack super only, from the newest run's images
    EXTRACT_ONLY=1 ./make_rom.sh ... # just fill the input cache, build nothing

Two zips in, ROM out, same as `sudo ./brina.sh <base.zip> <donor.zip>`:

    ./make_rom.sh ~/BrinaOS/out/17.0.2.302/ota_full-LE2123_<build>.zip ~/hyperos4-global.zip
    ./make_rom.sh "" ~/hyperos4-global.zip     # use BrinaOS's IMAGES dir

The donor can be a recovery/OTA zip, a fastboot `.tgz`, a `payload.bin` or a dir
of images. A global build's version ends in `MIXM` (`OS4.0.6.0.XPCMIXM`); the
script prints the region it found and warns about a CN one.

Arg 1 must be BrinaOS's OWN output, not a stock OnePlus OTA -- the port needs
the vendor/odm/my_* that BrinaOS built. Its `ota_full` zip carries
all of that plus the whole boot chain, so one file is the entire hardware side
and the flasher's `-FwDir`; `make_rom.sh` prints the path to use. BrinaOS's
`out/target/product/OnePlus9Pro/IMAGES` dir works too and skips the extraction.

A zip is unpacked once into `cos_img/<name>/` and reused on later runs (a
`.complete` stamp guards against a half-extracted cache). No sudo anywhere:
mkfs.erofs takes ownership and labels from --fs-config-file.

### Output layout

Every build gets its own folder and `out_hos/latest` points at the newest:

    out_hos/run-1/super.img
    out_hos/run-2/super.img
    out_hos/latest -> run-2      # moves only when a build finishes

So a fresh run can never overwrite the last super.img you know boots.
`SKIP_PORT=1` repacks the newest run in place rather than starting a new one.

### Cleanup

Like BrinaOS, the script wipes its work dirs at the top of each run -- but only
after the inputs validate, so a typo'd path can't destroy the previous build.
Wiped: `work_cos`, `cos_stock`, `cos_passthru`, `stub_work`, `stubs`. Kept:
`cos_img/` (the expensive extracted-input cache) and every `out_hos/run-N/`.
Old runs are never pruned automatically -- delete them yourself; each holds
~6 GB of images plus an 11 GB super.

Overridable: `BRINA` (BrinaOS checkout, default `~/BrinaOS`), `COS`, `DONOR`,
`WORK`, `OUT`, `SLOT`, `DENSITY` (default 560), `OTATOOLS` (default
`$BRINA/otatools`; supplies aapt2, apksigner, secilc).
`DEBLOAT=1` drops all of `product/data-app` (the worst preloads always go), `RELEASE=1` ships authenticated adb.

    ./vet_donor.sh <donor.zip>    # check a donor BEFORE a full build

## Flash (from Windows — WSL has no USB)

    windows/flash-op9p.ps1 -Super <out_hos\super.img> -FwDir <ColorOS IMAGES> -Slot b

Add `-SuperOnly` **only** when the device already carries a matching boot chain.
`windows/capture.sh` pulls logcat, crash buffer, `avc: denied` and tombstones
from a device stuck in a bootloop.

## HyperOS 4 / Android 17

The vendor is Android 11 (VNDK 30, FCM level 5, sepolicy 30.0). Android 17 donors
dropped what it depends on. `lib/legacy_bridge.py` copies each piece from the
system side of the BrinaOS build, and only when the donor lacks it. That build
must therefore be on the **same Android version** as the donor.

| Missing in the donor | Without it |
|---|---|
| VNDK 30 apex + manifest entry | vendor HALs do not link |
| `hwservicemanager`, HIDL allocator | no HIDL HAL can register |
| sepolicy `30.0` mapping | first stage init cannot load a policy |
| FCM level 5 matrix | VINTF check fails |
| 32-bit runtime (`/system/lib`, `linker`, runtime apex) | the audio HAL is 32-bit: audioserver never starts, Watchdog reboot loop |
| HIDL boot marker | slot goes unbootable after 7 boots |

It also patches `netd` (hotspot on kernels without `close_range`) and two QTI
libraries that wait forever for an AIDL `qspmhal`.

The vendor policy uses ColorOS-only SELinux types, which no Xiaomi donor defines.
They are declared next to the mapping, and the combined policy is compiled on the
host with `secilc`, so a policy that would bootloop fails the build instead.

Super is 10.4 GiB. When the port does not fit, `my_product` is reduced to a
skeleton as well; if that is not enough the build stops and suggests `DEBLOAT=1`.

### Fixes for the 9 Pro on HyperOS 4

All of these run on every build (`port.py`, `lib/camera7.py`).

| Problem | Cause | Fix |
|---|---|---|
| Battery at 0 %, no sensors | HyperOS enforces SELinux on a vendor that ran permissive | `relax_daemons`: daemon domains permissive, apps stay confined |
| Clock cut in half | Qualcomm's display script sets `vendor.display.disable_rounded_corner=1`; HyperOS then drops the camera cutout | `apply_hardware` patches the script |
| Second punch hole, top centre | The donor's corner art has the 13 Ultra's hole painted in | `overlays/op9p-systemui`, art from `tools/make_corners.py` |
| No file transfer over USB | Xiaomi's init waits for `ro.boot.ramdump`, set only by its bootloader | `fix_usb_modes` |
| Launcher crashes with advanced textures | The 2022 Adreno Vulkan driver keeps using a destroyed render pass | `lib/adreno_fix.py` patches the driver; one it does not know is left alone and the backdrop is turned off instead |
| Empty model name | Settings reads `ro.product.cert` | set to `OnePlus 9 Pro` |
| Mi Store, Mi Remote, Mi Video, GetApps, ... | donor preloads | `BLOAT` in `port.py`; edit the list to keep some |

Our overlays go into the partition that HyperOS's `partition_order.xml` puts last
(`product`). In `system_ext`, the AOSP default, the donor's overlays win.

HyperOS copies `product/data-app` to userdata on first boot. Flashing over an
existing install does not remove those copies; use `pm uninstall`.

### ColorOS camera

`lib/camera7.py` replaces MIUI Camera with ColorOS's OplusCamera (`NO_CAMERA=1`
skips it). The APK stays untouched. The ColorOS framework classes it needs are
generated by `lib/oplus_compat.py` and merged into its SDK jar as `classes2.dex`;
the build fails if any camera call would not resolve. `bridges/` holds small apps
that stand in for `com.android.camera` and ColorOS's gallery.

### Not working yet

- Flashlight: goes off after about a second. The flash LED chip reports a fault on
  both LEDs; the cause is not known yet.
- Touch sometimes ignores the first wake; turning the screen off and on again helps.
  The touch controller's report after a reset gets lost. This needs a kernel fix.
- SUPERVOOC does not trigger the HyperCharge animation (`files/op9p_charge.sh`).
- After unplugging, the PC may not see the phone again. Feather kernels from
  27 December 2026 on have a fix for this, not yet tested on this ROM.
- Not tested: camera portrait mode and front camera, fingerprint, calls, NFC,
  alert slider.

## Two things that will bite you

**1. The boot chain must match the firmware already on the device.**
`abl`, `tz`, `hyp`, `keymaster` and friends refuse fastboot writes
("Flashing is not allowed for Critical Partitions"), and `flashing unlock_critical`
is a no-op. So `boot`/`dtbo`/`vendor_boot`/`vbmeta`/`super` must all come from the
same build as that fixed firmware. A mismatch gives splash → fastboot and looks
exactly like an AVB rejection. Check what the phone actually runs before flashing.
`dtbo` size only tells OOS14 (25.1 MB) from ColorOS 16 (4.79 MB);
BrinaOS 17 ships a 25.1 MB one as well.

**2. `ro.product.cpu.abilist32` must be empty** (`port.py:apply_zygote_abi_fix`).
The vendor advertises 32-bit ABIs but `ro.zygote=zygote64` starts only one zygote,
so `/dev/socket/zygote_secondary` never exists. If the donor leaves
`ro.system.product.cpu.abilist32` empty the vendor's value wins, and `system_server`
spins forever on `Got error connecting to zygote ... No such file or directory` —
bootanimation restarts every few seconds, kernel still up. An empty `abilist32`
is the fix, not the bug; do not copy 32-bit values from a CN donor.

Not the problem, both ruled out with evidence: SELinux (enforcing, zero denials)
and VNDK (the donor already ships `com.android.vndk.v30.apex`).

## Layout

    port.py           donor system side + stock vendor/odm -> EROFS images
                      applies the ABI fix and (default) ro.debuggable=1
    make_rom.sh       one-command driver: port -> my_stock skeleton -> super
    lib/legacy_bridge.py  Android 17 on the Android 11 vendor, see above
    build_super.sh    lpmake packer (OP9P geometry, virtual A/B, 11190403072 B)
    verify_super.py   parse and sanity-check LP metadata
    vet_donor.sh      donor triage: version, region, size, what gets bridged
    fixes/            build.prop fragments (only system.build.prop is wired)
    RES/              optional overlays copied into the ported tree
    lib/ bin/ tools/  python deps, erofs tools, lpmake

`my_*` partitions are `first_stage_mount` **without** `nofail`, so every one must
exist. `my_stock` is rebuilt as a skeleton (2.8 GB → ~221 KB) because the port
does not otherwise fit in super; its `build.prop`/`etc`/`applist` are kept.

`RELEASE=1` (`port.py --no-debuggable`) ships authenticated adb. Do not use it while porting: flashing
wipes userdata, so there is no adb key and a boot failure is otherwise blind.
