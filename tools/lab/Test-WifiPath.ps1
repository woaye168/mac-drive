# The user selects a temporary test hotspot in macOS. Never accept names or passwords.
param([switch]$HotspotConfirmed, [ValidatePattern('^[0-9]{10}$')][string]$BootSeconds)
$ErrorActionPreference='Stop'
if(!$HotspotConfirmed -or !$BootSeconds){throw 'Requires user-confirmed hotspot and current guest boot seconds'}
. "$PSScriptRoot\GuestIdentity.ps1"
function Confirm-PathTarget {
    $identity=Get-LabGuestIdentity
    $lab=$identity.Lab
    if(!($lab -contains 'running') -or !($lab -match '^0bda:8179 hostMatches=1 expectedPort=5 idMatch=True .*attached=True portMatch=True addressAssigned=True$') -or !($lab -contains 'virtio-net present: True')){throw 'Missing lab device'}
    $r=& "$PSScriptRoot\LabGuest.ps1" -Report airport
    foreach($line in 'airport.chain=0bda:8179/1:0>IOPCIEDeviceWrapper>AirportItlwm>en1','airport.hardware-port=en1','airport.CoreWLAN=en1','inet.default=en0','usb.0bda:8179=1'){
        if($r -cnotcontains $line){throw 'Missing native wireless evidence'}
    }
    if(!($r -match "^\{ sec = $BootSeconds, usec = ") -or !($r -match ' RTL8188EAirport=1$')){throw 'Unexpected boot or driver'}
    return $identity
}
$session=Confirm-PathTarget
$options=$session.Options
$program=[IO.File]::ReadAllText("$PSScriptRoot\..\guest\wifi_proof.py").Replace("`r",'')
$reply=@(($program+"`n# end") | ssh.exe @options "/usr/bin/python3 -I -B - $BootSeconds --confirmed-hotspot")
if($LASTEXITCODE -or $reply.Count -ne 1 -or $reply[0] -cnotmatch '^PASS en1 bound=1 source=matched scoped=en1 default=en0 https=200 rx_delta=\d+ tx_delta=\d+$'){throw 'Inconclusive wireless measurement'}
$after=Confirm-PathTarget
if($after.Lab[0] -cne $session.Lab[0]){throw 'Lab process changed'}
$reply[0]
