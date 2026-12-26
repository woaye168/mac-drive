# Start only the offline, pinned P1a trial. Does not swap disks or arm -S.
param([Parameter(Mandatory)][ValidateSet('T3','T3b','N1','N2','N2A','N2B','N2C','N2D','N2E','N2F','N2G','N5A','N5B','N5C')][string]$Trial)
$ErrorActionPreference='Stop'
$hash=@{T3='831C21E5316ACF1EADD5BF4C3F234D244FFA7F304381AC22A3E16E3797CE6BC8';T3b='5716FFEB9D6B1E49DC36FB58643B3D90C9584C968CDF9A62B3FE34BFBD68D976'}[$Trial]
$e='D:\Reims-Lab\P1a';$r="$e\root";$v="$r\data\reims-ctl\vms\macos-tahoe"
if($Trial -eq 'N1'){$hash='713B802E922B9575D06803E89D49108FE4CC85532423D843E2F61D8DE6E537F6'}
if($Trial -eq 'N2'){$hash='D514D3DED85BFFA97A65B86A6422A36BB60134E823074A5FFA16D0A0D45FC389'}
$variants=[ordered]@{
 N2A='D0D40A0A796C8A6C3179824E8A8CE2386F0084E112E1816D88589B270E34BE82'
 N2B='A998C63A339DA7090BBB846F67C455C6106AD145EBF2EED294E12857F41E21AB'
 N2C='FAFA2C6E2FAD0AE4D575F16C3CAC812F773212095267F5C1ED1BF1332CE6E057'
 N2D='1500E9F755C7505F54FBFB8CFC5559C53CBBB5D4812E95B0702506F69DE47177'
 N2E='BA690ADA573B1997F7F0F1B4A627E29DCC5F722822EED9ECA8192F47AE37A9AE'
 N2F='2B4C2C2CB681164165CD98665F93ED1260DF002C214488DFC8269DDAE1FE2BC3'
 N2G='29E76D817658024302B918A86CCD3FD5E182ADC3BE76998E95E42AACC3FAF29E'
 N5A='476046F21610D2AA0F54B7F9BA4445FEBD4B41A112B6748C63F517D61C6E5AEA'
 N5B='2AEF0EF515CE0022DCF5257DEC7FE7BEA02BF096AD2919B9173422F880A640F3'
 N5C='FCD824D82DB852374AB7182E4BD71FBBC2673BBBB41D4006C6D7FB1D0ACEF71B'
}
$recovery=$Trial
if($variants.Contains($Trial)){$hash=$variants[$Trial];$recovery='N2'}
function Guard {
 if((Get-Process *qemu*,*reims* -ErrorAction Ignore) -or (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory -lt 78MB -or (Test-Path "$v\qmp.sock") -or (Test-Path "$v\qemu.pid")){throw 'busy or insufficient memory'}
 if((Get-FileHash "$v\opencore.qcow2").Hash -ne $hash){throw 'image mismatch'}
 if(Test-Path "$e\N5*\pending.qcow2"){throw 'Incomplete dual trial switch'}
 if($Trial -like 'N5*'){
  if((Get-FileHash -LiteralPath "$e\N5A\before\checksums.json").Hash -ne '6B5D268AECFBB25FDD7CB02D54A76DB303C419B2B7D013432B228A6D7D351CCE'){throw 'N2G recovery index changed'}
  if((Get-FileHash -LiteralPath "$e\N5A\before\opencore.qcow2").Hash -ne $variants['N2G']){throw 'N2G recovery boot changed'}
  $mem=Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory
  if(!$mem -or ($mem.CommitLimit-$mem.CommittedBytes) -lt 78GB){throw 'Insufficient commit margin'}
  foreach($n in 'disk.qcow2','OVMF_VARS.fd','opencore.qcow2'){
   $original=Get-Item -LiteralPath "$e\N5A\before\$n"
   if($original.LinkType -or !$original.Length){throw 'Invalid N2G recovery file'}
  }
 }
 if($recovery -in 'N1','N2'){
  if((Test-Path "$e\N1\staging") -or (Test-Path "$e\N2\staging") -or (Test-Path "$e\N2*\pending.qcow2") -or !(Test-Path "$e\N1\before\checksums.json" -PathType Leaf) -or !(Test-Path "$e\$recovery\before\checksums.json" -PathType Leaf)){throw 'Isolation incomplete'}
  if($recovery -eq 'N2' -and (Get-FileHash "$e\N2\before\opencore.qcow2").Hash -ne '713B802E922B9575D06803E89D49108FE4CC85532423D843E2F61D8DE6E537F6'){throw 'Wrong recovery boot image'}
  if($variants.Contains($Trial)){
   $prior='D514D3DED85BFFA97A65B86A6422A36BB60134E823074A5FFA16D0A0D45FC389'
   foreach($name in $variants.Keys){
    if((Get-FileHash -LiteralPath "$e\$name\previous.qcow2").Hash -ne $prior){throw 'Wrong prior image'}
    if($Trial -eq $name){break};$prior=$variants[$name]
   }
  }
  foreach($name in 'disk.qcow2','OVMF_VARS.fd','opencore.qcow2'){
   $saved=Get-Item -LiteralPath "$e\$recovery\before\$name"; $active=Get-Item -LiteralPath "$v\$name"
   if($saved.LinkType -or $active.LinkType -or !$saved.Length -or !$active.Length){throw 'unsafe trial file'}
  }
 }
}
Guard
$check=& 'D:\Data\reims-go\plugins\data\reimscommunity.usb-redir\kit-258986204\Windows-USB\deps\python\python.exe' -B "$PSScriptRoot\LabPause.py" check
$expected=if($Trial -like 'N5*' -or $recovery -notin 'N1','N2'){'armed'}else{'normal'}
if($LASTEXITCODE -or $check -notmatch "current state: $expected"){throw 'Unexpected pause state'}
$exe="$r\downloads\app\reims-go-v0.3.2-dev-3b1ec62-windows-amd64.exe"
$ctl="$r\runtimes\b179047\bin\reims-ctl.exe"
$envs=@{XDG_CONFIG_HOME="$r\config";XDG_DATA_HOME="$r\data";XDG_CACHE_HOME="$r\cache";TEMP="$e\tmp";TMP="$e\tmp";REIMS_GO_DATA_ROOT=$r;REIMS_GO_LOCATION_FILE="$e\location.json";REIMS_CTL_QEMU="$r\runtimes\b179047\qemu\bin\qemu-system-x86_64.exe";WEBVIEW2_USER_DATA_FOLDER="$e\webview";LOCALAPPDATA="$e\local";APPDATA="$e\roaming"}
foreach($p in @($v,$exe,$ctl,"$v\opencore.qcow2","$v\disk.qcow2","$v\OVMF_VARS.fd")+$envs.Values){
 if($p -eq "$e\location.json" -and !(Test-Path -LiteralPath $p)){$p=$e}
 $item=Get-Item -LiteralPath $p -Force
 while($item){if($item.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'path alias'};if($item.PSIsContainer){$item=$item.Parent}else{$item=$item.Directory}}
}
$old=@{}
try{
 foreach($k in $envs.Keys){$old[$k]=[Environment]::GetEnvironmentVariable($k);[Environment]::SetEnvironmentVariable($k,$envs[$k])}
 $s=(& $ctl command macos-tahoe) -join "`n"
  if($LASTEXITCODE -or $s -match 'D:[/\\]+Data[/\\]+reims-go|Reims-Lab[/\\]+(Backup|P1a[/\\]+N\d+)' -or (($s -cmatch '(?:^|\s)-S(?:\s|$)') -ne ($expected -eq 'armed')) -or $s -match 'usb-host|usb-redir' -or $s -notmatch 'qemu-xhci'){throw 'preview failed'}
 Guard
 $si=[Diagnostics.ProcessStartInfo]::new($exe);$si.WorkingDirectory=[IO.Path]::GetDirectoryName($exe);$si.UseShellExecute=$false;$si.ArgumentList.Add("--data-root=$r");$si.ArgumentList.Add('--start-vm=macos-tahoe');$pr=[Diagnostics.Process]::Start($si);"lab GUI PID=$($pr.Id)";$null=$pr.WaitForInputIdle(7500)
}finally{foreach($k in $old.Keys){[Environment]::SetEnvironmentVariable($k,$old[$k])}}
# Inspect with LabStatus before attaching; deliberately no automatic cont.
