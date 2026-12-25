# Offline assembly by default. Check and Package require an already-authorized online P1a guest.
param([ValidateSet('Plan','Check','Package')][string]$Mode='Plan')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot\..\..").Path
$parts=foreach($name in 'checks/imports.py','checks/layout.py','build.py'){
    [IO.File]::ReadAllText((Join-Path $PSScriptRoot $name)).Replace("`r",'')
}
$program=($parts -join "`n")+"`n# end"
if($Mode -eq 'Plan'){
    "Offline assembly: $($parts.Count) units, $($program.Length) characters; no guest connection or write."
    return
}
. "$root\tools\lab\GuestIdentity.ps1"
$session=Get-LabGuestIdentity;$options=$session.Options
if(!($session.Lab -match '0bda:8179 .* absent$')){throw 'Build only with the wireless dongle absent'}
$cmd='test "$(id -un)" = aye && test "$(sw_vers -buildVersion)" = 25G429 && /usr/bin/python3 -B -'
if($Mode -eq 'Package'){$cmd+=' --n1'}
$result=@($program | ssh.exe @options $cmd);$exitCode=$LASTEXITCODE
$result | Where-Object {$_ -notlike 'N1 ZIP*'}
if($exitCode -or $result -notcontains 'Build scratch removed: True' -or $result -notcontains 'All unmatched including non-WiFi: 0'){throw 'Build or verification incomplete'}
if($Mode -eq 'Check'){return}
$zip=@($result -cmatch '^N1 ZIP [A-Za-z0-9+/=]+$')
if($zip.Count -ne 1){throw 'Ambiguous package output'}
$bytes=[Convert]::FromBase64String($zip[0].Substring(7));$hash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes))
if($result -notcontains "N1 SHA256 $hash"){throw 'Package digest mismatch'}
$dir=Join-Path $root '.work'
if(!(Test-Path -LiteralPath $dir)){[void](New-Item -ItemType Directory -Path $dir)}
if((Get-Item -Force -LiteralPath $dir).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Unsafe scratch path'}
$path=Join-Path $dir "N1-$hash.zip"
$stream=[IO.File]::Open($path,'CreateNew','Write','None');try{$stream.Write($bytes)}finally{$stream.Dispose()}
if((Get-FileHash -LiteralPath $path).Hash -ne $hash){throw 'Package write mismatch'}
"Candidate only; NOT installed or approved: $path"
