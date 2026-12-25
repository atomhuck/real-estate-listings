function New-KrasnodarOwner {
 [CmdletBinding()]param([Parameter(Mandatory)][string]$Project,[Parameter(Mandatory)][string]$Owner,[Parameter(Mandatory)][string]$SecretDirectory,[Parameter(Mandatory)][Security.SecureString]$Password,[Parameter(Mandatory)][string]$Confirmation,[string]$Image='krasnodar-spring-web:local')
 $ErrorActionPreference='Stop'
 if($Project -notmatch '^krasnodar-[a-z0-9][a-z0-9-]{2,64}$' -or $Confirmation -cne "NEW-OWNER $Project"){throw 'Target and explicit operator confirmation required.'}
 if($Owner -notmatch '^[A-Za-z][A-Za-z0-9._-]{2,63}$'){throw 'Choose a new ASCII login (3–64 characters).'}
 if($Image -notin @('krasnodar-spring-web:local','krasnodar-estate-app:release-20261225-local','krasnodar-estate-app:integrated-local','krasnodar-estate-app:final-local','krasnodar-estate-app:final-os-patch-candidate','krasnodar-estate-app:release-candidate-local','krasnodar-estate-app:fidelity-rc-local','krasnodar-estate-app:1.0.0-local','krasnodar-estate-admin-ui:local')){throw 'Unrecognised local release image.'}
 if($env:DOCKER_HOST -and $env:DOCKER_HOST -notmatch '^(npipe|unix):'){throw 'Remote Docker is prohibited.'}
 $ctx=(docker context show).Trim();if($LASTEXITCODE){throw 'Docker context unavailable.'}
 $endpoint=(docker context inspect $ctx --format '{{.Endpoints.docker.Host}}').Trim();if($endpoint -notmatch '^(npipe|unix):'){throw 'Local Docker context required.'}
 $ids=@(docker ps -q --filter "label=com.docker.compose.project=$Project" --filter 'label=com.docker.compose.service=db');if($ids.Count -ne 1){throw 'Exactly one running local database is required.'}
 $obj=@(docker inspect $ids[0] | ConvertFrom-Json)[0];if($obj.Config.Labels.'com.docker.compose.project' -cne $Project -or $obj.Config.Labels.'com.docker.compose.service' -ne 'db'){throw 'Unexpected database target.'}
 $nets=@($obj.NetworkSettings.Networks.PSObject.Properties.Name);if($nets.Count -ne 1){throw 'Target must have exactly one isolated network.'}
 $net=$nets[0];$info=@(docker network inspect $net | ConvertFrom-Json)[0];if(!$info.Internal -or $info.Labels.'com.docker.compose.project' -cne $Project){throw 'Only isolated project networks are accepted.'}
 foreach($prop in $obj.NetworkSettings.Ports.PSObject.Properties){if($prop.Value){throw 'Published database port is forbidden.'}}
 $secret=Get-Item -LiteralPath (Join-Path $SecretDirectory 'app');if($secret.PSIsContainer -or ($secret.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $secret.FullName.Contains(',')){throw 'Invalid local secret file.'}
 docker image inspect $Image --format '{{.Id}}' | Out-Null;if($LASTEXITCODE){throw 'Build local image first.'}
 $ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($Password)
 try{$plain=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr);if($plain.Contains("`n") -or $plain.Contains("`r") -or $plain.Length -lt 24 -or [Text.Encoding]::UTF8.GetByteCount($plain) -gt 64){throw 'Use 24–64 UTF-8 bytes; no line breaks.'}
 $OutputEncoding=[Text.UTF8Encoding]::new($false)
 @('NEW-OWNER',$Owner,$plain) | docker run --pull never --rm -i --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp --network $net --mount "type=bind,src=$($secret.FullName),dst=/run/secrets/db_pass,readonly" --entrypoint java $Image '-Dloader.main=ru.realestate.ProvisionNewOwner' -cp /app/app.jar org.springframework.boot.loader.launch.PropertiesLauncher
 if($LASTEXITCODE){throw 'Owner was not provisioned. Address the reported refusal before retrying.'}
 }finally{$plain=$null;[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)}
}
