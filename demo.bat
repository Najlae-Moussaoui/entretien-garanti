@echo off
rem ---------------------------------------------------------------
rem Entretien Garanti - demarrage de la demonstration.
rem Double-cliquer sur ce fichier : il demarre Docker, lance la pile
rem (base + API + frontend) et ouvre l'interface dans le navigateur.
rem ---------------------------------------------------------------
title Entretien Garanti - demonstration
cd /d "%~dp0"

echo.
echo === Entretien Garanti : demonstration ===
echo.

echo [1/3] Verification de Docker...
docker info >nul 2>&1
if not errorlevel 1 goto docker_pret

echo       Docker ne tourne pas, demarrage de Docker Desktop...
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
    start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
) else if exist "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe" (
    start "" "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
) else (
    echo       ERREUR : Docker Desktop est introuvable. Installez-le ou demarrez-le a la main.
    goto erreur
)

set COMPTEUR=0
:attente_docker
docker info >nul 2>&1
if not errorlevel 1 goto docker_pret
set /a COMPTEUR+=1
if %COMPTEUR% geq 60 (
    echo       ERREUR : Docker n'a pas demarre apres 5 minutes.
    goto erreur
)
timeout /t 5 /nobreak >nul
goto attente_docker

:docker_pret
echo       Docker est pret.
echo.

echo [2/3] Construction et demarrage de la pile ^(peut prendre quelques minutes la premiere fois^)...
docker compose up --build -d --wait
if errorlevel 1 (
    echo       ERREUR : le demarrage a echoue. Detail des journaux :
    docker compose logs --tail 30
    goto erreur
)
echo       Base, API et frontend sont demarres.
echo.

echo [3/3] Ouverture du navigateur...
start "" http://localhost:8501
echo.
echo === Pret ===
echo   Interface  : http://localhost:8501
echo   API Swagger: http://localhost:8000/docs
echo.
echo   Pour arreter      : stop.bat  ^(ou docker compose down^)
echo   Pour tout effacer : docker compose down -v
echo.
pause
exit /b 0

:erreur
echo.
pause
exit /b 1
