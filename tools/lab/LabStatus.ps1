# Read-only by default. Changes require an explicit switch.
param([switch]$EnsureLoopback,[switch]$AttachBluetooth,[switch]$ContinueWithBluetooth,[switch]$AttachWifi,
      [int]$AttachWifiAfterBluetoothPid=0)
$ErrorActionPreference='Stop'
if($AttachWifiAfterBluetoothPid -and ($EnsureLoopback -or $AttachBluetooth -or $ContinueWithBluetooth -or $AttachWifi)){throw 'Dual Wi-Fi attachment must be a separate operation'}
$root='D:\Reims-Lab\P1a\root'
$dir="$root\data\reims-ctl\vms\macos-tahoe"
$q=@(Get-CimInstance Win32_Process -Filter "Name='qemu-system-x86_64.exe'")
if(!$q.Count){ if($EnsureLoopback -or $AttachBluetooth -or $ContinueWithBluetooth -or $AttachWifi -or $AttachWifiAfterBluetoothPid){throw 'Experiment offline'}; 'Offline';return }
if($q.Count -ne 1 -or !$q[0].ExecutablePath.StartsWith($root+'\') -or !$q[0].CommandLine.Contains("$dir\qmp.sock") -or $q[0].CommandLine -match 'D:[/\\]+Data[/\\]+reims-go'){throw 'Unexpected instance or production reference'}
"Lab PID $($q[0].ProcessId) | started $($q[0].CreationDate.ToString('o'))"
$s=[Net.Sockets.Socket]::new([Net.Sockets.AddressFamily]::Unix,[Net.Sockets.SocketType]::Stream,[Net.Sockets.ProtocolType]::Unspecified)
try {
 $s.Connect([Net.Sockets.UnixDomainSocketEndPoint]::new("$dir\qmp.sock"));$s.ReceiveTimeout=4000;$s.SendTimeout=4000
 $stream=[Net.Sockets.NetworkStream]::new($s);$rd=[IO.StreamReader]::new($stream);$wr=[IO.StreamWriter]::new($stream,[Text.UTF8Encoding]::new($false));$wr.AutoFlush=$true
 if(!($rd.ReadLine()|ConvertFrom-Json).QMP){throw 'Not QMP'}
 function ReadLab($cmd,$a=@{}){
  $wr.WriteLine((ConvertTo-Json -Compress -InputObject @{execute=$cmd;arguments=$a}));do{$line=$rd.ReadLine();if(!$line){throw 'EOF'};$m=$line|ConvertFrom-Json -AsHashtable}while($m.Contains('event'));if($m.error){throw $m.error.desc};$m['return']
 }
 $null=ReadLab qmp_capabilities;$state=(ReadLab query-status).status;$state
 $seen=@();foreach($disk in (ReadLab query-block)){
  $v=$disk['inserted'];if(!$v){continue};$file=[IO.Path]::GetFullPath($v['file']);if(!$file.StartsWith($root+'\')){throw 'Disk outside lab'}
  if($v['backing_file'] -or $v['image']['backing-filename']){throw 'Unexpected backing chain'}
  $seen+=$disk.device;"$($disk.device) $([IO.Path]::GetFileName($file)) readOnly=$($v['ro'])"
 }
 foreach($id in 'pflash0','pflash1','opencore','disk','reimstools'){if($id -notin $seen){throw "Missing $id"}}
  $usb=ReadLab human-monitor-command @{'command-line'='info usb'}
  $usb
  if($ContinueWithBluetooth -and ($state -ne 'prelaunch' -or $q[0].CommandLine -cnotmatch '(?:^|\s)-S(?:\s|$)' -or $EnsureLoopback)){throw 'Only a dedicated -S prelaunch may be resumed here'}
  $confirmedBt=$false
  $hosts=ReadLab human-monitor-command @{'command-line'='info usbhost'}
  $routes=@(ReadLab qom-list @{path='/machine/peripheral'} | Where-Object {$_['type'] -eq 'child<usb-host>'})
  function AddLabWifi {
   $dev=@(Get-PnpDevice -PresentOnly | Where-Object InstanceId -like 'USB\VID_0BDA&PID_8179\*')
   if($dev.Count -ne 1 -or $dev[0].Status -ne 'OK' -or $dev[0].Service -ne 'WINUSB' -or $dev[0].FriendlyName -ne '802.11n NIC'){throw 'Wi-Fi identity not confirmed'}
   if([regex]::Matches($hosts,'(?i)USB device 0bda:8179\b').Count -ne 1 -or $hosts -ne (ReadLab human-monitor-command @{'command-line'='info usbhost'})){throw 'Unstable or ambiguous host list'}
   $null=ReadLab device_add @{driver='usb-host';id='tahoe-duo-wifi';bus='xhci.0';port='5';vendorid=3034;productid=33145;'reset-on-close'=$false}
   'Wi-Fi hotplug requested; verify actual attachment with a fresh status query.'
  }
  if($AttachWifi){
   if($AttachBluetooth -or $ContinueWithBluetooth -or $EnsureLoopback -or $state -ne 'running' -or $routes.Count -or $usb -match 'Port [56],'){throw 'Not a clean running Wi-Fi trial'}
   AddLabWifi
   return
  }
  if($AttachBluetooth){
   if($state -notin 'running','prelaunch' -or $routes.Count -or $usb -match 'Port [56],'){throw 'Not a clean single-device test'}
   $dev=@(Get-PnpDevice -PresentOnly | Where-Object InstanceId -like 'USB\VID_0A5C&PID_21E2\*')
   if($dev.Count -ne 1 -or $dev[0].Status -ne 'OK' -or $dev[0].Service -ne 'WINUSB' -or $dev[0].FriendlyName -notlike 'BCM920702*'){throw 'Bluetooth identity not confirmed'}
   $x=[regex]::Matches($hosts,'(?i)Bus (\d+), Addr (\d+), Port [^\n]+\n\s*Class e0: USB device 0a5c:21e2, BCM920702\b')
   if($x.Count -ne 1 -or [regex]::Matches($hosts,'(?i)0a5c:21e2').Count -ne 1 -or $hosts -ne (ReadLab human-monitor-command @{'command-line'='info usbhost'})){throw 'Host list changed or device ambiguous'}
   "Bluetooth request: $([DateTimeOffset]::Now.ToString('o'))"
   $null=ReadLab device_add @{driver='usb-host';id='tahoe-duo-bt';bus='xhci.0';port='6';hostbus=[int]$x[0].Groups[1].Value;hostaddr=[int]$x[0].Groups[2].Value;'reset-on-close'=$false}
   $usb=ReadLab human-monitor-command @{'command-line'='info usb'}
   if($usb -notmatch 'Port 6, [^\n]*Product BCM920702[^\n]*ID: tahoe-duo-bt' -or !(ReadLab qom-get @{path='/machine/peripheral/tahoe-duo-bt';property='attached'})){
    $null=ReadLab device_del @{id='tahoe-duo-bt'};throw 'Could not confirm target; removal requested'
   }
   $usb
   $routes=@(ReadLab qom-list @{path='/machine/peripheral'} | Where-Object {$_['type'] -eq 'child<usb-host>'})
   if((ReadLab query-status).status -ne $state){throw 'Run state changed'}
  }
  "USB snapshot $([DateTimeOffset]::Now.ToString('o')) | named usb-host objects: $($routes.Count)"
  foreach($key in 'bt','wifi'){
   $pair,$port=if($key -eq 'bt'){'0a5c:21e2',6}else{'0bda:8179',5}
   $count=[regex]::Matches($hosts,"(?i)USB device $pair\b").Count
   $id="tahoe-duo-$key"
   $prefix="$pair hostMatches=$count expectedPort=$port"
   if(!($routes|Where-Object {$_['name'] -eq $id})){"$prefix route=$id absent";continue}
   $props=@{}
   foreach($field in 'vendorid','productid','hostbus','hostaddr','port','attached'){
    $props[$field]=ReadLab qom-get @{path="/machine/peripheral/$id";property=$field}
   }
   $match=('{0:x4}:{1:x4}' -f $props.vendorid,$props.productid) -eq $pair
   $source='VID/PID filter'
   if(!$props.vendorid -and !$props.productid -and $props.hostbus -and $props.hostaddr){
    $source='physical address correlation'
    $match=($count -eq 1 -and $hosts -match "(?i)Bus $($props.hostbus), Addr $($props.hostaddr), Port [^\n]+\n\s*Class [0-9a-f]+: USB device $pair\b")
   }
   $line=[regex]::Match($usb,"(?m)Device (\d+)\.(\d+), Port $port, [^\n]*ID: $id\s*$")
    $addressed=$line.Success -and [int]$line.Groups[2].Value -gt 0
    if($key -eq 'bt' -and $match -and $count -eq 1 -and $props.attached -and $props.port -eq '6' -and $line.Success -and $line.Value -match 'Product BCM920702'){$confirmedBt=$true}
   "$prefix idMatch=$match ($source) attached=$($props.attached) portMatch=$($props.port -eq [string]$port -and $line.Success) addressAssigned=$addressed"
  }
 $network=ReadLab human-monitor-command @{'command-line'='info network'}
 "virtio-net present: $($network -match 'virtio-net')"
 function GetLabForward {
  $rules=ReadLab human-monitor-command @{'command-line'='info usernet'}
  if($rules -notmatch '(?m)Hub .*\(net0\):'){throw 'Unexpected usernet output'}
  $listeners=@(Get-NetTCPConnection -State Listen | Where-Object LocalPort -eq 22222)
  $rows=@($rules -split "`n" | Where-Object {$_ -match 'TCP\[HOST_FORWARD\]\s+\S+\s+\S+\s+22222\s'})
  if(!$listeners.Count -and !$rows.Count){return $false}
  if($listeners.Count -ne 1 -or $listeners[0].OwningProcess -ne $q[0].ProcessId -or $listeners[0].LocalAddress -ne '127.0.0.1' -or $rows.Count -ne 1 -or $rows[0] -notmatch 'TCP\[HOST_FORWARD\]\s+\S+\s+127\.0\.0\.1\s+22222\s+10\.0\.2\.15\s+22\s'){
   throw 'Conflicting listener or unexpected destination. No further actions.'
  }
  return $true
 }
 $ready=GetLabForward
 if($EnsureLoopback -and !$ready){
  if($state -ne 'running' -or $q[0].CommandLine -notmatch '(?:^|\s)-netdev user,id=net0,ipv6=off(?:\s|$)' -or $network -notmatch 'virtio-net'){throw 'Unexpected network or guest state'}
  $reply=ReadLab human-monitor-command @{'command-line'='hostfwd_add net0 tcp:127.0.0.1:22222-10.0.2.15:22'}
  if($reply){throw $reply}
  $ready=GetLabForward
  if(!$ready){throw 'Forward not confirmed'}
 }
  if($AttachWifiAfterBluetoothPid){
   if($q[0].ProcessId -ne $AttachWifiAfterBluetoothPid -or $q[0].CommandLine -cnotmatch '(?:^|\s)-S(?:\s|$)' -or $state -ne 'running' -or !$ready -or $network -notmatch 'virtio-net'){throw 'Not the verified paused-start instance'}
   if(!$confirmedBt -or $routes.Count -ne 1 -or $usb -match 'Port 5,' -or $seen.Count -ne 5){throw 'Expected only verified Bluetooth on port 6'}
   if((ReadLab query-status).status -ne 'running' -or !(ReadLab qom-get @{path='/machine/peripheral/tahoe-duo-bt';property='attached'})){throw 'Bluetooth or run state changed'}
   AddLabWifi
   return
  }
  if($ContinueWithBluetooth){
   if(!$confirmedBt -or $routes.Count -ne 1 -or $network -notmatch 'virtio-net' -or (ReadLab query-status).status -ne 'prelaunch'){throw 'Bluetooth prelaunch evidence incomplete; not resuming'}
   if(!(ReadLab qom-get @{path='/machine/peripheral/tahoe-duo-bt';property='attached'})){throw 'Bluetooth no longer attached'}
   "First continue requested: $([DateTimeOffset]::Now.ToString('o'))"
   $null=ReadLab cont
   if((ReadLab query-status).status -ne 'running'){throw 'Could not confirm running state'}
  }
 "Loopback 127.0.0.1:22222 -> guest TCP 22: $ready (forwarding only, not login)"
}finally{$s.Dispose()}
