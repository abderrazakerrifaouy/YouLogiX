# Lance pytest sur une base PostgreSQL jetable. Aucun volume du projet n'est monte.
[CmdletBinding(DefaultParameterSetName = 'Demo')]
param(
    [Parameter(ParameterSetName = 'Demo')][switch]$Demo,
    [Parameter(ParameterSetName = 'Swagger')][switch]$Swagger
)

$ErrorActionPreference = 'Stop'
$previousPassword = $env:POSTGRES_PASSWORD
$previousDatabase = $env:DATABASE_URL
$previousTestDatabase = $env:TEST_DATABASE_URL
$previousLLM = $env:LLM_BASE_URL
$instance = $null
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    $env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString('N')
    $database = 'youlogix_api_test'
    $container = docker run --rm --detach --tmpfs /var/lib/postgresql/data --publish 127.0.0.1::5432 --env "POSTGRES_DB=$database" --env POSTGRES_PASSWORD postgres:16-alpine
    if ($LASTEXITCODE -ne 0 -or $container -notmatch '^[a-f0-9]{64}$') {
        throw 'Creation de la base de test impossible.'
    }
    $instance = $container
    $binding = docker port $instance 5432/tcp
    if ($LASTEXITCODE -ne 0 -or $binding -notmatch '^127\.0\.0\.1:(\d+)$') {
        throw 'Port local de test indisponible.'
    }
    $env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:$($env:POSTGRES_PASSWORD)@127.0.0.1:$($Matches[1])/$database"
    $env:DATABASE_URL = $env:TEST_DATABASE_URL

    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        docker exec $instance pg_isready -q -h 127.0.0.1 -d $database -U postgres
        if ($LASTEXITCODE -eq 0) { break }
        Start-Sleep -Milliseconds 500
    }
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL de test indisponible.' }

    uv run python -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Migration de la base de test impossible.' }

    if ($Swagger) {
        $env:LLM_BASE_URL = 'http://127.0.0.1:8001'
        uv run python -m tests.swagger_demo
    } elseif ($Demo) {
        uv run python -m pytest -v -s tests/integration/api/test_delivery.py
    } else {
        uv run python -m pytest -q --tb=short -ra --cov --cov-config=.coveragerc --cov-report=term-missing --cov-report=html --cov-fail-under=80
    }
    if ($LASTEXITCODE -ne 0) { throw 'Echec de la session de test.' }
} finally {
    $env:POSTGRES_PASSWORD = $previousPassword
    $env:DATABASE_URL = $previousDatabase
    $env:TEST_DATABASE_URL = $previousTestDatabase
    $env:LLM_BASE_URL = $previousLLM
    Pop-Location
    if ($instance) {
        docker stop --time 3 $instance | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Warning "Verifier le conteneur de test $instance." }
    }
}
