[CmdletBinding()]param([Parameter(Mandatory)][string]$Project,[Parameter(Mandatory)][string]$Owner,[Parameter(Mandatory)][string]$SecretDirectory,[string]$Image='krasnodar-spring-web:local')
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'tools/owner-provision-lib.ps1')
Write-Host "Database: $Project / estate. A NEW owner will be created only if this local database was imported and has no active owner. Historical accounts stay disabled."
$answer=Read-Host "Type NEW-OWNER $Project to confirm"
if($answer -cne "NEW-OWNER $Project"){throw 'Cancelled.'}
$pw=Read-Host 'Set a NEW 24–64 byte password (hidden)' -AsSecureString
$again=Read-Host 'Repeat password (hidden)' -AsSecureString
$a=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($pw);$b=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($again)
try{if([Runtime.InteropServices.Marshal]::PtrToStringBSTR($a) -cne [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b)){throw 'Passwords differ.'}}
finally{[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($a);[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b);$again.Dispose()}
try{New-KrasnodarOwner -Project $Project -Owner $Owner -SecretDirectory $SecretDirectory -Password $pw -Confirmation $answer -Image $Image}finally{$pw.Dispose()}
