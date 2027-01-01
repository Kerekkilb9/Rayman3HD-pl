@echo off
rem Otwiera okno buildera tak samo jak Zbuduj-dubbing.exe. Na wypadek, gdyby system nie pozwolil uruchomic pliku .exe.
echo Otwieram okno...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1"
if errorlevel 1 pause
