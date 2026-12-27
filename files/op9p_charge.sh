#!/system/bin/sh
# SUPERVOOC -> HyperCharge. HyperOS learns the charger type from a uevent only
# Xiaomi kernels send; OnePlus's kernel reports it in sysfs instead. Send
# SystemUI the broadcast miui-services would have sent.
# quick_charge_type: 1 fast, 2 flash, 4 HyperCharge.
BAT=/sys/class/power_supply/battery
USB=/sys/class/power_supply/usb
[ -e $BAT/voocchg_ing ] || exit 0

send() {
  am broadcast --user 0 -a miui.intent.action.ACTION_QUICK_CHARGE_TYPE \
    --ei miui.intent.extra.quick_charge_type "$1" \
    --ei miui.intent.extra.POWER_MAX "$2" >/dev/null 2>&1
}

LAST=0
while true; do
  read -r ONLINE < $USB/online
  TYPE=0
  WATT=0
  if [ "$ONLINE" = 1 ]; then
    read -r VOOC < $BAT/voocchg_ing
    read -r KIND < $USB/fast_chg_type
    # fast_chg_type: 1 VOOC, 2 SUPERVOOC, 3 PD, 4 QC, larger = SUPERVOOC adapter id
    case "$KIND" in
      ''|*[!0-9]*|0) [ "$VOOC" = 1 ] && { TYPE=4; WATT=65; } ;;
      1) TYPE=2; WATT=30 ;;
      3|4) TYPE=1; WATT=18 ;;
      *) TYPE=4; WATT=65 ;;
    esac
  fi
  if [ $TYPE != $LAST ]; then
    send $TYPE $WATT
    log -t op9p_charge "vooc=$VOOC fast_chg_type=$KIND -> type $TYPE, ${WATT}W"
    LAST=$TYPE
  fi
  if [ "$ONLINE" = 1 ]; then sleep 1; else sleep 2; fi
done
