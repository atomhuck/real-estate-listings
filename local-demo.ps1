[CmdletBinding()] param([ValidateSet('start','stop','status','seed')][string]$Action='start')
$ErrorActionPreference='Stop';Set-Location $PSScriptRoot
$project='krasnodar-spring-demo'
if($env:DOCKER_HOST -and $env:DOCKER_HOST -notmatch '^(npipe|unix):'){throw 'Only local Docker may be used.'}
$ctx=(docker context show).Trim();if($LASTEXITCODE){throw 'Docker context unavailable'}
$endpoint=(docker context inspect $ctx --format '{{.Endpoints.docker.Host}}').Trim();if($endpoint -notmatch '^(npipe|unix):'){throw 'Local Docker context required'}
$ids=@(docker ps -a -q --filter "label=com.docker.compose.project=$project")
foreach($id in $ids){$where=(docker inspect $id --format '{{index .Config.Labels "com.docker.compose.project.working_dir"}}').Trim();if($where -and ([IO.Path]::GetFullPath($where) -ne [IO.Path]::GetFullPath($PSScriptRoot))){throw 'This project name belongs to another checkout; refusing to affect it.'}}
if($Action -eq 'status'){docker compose -p $project ps -a;exit $LASTEXITCODE}
if($Action -eq 'stop'){docker compose -p $project stop -t 25;exit $LASTEXITCODE}
if($Action -eq 'seed'){
 $n=(docker compose -p $project exec -T db psql -U postgres -d estate -Atc "select count(*) from import_batch").Trim();if($LASTEXITCODE -or $n -ne '0'){throw 'Not an empty synthetic lab.'}
 $n=(docker compose -p $project exec -T db psql -U postgres -d estate -Atc "select count(*) from building").Trim();if($LASTEXITCODE -or $n -ne '0'){throw 'Use an empty synthetic catalog. Nothing changed.'}
 $OutputEncoding=[Text.UTF8Encoding]::new($false);Get-Content -Raw -Encoding utf8 -LiteralPath tools/fixture.sql | docker compose -p $project exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d estate -q;if($LASTEXITCODE){throw 'Fixture failed'}
 docker compose -p $project cp tests/fixtures/fixture.png web:/media/images/fixture.png;exit $LASTEXITCODE
}
$null=New-Item -ItemType Directory -Force .local-secrets
foreach($n in 'root','app','migrator','bootstrap'){$p=Join-Path (Join-Path $PWD '.local-secrets') $n;if(!(Test-Path -LiteralPath $p)){[IO.File]::WriteAllText($p,[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(36)),[Text.UTF8Encoding]::new($false))}}
Push-Location backend
try{& .\mvnw.cmd --batch-mode --no-transfer-progress clean verify;if($LASTEXITCODE){throw 'Maven verification failed'}}finally{Pop-Location}
docker compose -p $project config --quiet;if($LASTEXITCODE){throw 'Compose configuration invalid'}
docker compose -p $project up -d --build --wait;if($LASTEXITCODE){throw 'Local start failed'}
Write-Host 'Local demo ready. Use docker compose -p krasnodar-spring-demo port edge 8080 for the web address.'
