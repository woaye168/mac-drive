# Read-only reports for the isolated Tahoe guest. No password fallback.
param([ValidateSet('baseline','bluetooth','airport','n1','continuity')][string]$Report='baseline',[ValidateRange(1,120)][int]$Minutes=5)
$ErrorActionPreference='Stop'
. "$PSScriptRoot\GuestIdentity.ps1"
$session=Get-LabGuestIdentity
$lab=$session.Lab;$options=$session.Options
$script=[IO.File]::ReadAllText("$PSScriptRoot\..\guest\Tahoe-Check.sh").Replace("`r",'')
if($Report -eq 'continuity'){
 $check=[IO.File]::ReadAllText("$PSScriptRoot\..\guest\continuity.py").Replace("`r",'')
 $script+="`n/usr/bin/python3 -B - $Minutes <<'END_CONTINUITY'`n$check`nEND_CONTINUITY`n"
}
if($Report -in 'airport','n1'){
 $chain=[IO.File]::ReadAllText("$PSScriptRoot\..\guest\airport_chain.py").Replace("`r",'')
 $script+="`nsysctl -n kern.boottime`nuname -r`n/usr/bin/python3 -B - <<'END_AIRPORT_CHAIN'`n$chain`nEND_AIRPORT_CHAIN`n"
 $script+="`n"+@'
kmutil showloaded 2>/dev/null | awk '
 /com\.apple\.iokit\.IOSkywalkFamily /{sky=1}
 /com\.apple\.iokit\.IO80211FamilyLegacy /{legacy=1}
 /io\.github\.jomei9019\.AirPortRTW /{rtw=1}
 /io\.github\.zekri\.RTL8188EAirport /{rtl=1}
 END{if (!sky) print "airport.dependencies=unconfirmed"; else printf "IOSkywalkFamily=1 IO80211FamilyLegacy=%d AirPortRTW=%d RTL8188EAirport=%d\n",legacy,rtw,rtl}'
networksetup -listallhardwareports | awk '/Hardware Port:/{wifi=($0~/Wi-Fi/)} wifi && /Device: en[0-9]+$/{print "airport.hardware-port=" $2;n++} END{if (!n)print "airport.hardware-port=not-observed"}'
osascript -l JavaScript -e 'ObjC.import("CoreWLAN");var names=ObjC.deepUnwrap($.CWWiFiClient.interfaceNames)||[]; "airport.CoreWLAN="+(names.filter(function(n){return /^en[0-9]+$/.test(n)}).join(",")||"none")'
csrutil status
csrutil authenticated-root status
spctl --status
'@
}
if($Report -eq 'n1'){
 if(!($lab -match 'named usb-host objects: 0$') -or !($lab -match '^0bda:8179 .* absent$')){throw 'N1 requires no physical USB forwarding'}
 $script+="`n"+@'
if test "$(stat -f %Su /dev/console)" = aye; then echo console=aye; else echo console=not-ready; fi
launchctl list | awk '$3=="com.reimsgo.guest-tools" && $1~/^[0-9]+$/ {n++} END {print "guest-tools.running=" n+0}'
system_profiler SPDisplaysDataType -timeout 12 | awk '/Chipset Model:|Metal Support:|Resolution:/{print}'
kmutil showloaded 2>/dev/null | awk '/io\.github\.zekri\.RTL8188EAirport / {print $6,$7}'
/usr/bin/log show --last boot --style compact --predicate 'eventMessage CONTAINS[c] "RTL8188EAirport"' | awk '/RTL8188EAirport/ && /kernel\[|kernelmanagerd\[|kextd\[/{n++;if(tolower($0)~/error|not load|fail|invalid|unsupported|reject|denied|unresolved/)e++} END{print "n1.log-matches=" n+0,"possible-errors=" e+0}'
'@
}
if($Report -eq 'bluetooth'){
 $script+="`nminutes=$Minutes`n"+@'
boot=$(sysctl -n kern.boottime | awk '{print $4+0}')
case "$boot" in ''|0|*[!0-9]*) echo 'Unknown boot time' >&2; exit 1;; esac
since=$(($(date +%s)-minutes*60))
if [ "$since" -lt "$boot" ]; then since=$boot; fi
start=$(date -r "$since" '+%Y-%m-%d %H:%M:%S')
printf 'log.start=%s\n' "$start"
/usr/bin/log show --start "$start" --style compact --predicate 'process == "BlueTool" OR process == "bluetoothd" OR process == "kernel"' | awk '
 /enumerated 0x0a5c\/21e2/ {emit("bt-enumerated")}
 /FindTransportType -- UART Transport/ {emit("UART")}
  /FindTransportType -- USB Transport/ {emit("USB")}
  /idProduct = 0x21[Ee]2/ {emit("BCM-product-read")}
  /Use internal Bluetooth USB Host Controller/ {emit("internal-selected")}
  /Use external Bluetooth USB Host Controller/ {emit("external-selected")}
  /Can.*obtain vendorID and productID/ {emit("selection-retry")}
  /Status event: ScanStarted.*BT_SUCCESS/ {emit("scan-start-ok")}
  /bluetoothd\[/ && tolower($0) ~ /device found/ && tolower($0) ~ /rssi/ && tolower($0) !~ /no device found|0 device found|not found|error|fail/ {
    emit("discovery-rssi-events")
    if(tolower($0) ~ /classic/)emit("classic-rssi-events")
  }
  /Transport layer initialization failed|HCI command timeout|HCI Reset failed/ {emit("transport-error-records")}
  /[Ii]nquiry state changed: On/ {emit("inquiry-on")}
  /[Ii]nquiry state changed: Off/ {emit("inquiry-off")}
  /Unable to open .*cu[.]BLTH/ {emit("missing-BLTH")}
  /UART open.*cu[.]BLTH.*port failed to appear/ {emit("BLTH-port-timeout")}
  /Failed to initialize transport H4BC/ {emit("H4BC-init-failed")}
 /BlueTool timed out running boot script/ {emit("timeout")}
 /BT_ERROR_STACK_NOT_READY/ {emit("stack-not-ready")}
 function emit(t) {if(!count[t]++)first[t]=$1" "$2;last[t]=$1" "$2}
  END{for(t in count) print t, count[t], "first=" first[t], "last=" last[t]; if(!length(count))print "No matching log records; inconclusive"}'
/usr/sbin/system_profiler -json SPBluetoothDataType -timeout 12 | /usr/bin/osascript -l JavaScript -e '
ObjC.import("Foundation");
var input = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile;
var controllers = JSON.parse($.NSString.alloc.initWithDataEncoding(input, $.NSUTF8StringEncoding).js).SPBluetoothDataType;
if (!Array.isArray(controllers) || controllers.length !== 1) throw Error("Ambiguous Bluetooth report");
var c = controllers[0], list = c.device_connected || c.devices_connected;
var state = (c.controller_properties || {}).controller_state;
"bt.power=" + (state === "attrib_on" ? "on" : state === "attrib_off" ? "off" : "unknown") + " connected-list=" + (Array.isArray(list) ? list.length : "not-reported");'
'@
}
($script+"`n# end") | ssh.exe @options '/bin/sh -s'
if($LASTEXITCODE){throw "Guest report failed ($LASTEXITCODE)"}
