#!/bin/sh
# Tahoe lab: locally run with /bin/sh. No sudo, no network requests, stdout only.
set -eu
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH LC_ALL=C
bt_summary() {
  awk '
  /"controller_address"[[:space:]]*:/ {
    v=tolower($0); gsub(/-/,":",v)
    if (v ~ /00:00:00:00:00:00/ || v ~ /null/) addr="missing"
    else if (v ~ /[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]/) addr="present"
  }
  /"controller_transport"[[:space:]]*:/ {
    if (tolower($0) ~ /usb/) tr="USB"; else if(tolower($0) ~ /uart|h4bc/) tr="UART"
  }
  END{print "bt.transport=" (tr?tr:"unknown"); print "bt.address=" (addr?addr:"unknown")}'
}
usb_summary() {
  awk '
  function commit(){if(v==2652 && p==8674)bt++; if(v==3034 && p==33145)wifi++; v=p=-1}
  /\+-o / {commit()}
  /"idVendor" = [0-9]+$/ {v=$NF+0}
  /"idProduct" = [0-9]+$/ {p=$NF+0}
  END {commit(); if(NR==0){print "usb=unknown";exit};print "usb.0a5c:21e2=" bt+0; print "usb.0bda:8179=" wifi+0}'
}
if [ "${1:-}" = '--self-test' ]; then
  test "$(printf '%s\n' '"controller_address" : "AA-BB-CC-DD-EE-FF",' '"controller_transport" : "USB"' | bt_summary)" = "$(printf 'bt.transport=USB\nbt.address=present')"
  test "$(printf '%s\n' '"controller_address" : "NULL",' '"controller_transport" : "UART"' | bt_summary)" = "$(printf 'bt.transport=UART\nbt.address=missing')"
  test "$(printf '%s\n' '+-o A' '"idVendor" = 2652' '"idProduct" = 8674' '+-o B' '"idProduct" = 33145' '"idVendor" = 3034' '+-o C' '"idVendor" = 2652' '+-o D' '"idProduct" = 8674' | usb_summary)" = "$(printf 'usb.0a5c:21e2=1\nusb.0bda:8179=1')"
  echo 'parser self-test OK'; exit 0
fi
[ "$(uname -s)" = Darwin ] || { echo 'Run inside macOS only' >&2; exit 2; }
printf 'sample=%s\nbuild=%s\n' "$(date '+%Y-%m-%dT%H:%M:%S%z')" "$(sw_vers -buildVersion)"
for family in inet inet6; do
  route -n get -"$family" default 2>/dev/null | awk -v f="$family" '/interface:/ && $2 ~ /^en[0-9]+$/ {n=$2} END {print f ".default=" (n?n:"absent-or-other")}'
done
ifconfig -l | tr ' ' '\n' | awk '/^en[0-9]+$/ {print "interface=" $1}'
ioreg -p IOUSB -l -w 0 2>/dev/null | usb_summary
system_profiler -json SPBluetoothDataType -timeout 12 2>/dev/null | bt_summary
kmutil showloaded 2>/dev/null | awk '/as\.vit9696\.Lilu/{l=1} /as\.acidanthera\.BlueToolFixup/{b=1} /com\.rtlwifi\.macos\.driver/{w=1} /ai\.aneesiqbal\.ReimsGraphics/{g=1} /ai\.aneesiqbal\.RgfxGate/{r=1} /ai\.aneesiqbal\.graft/{a=1} /com\.apple\./{ok=1} END{if(!ok)print "kext=unknown";else printf "Lilu=%d BlueToolFixup=%d RtWlanU=%d Graft=%d ReimsGraphics=%d RgfxGate=%d\n",l,b,w,a,g,r}'
