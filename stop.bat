@echo off
rem Arrete la demonstration. Les donnees sont conservees
rem (volumes pgdata et cvuploads). Pour tout effacer :
rem    docker compose down -v
title Entretien Garanti - arret
cd /d "%~dp0"

echo.
echo Arret de la pile...
docker compose down
echo.
echo Pile arretee. Les donnees sont conservees.
echo.
pause
