@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONDONTWRITEBYTECODE=1

rem Sciezki zapamietane z poprzedniego uruchomienia (plik lokalny, nie trafia do repozytorium)
if exist sciezki.cmd call sciezki.cmd
if not "%~1"=="" set "PORT=%~1"
if not "%~2"=="" set "PC=%~2"
if not defined PORT set /p "PORT=Folder Rayman 3 HD Recompiled (ten z app i data): "
if not defined PC set /p "PC=Folder polskiej wersji Rayman 3 PC (ten z Gamedatabin): "
set "PORT=%PORT:"=%"
set "PC=%PC:"=%"
> sciezki.cmd echo set "PORT=%PORT%"
>> sciezki.cmd echo set "PC=%PC%"

set "PY=py -B"
where py >nul 2>nul || set "PY=python -B"

echo.
echo [1/3] Dopasowanie tekstow z polskiej wersji PC do Rayman 3 HD...
%PY% dopasuj_pl.py --pc "%PC%" --hd "%PORT%\data\content" --poprawki poprawki_dopasowania.txt --raport podglad_dopasowania.txt || goto blad
echo.
echo [2/3] Arkusze do tlumaczenia (do_przetlumaczenia.csv, tlumaczenia_z_PC.csv)...
%PY% przygotuj_do_tlumaczenia.py --port "%PORT%" || goto blad
echo.
echo [3/3] Budowanie moda...
%PY% zbuduj_mod_pl.py --port "%PORT%" || goto blad
echo.
echo Gotowe: rayman3-pl.zip  -  Rayman Settings ^> Mods ^> Install .zip, Game language = English
pause
exit /b 0

:blad
echo.
echo Cos poszlo nie tak - komunikat powyzej mowi, co poprawic.
echo Zle sciezki? Usun plik sciezki.cmd i uruchom ponownie.
pause
exit /b 1
