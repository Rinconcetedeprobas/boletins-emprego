# Crea unha tarefa de Windows que executa o programa de luns a sábado ás 09:30.
# Uso: abre PowerShell nesta carpeta e executa:  .\instalar_tarefa.ps1
param([string]$Hora = "09:30")

$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = (Get-Command python).Source
$accion = New-ScheduledTaskAction -Execute $python -Argument "`"$dir\main.py`"" -WorkingDirectory $dir
$disparador = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday,Saturday -At $Hora
$opcions = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "Boletins emprego publico" -Action $accion -Trigger $disparador -Settings $opcions -Force | Out-Null
Write-Host "Tarefa creada: executarase de luns a sabado as $Hora (ou ao acender o PC se estaba apagado)."
Write-Host "Para quitala: Unregister-ScheduledTask -TaskName 'Boletins emprego publico'"
