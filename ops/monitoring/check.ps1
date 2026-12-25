param([switch]$Watch,[ValidateRange(5,3600)][int]$IntervalSeconds=30)
$ErrorActionPreference='Stop'
Set-Location (Join-Path $PSScriptRoot '../..')
do{
  $state='unavailable';try{$r=Invoke-WebRequest -UseBasicParsing -Uri http://127.0.0.1:18435/actuator/health/readiness -TimeoutSec 5;$state=$r.StatusCode}catch{}
  $sql="select count(*) filter(where status='PENDING'),count(*) filter(where status='RETRY'),count(*) filter(where status='PROCESSING'),count(*) filter(where status='FAILED'),count(*) filter(where status='UNCERTAIN'),coalesce(extract(epoch from now()-min(next_attempt_at) filter(where status in('PENDING','RETRY') and next_attempt_at<=now()))::int,0),count(*) filter(where status='PROCESSING' and lease_until<now()) from notification_outbox"
  $row=docker compose exec -T db psql -U postgres -d estate -AtF '|' -c $sql
  $alarm=$true
  if(!$LASTEXITCODE -and $row){
    $v=$row.Trim().Split('|');$alarm=$state -ne 200 -or [int]$v[3] -gt 0 -or [int]$v[4] -gt 0 -or [int]$v[5] -gt 60 -or [int]$v[6] -gt 0
    [pscustomobject]@{Время=(Get-Date).ToString('s');Готовность=$state;Ожидают=$v[0];Повтор=$v[1];Отправка=$v[2];Отказы=$v[3];Неопределённые=$v[4];ВозрастГотовогоЗаданияСек=$v[5];ПросроченныеАренды=$v[6];ТребуетсяПроверка=$alarm}|Format-List
  }else{Write-Warning 'Локальная БД недоступна, состояние очереди неизвестно.'}
  if(!$Watch){if($alarm){exit 2};exit 0}
  Start-Sleep -Seconds $IntervalSeconds
}while($Watch)
