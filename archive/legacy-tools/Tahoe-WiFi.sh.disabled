#!/bin/sh
# Stream over verified lab SSH. Never changes network services, routes, or credentials.
set -eu
PATH=/usr/bin:/bin:/usr/sbin:/sbin; export PATH LC_ALL=C
# Require a direct USB device -> interface -> RtWlanU -> Ethernet interface chain.
parse_tree() {
 awk '
 /\+-o / {
   depth=index($0,"+-o"); if(depth==1){v=p=0;usb=($0~/class IOUSBHostDevice,/)}
   if(depth<=3) iface=(depth==3 && /class IOUSBHostInterface,/)
   if(depth<=5) driver=(depth==5 && iface && /class RtWlanU,/)
   if(depth<=7) net=(depth==7 && driver && /class IO(Ethernet|Network)Interface,/)
   next
 }
 depth==1 && /"idVendor" = 3034$/ {v=1}
 depth==1 && /"idProduct" = 33145$/ {p=1}
 usb && v && p && net && depth==7 && /"BSD Name" = "en[1-9][0-9]*"$/ {gsub(/"/,"",$NF);print $NF}'
}
if [ "${1:-}" = --self-test ]; then
 fixture='+-o NIC <class IOUSBHostDevice, id 0x1>
  |   "idVendor" = 3034
  |   "idProduct" = 33145
  +-o port <class IOUSBHostInterface, id 0x2>
    +-o driver <class RtWlanU, id 0x3>
      +-o en3 <class IOEthernetInterface, id 0x4>
            "BSD Name" = "en3"'
 test "$(printf '%s\n' "$fixture" | parse_tree)" = en3
 for sub in 's/en3/en0/g' 's/33145/8674/' 's/RtWlanU/Other/' 's/3034/2652/' 's/IOUSBHostInterface/Other/'; do
   test -z "$(printf '%s\n' "$fixture" | sed "$sub" | parse_tree)"
 done
 echo 'Wi-Fi parser: 1 positive and 5 rejection cases passed';exit 0
fi
stop(){ echo "wifi.not-verified=$1"; exit 0; }
default_if(){ route -n get -inet default | awk '/interface:/{print $2}'; }
scoped_if(){ route -n get -ifscope "$nic" 1.1.1.1 | awk '/interface:/{print $2}'; }
counts(){ netstat -ibn -I "$nic" | awk -v n="$nic" '$1==n && $3~/^<Link#/ && $7~/^[0-9]+$/ && $10~/^[0-9]+$/ {print $7,$10}'; }
[ "$(default_if)" = en0 ] || stop default-route-changed
nic=$(ioreg -p IOService -r -c IOUSBHostDevice -l -w0 | parse_tree)
case "$nic" in ''|en0|*[!a-z0-9]*) stop missing-or-ambiguous-RTL8188EU-interface;; esac
echo "wifi.interface=$nic"
kmutil showloaded 2>/dev/null | awk '/com\.rtlwifi\.macos\.driver /{ok=1} END{exit !ok}' || stop driver-not-loaded
[ "$(scoped_if)" = "$nic" ] || stop no-scoped-route
ip=$(ipconfig getifaddr "$nic") || stop no-ipv4
case "$ip" in ''|169.254.*|127.*|0.*) stop unusable-ipv4;; esac
[ "$ip" != "$(ipconfig getifaddr en0)" ] || stop ambiguous-ipv4
[ "${1:-}" = --probe ] || stop local-checks-only
before=$(counts);set -- $before;[ $# = 2 ] || stop missing-counters
rx=$1;tx=$2
# Literal IP avoids DNS over en0. No proxy, cookies, redirects, config file or TLS exceptions.
result=$(curl -q -4 --noproxy '*' --interface "if!$nic" --connect-timeout 6 --max-time 12 -fsS -o /dev/null -w '%{local_ip} %{http_code}' https://1.1.1.1/cdn-cgi/trace) || stop scoped-https-failed
[ "$result" = "$ip 200" ] || stop unexpected-source-or-status
set -- $(counts);[ $# = 2 ] && [ "$1" -gt "$rx" ] && [ "$2" -gt "$tx" ] || stop no-bidirectional-traffic
[ "$(default_if)" = en0 ] && [ "$(scoped_if)" = "$nic" ] && [ "$(ipconfig getifaddr "$nic")" = "$ip" ] || stop route-or-source-changed
echo "wifi.verified=$nic HTTPS=200 source=matched rx+tx=increased default=en0"
