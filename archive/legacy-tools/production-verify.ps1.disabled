param([ValidateSet('status','wifi','bt')][string]$Mode='status')
$ErrorActionPreference='Stop'
$s=[Net.Sockets.Socket]::new([Net.Sockets.AddressFamily]::Unix,[Net.Sockets.SocketType]::Stream,[Net.Sockets.ProtocolType]::Unspecified)
try {
$s.Connect([Net.Sockets.UnixDomainSocketEndPoint]::new('D:\Data\reims-go\data\reims-ctl\vms\macos-tahoe\qmp.sock'))
$s.ReceiveTimeout=4000;$s.SendTimeout=4000
$stream=[Net.Sockets.NetworkStream]::new($s);$reader=[IO.StreamReader]::new($stream);$writer=[IO.StreamWriter]::new($stream,[Text.UTF8Encoding]::new($false));$writer.AutoFlush=$true
function CallQ($cmd,$fields=@{}){
 $writer.WriteLine((ConvertTo-Json -Compress -Depth 8 -InputObject @{execute=$cmd;arguments=$fields}))
 do {$line=$reader.ReadLine();if(!$line){throw 'Disconnected'};$r=ConvertFrom-Json -InputObject $line -AsHashtable}while($r.Contains('event'))
 if($r.error){throw $r.error.desc}; return $r['return']
}
if(!($reader.ReadLine()|ConvertFrom-Json).QMP){throw 'bad QMP'}
$null=CallQ qmp_capabilities
$state=CallQ query-status; $state.status
$hosts=CallQ human-monitor-command @{'command-line'='info usbhost'}
$hosts -split "`n" | where {$_ -match '0bda:8179|0a5c:21e2'}
foreach($k in 'wifi','bt'){
 $id="tahoe-duo-$k";$path="/machine/peripheral/$id"
 $vid,$product=if($k -eq 'wifi'){0xbda,0x8179}else{0xa5c,0x21e2}
 $pair='{0:x4}:{1:x4}' -f $vid,$product
 $existing=CallQ qom-list @{path='/machine/peripheral'} | where name -eq $id
 $new=$false
 if(!$existing -and $Mode -eq $k){
 if($state.status -ne 'running' -or [regex]::Matches($hosts,"(?i)USB device $pair\b").Count -ne 1){throw 'not running or not uniquely visible'}
 $null=CallQ device_add @{driver='usb-host';id=$id;bus='xhci.0';vendorid=$vid;productid=$product};$new=$true
 for($i=0;$i -lt 20;$i++){if((CallQ qom-get @{path=$path;property='attached'})){break};Start-Sleep -Milliseconds 200}
 }
 if($new -or $existing){
 $connected=CallQ qom-get @{path=$path;property='attached'}
 "$id attached=$connected"
 if($new -and !$connected){$null=CallQ device_del @{id=$id};'Removed failed route'}
 }
}
CallQ human-monitor-command @{'command-line'='info usb'}
}finally{$s.Dispose()}
