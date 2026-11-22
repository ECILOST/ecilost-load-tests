param(
    [ValidateSet('capacidad', 'nominal')]
    [string]$Modo = 'capacidad',
    [string]$JMeter = 'jmeter',
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$data = Join-Path $repo '.data'
$levels = if ($Modo -eq 'capacidad') { @(24, 64, 80, 96, 128) } else { @(24) }
$duration = if ($Modo -eq 'capacidad') { 120 } else { 600 }
$rounds = if ($Modo -eq 'capacidad') { 3 } else { 6 }
$stamp = [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss')
$results = Join-Path $repo "results/jmeter-$Modo-$stamp"
$plan = Join-Path $PSScriptRoot 'pujas.jmx'
$sampler = Join-Path $PSScriptRoot 'puja.groovy'

Get-Command $JMeter, $Python -ErrorAction Stop | Out-Null
New-Item -ItemType Directory -Path $results | Out-Null
Push-Location $repo
try {
    docker compose run --rm --no-deps -T --entrypoint node runner scripts/tokens.mjs --students $levels[-1]
    if ($LASTEXITCODE) { throw 'No se generaron los tokens sintéticos.' }

    foreach ($level in $levels) {
        $folder = New-Item -ItemType Directory -Path (Join-Path $results "hilos-$level")
        docker compose run --rm --no-deps -T --entrypoint node runner scripts/setup.mjs --scenario jmeter --students $level --rooms 2 --rounds $rounds --recharge 10000000 --starts-in 20 --wait-active
        if ($LASTEXITCODE) { throw "Falló la preparación del nivel $level." }
        $runFile = Join-Path $data 'run.json'
        Copy-Item -LiteralPath $runFile -Destination $folder.FullName
        $jtl = Join-Path $folder.FullName 'muestras.jtl'
        $log = Join-Path $folder.FullName 'jmeter.log'
        & $JMeter -n -t $plan -l $jtl -j $log "-JdataDir=$data" "-Jscript=$sampler" "-Jthreads=$level" "-Jduration=$duration" '-Jsample_variables=bidReceipt,bidMs'
        if ($LASTEXITCODE) { throw "Falló JMeter en el nivel $level." }

        $run = Get-Content -LiteralPath $runFile -Raw | ConvertFrom-Json
        $roundIds = @($run.rooms | ForEach-Object { $_.rounds } | ForEach-Object {
            "'" + ([guid]$_.id).ToString() + "'"
        })
        if (!$roundIds.Count -or $run.scenario -ne 'jmeter') { throw 'La corrida no contiene las rondas esperadas.' }
        $sql = @"
SELECT id FROM auction.bids
WHERE status = 'ACCEPTED' AND "roundId" IN ($($roundIds -join ','))
ORDER BY id;
"@
        $receipts = $sql | docker compose exec -T postgres psql -XAt -v ON_ERROR_STOP=1 -U ecilost -d ecilost_auction_load
        if ($LASTEXITCODE) { throw "No se pudieron consultar los recibos del nivel $level." }
        [IO.File]::WriteAllLines((Join-Path $folder.FullName 'recibos-postgresql.txt'), [string[]]@($receipts | Where-Object { $_ }))
        $verification = docker compose run --rm --no-deps -T --entrypoint node runner scripts/verify.mjs
        $verificationStatus = $LASTEXITCODE
        $verification | Set-Content -LiteralPath (Join-Path $folder.FullName 'verify.txt') -Encoding UTF8
        $verification | Write-Output
        if ($verificationStatus) { throw "Falló la verificación del nivel $level." }
    }

    & $Python (Join-Path $PSScriptRoot 'resumir.py') $Modo $results
    if ($LASTEXITCODE) { throw 'No se pudo generar el resumen de JMeter.' }
} finally {
    Pop-Location
}
