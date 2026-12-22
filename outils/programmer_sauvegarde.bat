@echo off
rem A lancer UNE FOIS par double-clic : programme la sauvegarde quotidienne (12 h 30) et la teste.
rem - fonctionne aussi quand le portable est sur batterie ;
rem - si le PC est eteint a 12 h 30, la sauvegarde part des que possible apres le demarrage.
setlocal
set "LANCEUR=%~dp0lancer_sauvegarde.bat"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$a = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument ('/c \"\"' + $env:LANCEUR + '\"\"'); $t = New-ScheduledTaskTrigger -Daily -At 12:30; $s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries; Register-ScheduledTask -TaskName 'Sauvegarde labo' -Action $a -Trigger $t -Settings $s -Force -ErrorAction Stop | Out-Null; Start-ScheduledTask -TaskName 'Sauvegarde labo'"
if errorlevel 1 (
  echo.
  echo ECHEC : la tache n'a pas pu etre programmee. Copie le message ci-dessus.
  pause
  exit /b 1
)
echo Tache programmee. Premiere sauvegarde en cours, patiente 30 secondes...
timeout /t 30 /nobreak >nul
echo.
echo ----- Fin du journal -----
powershell -NoProfile -Command "Get-Content -Encoding UTF8 -Tail 18 (Join-Path $env:USERPROFILE 'sauvegardes-labo\journal.txt')"
echo.
echo La derniere ligne doit commencer par OK.
pause
