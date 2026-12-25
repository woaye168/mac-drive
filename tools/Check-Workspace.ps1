# No start/repair, VM writes, device operations, network access or credential reads.
param([switch]$Lab,[string]$Python)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot\..").Path
if(!$Python){$Python='D:\Data\reims-go\plugins\data\reimscommunity.usb-redir\kit-258986204\Windows-USB\deps\python\python.exe'}
if(!(Test-Path -LiteralPath $Python -PathType Leaf)){throw 'Supply -Python with the path to a trusted Python 3.13 executable'}
foreach($dir in 'tools','drivers','tests','docs','manifests','plugins'){
 $p=Get-Item -LiteralPath "$root\$dir"
 if($p.Attributes -band [IO.FileAttributes]::ReparsePoint){throw "Unexpected link: $dir"}
}
$scripts=Get-ChildItem "$root\tools","$root\drivers" -Recurse -Filter '*.ps1' -File
foreach($p in $scripts){
 $t=$null;$e=$null;[void][Management.Automation.Language.Parser]::ParseFile($p.FullName,[ref]$t,[ref]$e)
 if($e.Count){throw "Syntax: $($p.Name) $e"}
}
"PowerShell syntax: $($scripts.Count) files"
& $Python -B -X utf8 "$root\tests\verify_workspace.py"
if($LASTEXITCODE){throw 'Workspace checks failed'}
if($Lab){
 if((Get-Process *qemu*,*reims* -ErrorAction Ignore)){throw 'Lab checks require no Reims/QEMU process'}
 $v='D:\Reims-Lab\P1a\root\data\reims-ctl\vms\macos-tahoe'
 foreach($n in 'qmp.sock','qemu.pid'){if(Test-Path -LiteralPath "$v\$n"){throw "Residual $n"}}
 if(Get-NetTCPConnection -State Listen|Where-Object LocalPort -eq 22222){throw 'Loopback port in use'}
 $m=ConvertFrom-Json -InputObject ([IO.File]::ReadAllText("$root\manifests\artifacts.json"))
 foreach($record in $m.files){
  $file=Get-Item -LiteralPath $record.path
  if(!$file.FullName.StartsWith('D:\Reims-Lab\') -or $file.LinkType -or $file.Length -gt 10MB -or $file.Length -ne $record.bytes){throw "Check size/path: $($file.Name)"}
  $p=$file.Directory;while($p){if($p.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Unexpected directory link'};$p=$p.Parent}
  if((Get-FileHash -LiteralPath $file.FullName).Hash -ne $record.sha256){throw "Asset differs: $($file.Name)"}
 }
 & $Python -B "$root\tools\lab\LabPause.py" check
 if($LASTEXITCODE){throw 'Lab registration/config failed'}
 $n1=@($m.files | Where-Object path -like '*/OpenCore-N1.qcow2')
 if($n1.Count -ne 1 -or (Get-FileHash -LiteralPath "$v\opencore.qcow2").Hash -ne $n1[0].sha256){throw 'Active image is not N1'}
 "Offline N1 metadata OK; host pin file present: $(Test-Path -LiteralPath "$root\local\guest.pin" -PathType Leaf). No VM disk scan or SSH connection."
}
