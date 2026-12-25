# Dot-source from lab tools. Verify local pin, alias, known_hosts and QEMU before SSH.
function Get-LabGuestIdentity {
    $lab=& "$PSScriptRoot\LabStatus.ps1"
    if(!($lab -match 'guest TCP 22: True') -or $lab -notcontains 'running'){throw 'No verified running lab with loopback forwarding'}
    $pin=Get-Item -LiteralPath "$PSScriptRoot\..\..\local\guest.pin" -Force -ErrorAction Stop
    if($pin.LinkType -or $pin.Length -gt 128){throw 'Unexpected local pin file'}
    $expected=[IO.File]::ReadAllText($pin.FullName).Trim()
    if($expected -cnotmatch '^SHA256:[A-Za-z0-9+/]{43}$'){throw 'Reconfirm host identity locally'}
    $aliasName='aye-local-mac'
    $settings=ssh.exe -G $aliasName 2>$null
    if($LASTEXITCODE -or ($settings -match '^(proxycommand|proxyjump|hostkeyalias) (?!none$)')){throw 'Unexpected proxy or host key alias'}
    foreach($row in 'hostname 127.0.0.1','user aye','port 22222','forwardagent no'){
        if($settings -notcontains $row){throw "Unexpected SSH setting: expected $row"}
    }
    $known=Join-Path $env:USERPROFILE '.ssh\known_hosts'
    $pub=@(ssh-keygen.exe -F '[127.0.0.1]:22222' -f $known | Where-Object {$_ -match ' ssh-ed25519 '})
    if($LASTEXITCODE -or $pub.Count -ne 1){throw 'Expected one known Ed25519 host key'}
    $fp='SHA256:'+([Convert]::ToBase64String([Security.Cryptography.SHA256]::HashData([Convert]::FromBase64String(($pub[0] -split '\s+')[2])))).TrimEnd('=')
    if($fp -cne $expected){throw 'Host key changed; stop and verify locally'}
    $options=@('-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519','-o','ClearAllForwardings=yes','-o','UpdateHostKeys=no','-o','ForwardAgent=no','-o','ConnectTimeout=6','-o','GlobalKnownHostsFile=none','-o','UserKnownHostsFile=~/.ssh/known_hosts','-o','IdentitiesOnly=yes','-o','ControlMaster=no','-o','ControlPath=none',$aliasName)
    [pscustomobject]@{Lab=$lab;Options=$options}
}
