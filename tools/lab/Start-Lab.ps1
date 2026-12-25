# Start only the offline, pinned P1a trial. Does not swap disks or arm -S.
param([Parameter(Mandatory)][ValidateSet('T3','T3b','N1')][string]$Trial)
$ErrorActionPreference='Stop'
$hash=@{T3='831C21E5316ACF1EADD5BF4C3F234D244FFA7F304381AC22A3E16E3797CE6BC8';T3b='5716FFEB9D6B1E49DC36FB58643B3D90C9584C968CDF9A62B3FE34BFBD68D976'}[$Trial]
$e='D:\Reims-Lab\P1a';$r="$e\root";$v="$r\data\reims-ctl\vms\macos-tahoe"
if($Trial -eq 'N1'){$hash='713B802E922B9575D06803E89D49108FE4CC85532423D843E2F61D8DE6E537F6'}
function Guard {
 if((Get-Process *qemu*,*reims* -ErrorAction Ignore) -or (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory -lt 78MB -or (Test-Path "$v\qmp.sock") -or (Test-Path "$v\qemu.pid")){throw 'busy or insufficient memory'}
 if((Get-FileHash "$v\opencore.qcow2").Hash -ne $hash){throw 'image mismatch'}
 if($Trial -eq 'N1'){
  if((Test-Path "$e\N1\staging") -or !(Test-Path "$e\N1\before\checksums.json" -PathType Leaf)){throw 'N1 isolation incomplete'}
  foreach($name in 'disk.qcow2','OVMF_VARS.fd','opencore.qcow2'){
   $saved=Get-Item -LiteralPath "$e\N1\before\$name"; $active=Get-Item -LiteralPath "$v\$name"
   if($saved.LinkType -or $active.LinkType -or !$saved.Length -or !$active.Length){throw 'unsafe N1 file'}
  }
 }
}
Guard
$check=& 'D:\Data\reims-go\plugins\data\reimscommunity.usb-redir\kit-258986204\Windows-USB\deps\python\python.exe' -B "$PSScriptRoot\LabPause.py" check
$expected=if($Trial -eq 'N1'){'normal'}else{'armed'}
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
 if($LASTEXITCODE -or $s -match 'D:[/\\]+Data[/\\]+reims-go|Reims-Lab[/\\]+(Backup|P1a[/\\]+N1)' -or (($s -cmatch '(?:^|\s)-S(?:\s|$)') -ne ($expected -eq 'armed')) -or $s -match 'usb-host|usb-redir' -or $s -notmatch 'qemu-xhci'){throw 'preview failed'}
 Guard
 $si=[Diagnostics.ProcessStartInfo]::new($exe);$si.WorkingDirectory=[IO.Path]::GetDirectoryName($exe);$si.UseShellExecute=$false;$si.ArgumentList.Add("--data-root=$r");$si.ArgumentList.Add('--start-vm=macos-tahoe');$pr=[Diagnostics.Process]::Start($si);"lab GUI PID=$($pr.Id)";$null=$pr.WaitForInputIdle(7500)
}finally{foreach($k in $old.Keys){[Environment]::SetEnvironmentVariable($k,$old[$k])}}
# Inspect with LabStatus before attaching; deliberately no automatic cont.
