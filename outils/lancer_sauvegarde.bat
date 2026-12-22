@echo off
rem Lance la sauvegarde de la base Supabase (utilisé par le Planificateur de tâches Windows).
rem Le journal est écrit dans %USERPROFILE%\sauvegardes-labo\journal.txt
if not exist "%USERPROFILE%\sauvegardes-labo" mkdir "%USERPROFILE%\sauvegardes-labo"
set PYTHONIOENCODING=utf-8
cd /d "%~dp0\.."
echo ===== %date% %time% ===== >> "%USERPROFILE%\sauvegardes-labo\journal.txt"
python outils\sauvegarde.py %* >> "%USERPROFILE%\sauvegardes-labo\journal.txt" 2>&1
