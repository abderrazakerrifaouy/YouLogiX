# Verifie l'image et la pile sur un reseau prive, sans volume de developpement.
[CmdletBinding()]
param([switch]$WithLLM)

$ErrorActionPreference = 'Stop'
$project = 'ylxtest' + [guid]::NewGuid().ToString('N')
$compose = @('compose', '-p', $project, '--env-file', '.env.example', '-f', 'compose.yaml', '-f', 'compose.test.yaml')
$previous = @{}
$variables = @{
    APP_ENV = 'test'
    ALLOW_DEMO_SEED = 'true'
    LLM_BASE_URL = 'http://llm:8000'
    JWT_SECRET_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
}
foreach ($key in 'POSTGRES_PASSWORD', 'PGADMIN_DEFAULT_PASSWORD', 'SEED_MANAGER_PASSWORD', 'SEED_SENDER_PASSWORD', 'SEED_DRIVER_PASSWORD') {
    $variables[$key] = [guid]::NewGuid().ToString('N')
}
function Invoke-YoulogixCompose {
    docker @compose @args
    if ($LASTEXITCODE -ne 0) { throw "Echec de Compose ($($args[0]))." }
}
function Get-YoulogixTestApi {
    $binding = Invoke-YoulogixCompose port api 8000
    if ($binding -notmatch '^127\.0\.0\.1:\d+$') { throw 'Port de test invalide.' }
    return "http://$binding/api/v1"
}
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    foreach ($key in $variables.Keys) {
        $previous[$key] = [Environment]::GetEnvironmentVariable($key)
        [Environment]::SetEnvironmentVariable($key, $variables[$key])
    }
    Invoke-YoulogixCompose config --quiet
    Invoke-YoulogixCompose up --build --wait --wait-timeout 150 api db pgadmin
    Invoke-YoulogixCompose exec -T api alembic upgrade head
    Invoke-YoulogixCompose exec -T api alembic current
    Invoke-YoulogixCompose exec -T api alembic check
    $api = Get-YoulogixTestApi
    if ((Invoke-RestMethod "$api/health").status -ne 'ok') { throw 'API indisponible.' }
    Write-Output 'GET /api/v1/health OK'
    Invoke-YoulogixCompose exec -T api python -m app.seeds.seed
    $first = Invoke-RestMethod "$api/public/colis/1/statut"
    Invoke-YoulogixCompose up --wait --wait-timeout 90 --no-deps --force-recreate api
    $api = Get-YoulogixTestApi
    $saved = Invoke-RestMethod "$api/public/colis/1/statut"
    if (!$first.last_updated_at -or $saved.last_updated_at -ne $first.last_updated_at) {
        throw 'Evenement initial absent apres recreation de l API.'
    }
    Write-Output 'Suivi public conserve apres recreation de l API.'
    Invoke-YoulogixCompose exec -T api python -m app.seeds.seed
    Invoke-YoulogixCompose exec -T api python -c "import os; assert os.environ['LLM_BASE_URL']=='http://llm:8000'"
    if ($WithLLM) {
        Invoke-YoulogixCompose up --wait --wait-timeout 240 llm
        $response = Invoke-RestMethod "$api/chatbot" -Method Post -ContentType 'application/json' -Body '{"question":"Que signifie le statut en transit ?"}' -TimeoutSec 75
        if (!$response.answer) { throw 'Reponse du modele vide.' }
        Write-Output 'POST /api/v1/chatbot OK'
    }
    Invoke-YoulogixCompose ps
} finally {
    try {
        docker @compose down --timeout 5
        if ($LASTEXITCODE -ne 0) { Write-Warning "Verifier le projet $project." }
    } finally {
        foreach ($key in $previous.Keys) {
            [Environment]::SetEnvironmentVariable($key, $previous[$key])
        }
        Pop-Location
    }
}
