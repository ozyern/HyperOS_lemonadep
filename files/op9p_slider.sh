#!/system/bin/sh
# OnePlus alert slider on HyperOS: bottom = ring, middle = vibrate, top = silent.
# The kernel sends KEY_F3 on every move and keeps the position in tri_state
# (1 top, 2 middle, 3 bottom).
STATE=/proc/tristatekey/tri_state
[ -e $STATE ] || exit 0
while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 2; done

EV=
n=0
while [ -z "$EV" ] && [ $n -lt 30 ]; do
  EV=$(grep -A8 'Name="oplus,hall_tri_state_key"' /proc/bus/input/devices | sed -n 's/^H: Handlers=.*\(event[0-9]*\).*/\1/p' | head -n 1)
  [ -n "$EV" ] || sleep 2
  n=$((n + 1))
done
[ -n "$EV" ] || exit 0

LAST=
apply() {
  POS=$(cat $STATE)
  [ "$POS" = "$LAST" ] && return
  LAST=$POS
  case "$POS" in
    1) cmd audio set-ringer-mode SILENT ;;
    2) cmd audio set-ringer-mode VIBRATE ;;
    3) cmd audio set-ringer-mode NORMAL ;;
  esac >/dev/null 2>&1
}

apply
getevent -l /dev/input/$EV | while read -r line; do
  case "$line" in *KEY_F3*DOWN*) sleep 0.15; apply ;; esac
done
