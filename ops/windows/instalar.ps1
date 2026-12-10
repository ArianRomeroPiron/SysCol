# Instala y enciende SysCol en la computadora del colmado (Windows 10/11 con Docker Desktop).
# Uso, desde la carpeta de SysCol en PowerShell:
#   powershell -ExecutionPolicy Bypass -File ops\windows\instalar.ps1
# Ejecútalo como administrador para que abra el puerto 8080 en el firewall de Windows.
# Se puede volver a ejecutar: no cambia un .env que ya exista ni borra datos.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\..")

function Write-Paso($texto) { Write-Host ""; Write-Host "== $texto" -ForegroundColor Cyan }
function New-Secreto($largo, $letras) {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] $largo
    $rng.GetBytes($bytes)
    -join ($bytes | ForEach-Object { $letras[$_ % $letras.Length] })
}

Write-Paso "Revisando Docker"
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "No encontré Docker. Instala Docker Desktop (https://www.docker.com/products/docker-desktop/) y vuelve a ejecutar este script." -ForegroundColor Red
    exit 1
}
docker info --format "{{.ServerVersion}}" *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker Desktop no está encendido. Ábrelo, espera a que diga 'Engine running' y vuelve a ejecutar este script." -ForegroundColor Red
    exit 1
}
Write-Host "Docker está listo."

Write-Paso "Configuración (.env)"
$claveNueva = $null
if (Test-Path .env) {
    Write-Host "Ya existe .env: no lo cambio."
    if (-not (Select-String -Path .env -Pattern '^BACKUP_PASSPHRASE=.{16,}' -Quiet)) {
        Write-Host "Falta BACKUP_PASSPHRASE (16 caracteres o más) en .env. Agrégala y vuelve a ejecutar." -ForegroundColor Red
        exit 1
    }
} else {
    $hex = "0123456789abcdef"
    # Sin letras que se confunden al escribirlas a mano (0/O, 1/l/I).
    $claveNueva = (New-Secreto 24 "abcdefghjkmnpqrstuvwxyz23456789") -replace '(.{6})(?!$)', '$1-'
    $valores = @{
        POSTGRES_PASSWORD = New-Secreto 64 $hex
        SECRET_KEY        = New-Secreto 64 $hex
        BACKUP_PASSPHRASE = $claveNueva
        BACKUP_HORA       = "13:00,18:00,23:00"
        BACKUP_CONSERVAR  = "30" # unos 10 días con 3 copias al día
    }
    $lineas = Get-Content .env.example -Encoding UTF8 | ForEach-Object {
        $clave = ($_ -split '=', 2)[0]
        if ($valores.ContainsKey($clave)) { "$clave=$($valores[$clave])" } else { $_ }
    }
    # UTF-8 sin BOM: Docker Compose no entiende el BOM al leer .env.
    [System.IO.File]::WriteAllText((Join-Path (Get-Location) ".env"), (($lineas -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding $false))
    Write-Host "Creé .env con claves nuevas y copias a las 13:00, 18:00 y 23:00 (se guardan las últimas 30)."
}

Write-Paso "Firewall de Windows (puerto 8080, solo redes privadas)"
$esAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (Get-NetFirewallRule -DisplayName "SysCol (red local)" -ErrorAction SilentlyContinue) {
    Write-Host "La regla ya existe."
} elseif ($esAdmin) {
    New-NetFirewallRule -DisplayName "SysCol (red local)" -Direction Inbound -Protocol TCP -LocalPort 8080 -Profile Private -Action Allow | Out-Null
    Write-Host "Abrí el puerto 8080 para redes privadas."
} else {
    Write-Host "No soy administrador: no pude abrir el puerto. Vuelve a ejecutar el script como administrador" -ForegroundColor Yellow
    Write-Host "(clic derecho en PowerShell > Ejecutar como administrador) o los teléfonos no podrán entrar." -ForegroundColor Yellow
}
foreach ($red in Get-NetConnectionProfile) {
    if ($red.NetworkCategory -eq "Public") {
        Write-Host "La red '$($red.Name)' está como Pública y el firewall bloquea a los teléfonos." -ForegroundColor Yellow
        Write-Host "Cámbiala a Privada: Configuración > Red e Internet > (tu WiFi) > Perfil de red: Privado." -ForegroundColor Yellow
    }
}

Write-Paso "Encendiendo SysCol (la primera vez tarda unos minutos)"
docker compose -f docker-compose.yml -f compose.local.yml -f compose.backup.yml up -d --build --wait
if ($LASTEXITCODE -ne 0) {
    Write-Host "SysCol no arrancó. Revisa: docker compose -f docker-compose.yml -f compose.local.yml -f compose.backup.yml logs" -ForegroundColor Red
    exit 1
}

Write-Paso "Listo"
Write-Host "En esta computadora: http://localhost:8080"
$ips = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq "Up" } | ForEach-Object { $_.IPv4Address.IPAddress }
foreach ($ip in $ips) { Write-Host "En los teléfonos (mismo WiFi): http://${ip}:8080" -ForegroundColor Green }
if (-not $ips) { Write-Host "No encontré la IP de la red local. Búscala con: ipconfig" -ForegroundColor Yellow }
Write-Host ""
Write-Host "Falta hacer a mano (ver docs/OPERACION.md, 'Instalar en la computadora del colmado'):"
Write-Host " - Docker Desktop > Settings > General > 'Start Docker Desktop when you sign in'."
Write-Host " - Reservar en el router la IP de esta computadora para que la dirección no cambie."
Write-Host " - Poner BACKUP_OFFSITE_DIR en .env (USB u OneDrive) y volver a ejecutar este script."
if ($claveNueva) {
    Write-Host ""
    Write-Host "ANOTA ESTA CLAVE DE LAS COPIAS EN PAPEL Y GUÁRDALA FUERA DE ESTA COMPUTADORA:" -ForegroundColor Yellow
    Write-Host "  $claveNueva" -ForegroundColor Yellow
    Write-Host "Sin ella no se pueden abrir las copias de seguridad. También está en .env." -ForegroundColor Yellow
}
