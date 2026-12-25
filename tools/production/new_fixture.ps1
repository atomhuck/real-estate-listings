param(
 [Parameter(Mandatory)][string]$Image,
 [int]$HttpPort=18570,
 [int]$HttpsPort=18571
)
# Explicit synthetic-only fixture; no real contact values, no host truststore changes.
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
if($Image -notmatch '^krasnodar-estate-app:production[-a-z0-9.]{3,48}$'){throw 'Production fixture image tag required'}
if($HttpPort -lt 18000 -or $HttpPort -gt 18999 -or $HttpsPort -lt 18000 -or $HttpsPort -gt 18999 -or $HttpPort -eq $HttpsPort){throw 'Use distinct dedicated local high ports'}
foreach($port in @($HttpPort,$HttpsPort)){
 $l=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,$port)
 try{$l.Start()}finally{$l.Stop()}
}
$stamp=(Get-Date -Format 'yyyyMMddHHmmssfff')+'-'+[Guid]::NewGuid().ToString('N').Substring(0,8)
$base=Join-Path $env:LOCALAPPDATA 'KrasnodarMigration/production-profile-fixtures'
$null=New-Item -ItemType Directory -Force $base
$d=Join-Path $base $stamp
if(Test-Path -LiteralPath $d){throw 'Fixture already exists'}
$null=New-Item -ItemType Directory $d
# Restrict only this new synthetic fixture directory, not global Windows settings.
$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User
$system=[Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$acl=[Security.AccessControl.DirectorySecurity]::new()
$acl.SetOwner($sid);$acl.SetAccessRuleProtection($true,$false)
$inherit=[Security.AccessControl.InheritanceFlags]'ContainerInherit,ObjectInherit'
foreach($who in @($sid,$system)){
 $rule=[Security.AccessControl.FileSystemAccessRule]::new($who,[Security.AccessControl.FileSystemRights]::FullControl,$inherit,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow)
 $acl.AddAccessRule($rule)
}
Set-Acl -LiteralPath $d -AclObject $acl
$sec=Join-Path $d 'secrets';$smtp=Join-Path $d 'smtp-test';$null=New-Item -ItemType Directory $sec,$smtp,(Join-Path $d 'smtp-test-stats')
$utf=[Text.UTF8Encoding]::new($false)
function WritePrivate($path,$value){[IO.File]::WriteAllText($path,$value,$utf)}
function RandomHex([int]$n){[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes($n)).ToLowerInvariant()}
foreach($n in 'root','migrator','app','smtp_password','edge_token'){WritePrivate (Join-Path $sec $n) (RandomHex 32)}
WritePrivate (Join-Path $sec 'smtp_username') ('fixture-'+(RandomHex 8))
WritePrivate (Join-Path $sec 'mail_from') 'demo-sender@example.invalid'
WritePrivate (Join-Path $sec 'mail_to') 'demo-recipient@example.invalid'
$hostName='estate-test.invalid'
$now=[DateTimeOffset]::UtcNow
$caRsa=[Security.Cryptography.RSA]::Create(2048)
$caReq=[Security.Cryptography.X509Certificates.CertificateRequest]::new('CN=Local synthetic estate fixture CA',$caRsa,[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.RSASignaturePadding]::Pkcs1)
$caReq.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509BasicConstraintsExtension]::new($true,$false,0,$true))
$usage=[Security.Cryptography.X509Certificates.X509KeyUsageFlags]::KeyCertSign -bor [Security.Cryptography.X509Certificates.X509KeyUsageFlags]::CrlSign
$caReq.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509KeyUsageExtension]::new($usage,$true))
$ca=$caReq.CreateSelfSigned($now.AddDays(-1),$now.AddDays(7))
try{
 WritePrivate (Join-Path $smtp 'ca.pem') $ca.ExportCertificatePem()
 function New-Leaf([string]$dns,[string]$certPath,[string]$keyPath){
  $rsa=[Security.Cryptography.RSA]::Create(2048)
  try{
   $req=[Security.Cryptography.X509Certificates.CertificateRequest]::new("CN=$dns",$rsa,[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.RSASignaturePadding]::Pkcs1)
   $req.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509BasicConstraintsExtension]::new($false,$false,0,$true))
   $san=[Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder]::new();$san.AddDnsName($dns);$req.CertificateExtensions.Add($san.Build())
   $eku=[Security.Cryptography.OidCollection]::new();$null=$eku.Add([Security.Cryptography.Oid]::new('1.3.6.1.5.5.7.3.1'))
   $req.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509EnhancedKeyUsageExtension]::new($eku,$false))
   $serial=[Security.Cryptography.RandomNumberGenerator]::GetBytes(16);$serial[0]=$serial[0] -band 127
   $leaf=$req.Create($ca,$now.AddHours(-1),$now.AddDays(3),$serial)
   try{WritePrivate $certPath $leaf.ExportCertificatePem();WritePrivate $keyPath $rsa.ExportPkcs8PrivateKeyPem()}finally{$leaf.Dispose()}
  }finally{$rsa.Dispose()}
 }
 New-Leaf $hostName (Join-Path $sec 'tls_cert') (Join-Path $sec 'tls_key')
 New-Leaf 'tlsmail' (Join-Path $smtp 'server.pem') (Join-Path $smtp 'server.key')
}finally{$ca.Dispose();$caRsa.Dispose()}
& keytool -importcert -noprompt -alias fixture-ca -file (Join-Path $smtp 'ca.pem') -keystore (Join-Path $smtp 'truststore.p12') -storetype PKCS12 -storepass changeit *> $null
if($LASTEXITCODE){throw 'Fixture truststore creation failed'}
$nets=@(python (Join-Path $PSScriptRoot 'fixture_networks.py') | ConvertFrom-Json)
if($LASTEXITCODE -or $nets.Count -ne 4){throw 'Fixture subnets unavailable'}
$origin='https://'+$hostName+':'+$HttpsPort
$config=[ordered]@{
 public_origin=$origin; bind_address='127.0.0.1'; http_port=$HttpPort; https_port=$HttpsPort
 project="krasnodar-production-test-$stamp"; web_image=$Image; smtp_host='tlsmail'; smtp_port=587
 smtp_tls_mode='starttls'; mail_mode='quarantine'; mail_delivery_approval=''
 data_subnet=$nets[0];frontend_subnet=$nets[1];ingress_subnet=$nets[2];smtp_egress_subnet=$nets[3]
}
WritePrivate (Join-Path $d 'production-config.json') ($config|ConvertTo-Json)
$brand=[ordered]@{canonical_origin=$origin;contact_label='Синтетический контакт';public_email='owner@example.invalid';map_mode='mock'}
WritePrivate (Join-Path $d 'owner-branding.json') ($brand|ConvertTo-Json)
python (Join-Path $root 'tools/branding/prepare_production.py') --deployment-dir $d --synthetic-test
if($LASTEXITCODE){throw 'Fixture branding failed'}
python (Join-Path $PSScriptRoot 'prepare_profile.py') --deployment-dir $d --synthetic-test
if($LASTEXITCODE){throw 'Fixture production preparation failed'}
# Only local directory path emitted; no credentials/config values.
Write-Output $d
