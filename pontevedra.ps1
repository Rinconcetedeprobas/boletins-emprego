# Leva o BOP de Pontevedra desde este PC ata GitHub, porque a web da Deputacion non responde aos servidores de GitHub.
# Uso:              .\pontevedra.ps1
# Todos os dias:    .\pontevedra.ps1 -Instalar      (de luns a sabado as 10:00, ou ao acender o PC)
# Para quitalo:     Unregister-ScheduledTask -TaskName 'BOP Pontevedra a GitHub'
param([switch]$Instalar, [string]$Hora = "10:00")

$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
if ($Instalar) {
    $accion = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$dir\pontevedra.ps1`"" -WorkingDirectory $dir
    $cando = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday, Saturday -At $Hora
    $opcions = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries
    Register-ScheduledTask -TaskName "BOP Pontevedra a GitHub" -Action $accion -Trigger $cando -Settings $opcions -Force | Out-Null
    Write-Host "Tarefa creada: de luns a sabado as $Hora."
    return
}

# Traballa nunha copia propia do repositorio, para non tocar nada desta carpeta
$copia = Join-Path $dir ".pontevedra"
if (-not (Test-Path (Join-Path $copia ".git"))) {
    $orixe = git -C $dir remote get-url origin
    git clone --quiet $orixe $copia
    if ($LASTEXITCODE) { throw "Non se puido copiar o repositorio" }
}
git -C $copia fetch --quiet origin
if ($LASTEXITCODE) { throw "Sen conexion con GitHub" }
git -C $copia reset --quiet --hard origin/main

python (Join-Path $copia "pontevedra.py")
if ($LASTEXITCODE) { throw "Non se puido ler o BOP de Pontevedra" }

git -C $copia add pontevedra.json
git -C $copia diff --cached --quiet
if ($LASTEXITCODE) {
    git -C $copia commit --quiet -m "BOP de Pontevedra"
    git -C $copia push --quiet origin HEAD:main
    if ($LASTEXITCODE) { throw "Non se puido subir: volve intentalo nuns minutos" }
    Push-Location $copia
    gh workflow run diario.yml
    Pop-Location
    Write-Host "Subido. A paxina actualizase nuns minutos."
}
