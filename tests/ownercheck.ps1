param([ValidateSet('krasnodar-spring-web:local','krasnodar-estate-admin-ui:local','krasnodar-estate-app:integrated-local','krasnodar-estate-app:final-local','krasnodar-estate-app:final-os-patch-candidate','krasnodar-estate-app:release-candidate-local','krasnodar-estate-app:fidelity-rc-local','krasnodar-estate-app:1.0.0-local','krasnodar-estate-app:release-20261225-local')][string]$Image='krasnodar-spring-web:local',[switch]$UseExplicitTestSubnets,[switch]$UsePatchedServices)
# Creates an isolated synthetic project. No source dumps or real credentials.
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$stamp=Get-Date -Format 'HHmmssfff';$project="krasnodar-admin-ownercheck-$stamp";$work=Join-Path $root ".ownercheck-labs\ownercheck-$stamp"
$null=New-Item (Join-Path $root 'reports') -ItemType Directory -Force
$null=New-Item $work -ItemType Directory -Force
Push-Location $work
try{
 Copy-Item (Join-Path $root 'compose.yaml') './compose.yaml'
 $s=[IO.File]::ReadAllText("$PWD\compose.yaml") -replace '(?:krasnodar-spring-web:local|krasnodar-estate-(?:admin-ui:local|app:1.0.0-local))', $Image; $s=$s -replace '127.0.0.1:\$\{APP_PORT:-[0-9]+\}:8080','127.0.0.1:18565:8080' -replace '127.0.0.1:\$\{MAILPIT_PORT:-[0-9]+\}:8025','127.0.0.1:18566:8025';[IO.File]::WriteAllText("$PWD\compose.yaml",$s)
 if($UseExplicitTestSubnets){
  $nets=@(python (Join-Path $PSScriptRoot 'ownercheck_networks.py') | ConvertFrom-Json)
  if($LASTEXITCODE -or $nets.Count -ne 2){throw 'No isolated test subnets available'}
  $cfg=[IO.File]::ReadAllText("$PWD\compose.yaml")
  $pattern='(?m)^networks:\r?\n  isolated: \{internal: true\}\r?\n  ingress: \{\}$'
  if(($cfg | Select-String -Pattern $pattern).Matches.Count -ne 1){throw 'Unexpected QA Compose network format'}
  $new=@"
networks:
  isolated:
    internal: true
    ipam:
      config:
        - subnet: $($nets[0])
  ingress:
    ipam:
      config:
        - subnet: $($nets[1])
"@
  $cfg=[regex]::Replace($cfg,$pattern,$new,1)
  [IO.File]::WriteAllText("$PWD\compose.yaml",$cfg)
 }
 if($UsePatchedServices){
  if($Image -cne 'krasnodar-estate-app:release-candidate-local'){throw 'Selected security candidate image required'}
  $selected=Get-Content -Raw -Encoding utf8 (Join-Path $root 'reports/images-security-selected.json') | ConvertFrom-Json
  foreach($svc in 'web','db','edge','mailpit'){ $i=$selected.$svc; if((docker image inspect $i.image --format '{{.Id}}').Trim() -cne $i.id){throw 'Selected immutable image mismatch'} }
  $cfg=[IO.File]::ReadAllText("$PWD\compose.yaml").Replace('postgres:17.11-bookworm','krasnodar-security-candidate:postgres-17.11-alpine324-20261225').Replace('nginxinc/nginx-unprivileged:1.28-alpine','krasnodar-security-candidate:edge-1.30.9-nginxvendor-20261225').Replace('axllent/mailpit:v1.27.8','krasnodar-security-candidate:mailpit-v1.27.8-alpine-v322-20261225')
  $cfg=$cfg.Replace('environment: {POSTGRES_DB: estate, POSTGRES_PASSWORD_FILE: /run/secrets/root}','environment: {POSTGRES_DB: estate, POSTGRES_PASSWORD_FILE: /run/secrets/root, POSTGRES_INITDB_ARGS: "--locale-provider=icu --icu-locale=en-US --locale=en_US.utf8"}')
  if($cfg -notmatch 'POSTGRES_INITDB_ARGS'){throw 'Expected synthetic DB config not found'}
  [IO.File]::WriteAllText("$PWD\compose.yaml",$cfg)
 }
 Copy-Item (Join-Path $root 'ops') './ops' -Recurse
 $null=New-Item .local-secrets -ItemType Directory
 foreach($n in 'root','app','migrator','bootstrap'){[IO.File]::WriteAllText("$PWD\.local-secrets\$n",[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(36)))}
 docker compose -p $project up -d --no-build --pull never --wait db migrate; if($LASTEXITCODE){throw 'Isolated schema did not start'}
 function Query([string]$sql){$v=(& docker compose -p $project exec -T db psql -v ON_ERROR_STOP=1 -d estate -U postgres -Atc $sql);if($LASTEXITCODE){throw 'Synthetic fixture query failed'};return ($v -join '').Trim()}
 $pass=[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(30));$pw=ConvertTo-SecureString $pass -AsPlainText -Force
 . (Join-Path $root 'tools\owner-provision-lib.ps1')
 function TryOwner($name,$expect){$done=$true;try{New-KrasnodarOwner -Project $project -Owner $name -SecretDirectory "$PWD\.local-secrets" -Password $pw -Image $Image -Confirmation "NEW-OWNER $project"}catch{$done=$false};if($done -ne $expect){throw "Unexpected result of owner operation: expected success = $expect"}}
 TryOwner 'synthetic-new-owner' $false
 Query "insert into staff(username,enabled,pass_hash) values('historical-synthetic',false,null); insert into import_batch(snapshot_id) values('SYNTHETIC-OPERATOR-TEST')" | Out-Null
 TryOwner 'historical-synthetic' $false
 TryOwner 'synthetic-new-owner' $true
 TryOwner 'another-new-owner' $false
 if((Query "select count(*) from staff where username='historical-synthetic' and not enabled and pass_hash is null") -ne '1'){throw 'History changed'}
 if((Query "select count(*) from audit where action='PROVISION_NEW_OWNER'") -ne '1'){throw 'Unexpected audit count'}
 if((Query "select count(*) from staff_role where role='OWNER'") -ne '1'){throw 'Unexpected owner count'}
 docker compose -p $project up -d --no-build --pull never --wait web edge; if($LASTEXITCODE){throw 'Verification app failed to start'}
 $env:OWNER_TEST_PASSWORD=$pass
 try{$env:PYTHONIOENCODING='utf8'; python (Join-Path $PSScriptRoot 'owner-login.py');if($LASTEXITCODE){throw 'New owner login failed'}}finally{Remove-Item Env:OWNER_TEST_PASSWORD -ErrorAction SilentlyContinue}
 if($UsePatchedServices){
  $ids=[ordered]@{}
  foreach($svc in 'web','db','edge','mailpit'){
   $cid=(docker compose -p $project ps -q $svc).Trim()
   if(!$cid){throw 'Selected service not running'}
   $actual=(docker inspect $cid --format '{{.Image}}').Trim()
   if($actual -cne $selected.$svc.id){throw 'Selected runtime digest differs'}
   $ids[$svc]=$actual
  }
  $locale=Query "select datlocprovider::text||':'||coalesce(datlocale,'') from pg_database where datname='estate'"
  if($locale -cne 'i:en-US'){throw 'Selected ICU locale differs'}
  $report=[ordered]@{candidate='64fed1bf2436';image_ids=$ids;synthetic_only=$true;icu_locale_verified=$true;browser_login_pass=$true;historical_account_unchanged=$true;nonimport_refused=$true;occupied_login_refused=$true;new_owner_created=$true;repeat_refused=$true;one_role_and_audit=$true}
  [IO.File]::WriteAllText((Join-Path $root 'reports/ownercheck-selected-result.json'),($report | ConvertTo-Json -Depth 4))
 }
 [IO.File]::WriteAllText((Join-Path $root 'reports\ownercheck-result.txt'),"PASS: non-import rejected, inactive existing name rejected, new owner created, repeated activation rejected, disabled historical row untouched, exactly one grant and audit event, browser login successful. Synthetic local only.")
 Write-Host 'PASS new owner, all refusal conditions, no activation of historical account.'
}finally{
 $pass=$null;if($pw){$pw.Dispose()}
 # Stop only the specific newly created synthetic containers. Do not remove any volume.
 docker compose -p $project stop *> $null
 Pop-Location
}
