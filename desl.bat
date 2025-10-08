::[Bat To Exe Converter]
::
::fBE1pAF6MU+EWHreyHcjLQlHcAGOMGK1OpoS7czp5vyCnmkSV/cyfYHPyYi+Mu8Z70bwZqop02lW1dsVHQ8Vfx67Zg4Iu3tMom2IMomMqm8=
::fBE1pAF6MU+EWHreyHcjLQlHcAGOMGK1OpoS7czp5vyCnmkSV/cyfYHPyYi+Mu8Z70bwZqop02lW1dsVHQ8Vfx67Zg4IvnxDpnSAJYmMqm8=
::fBE1pAF6MU+EWHreyHcjLQlHcAGOMGK1OpoS7czp5vyCnmkSV/cyfYHPyYi+Mu8Z70bwZqop02lW1dsVHQ8Vfx67Zg4IpWdA1g==
::fBE1pAF6MU+EWHreyHcjLQlHcAGOMGK1OpoS7czp5vyCnmkSV/cyfYHPyYi+Mu8Z70bwZqop02lW1dsVHQ8Vfx67Zg4IvWtPpgQ=
::YAwzoRdxOk+EWAnk
::fBw5plQjdG8=
::YAwzuBVtJxjWCl3EqQJgSA==
::ZR4luwNxJguZRRnk
::Yhs/ulQjdF65
::cxAkpRVqdFKZSTk=
::cBs/ulQjdF65
::ZR41oxFsdFKZSTk=
::eBoioBt6dFKZSDk=
::cRo6pxp7LAbNWATEpSI=
::egkzugNsPRvcWATEpCI=
::dAsiuh18IRvcCxnZtBJQ
::cRYluBh/LU+EWAnk
::YxY4rhs+aU+JeA==
::cxY6rQJ7JhzQF1fEqQImeVUELA==
::ZQ05rAF9IBncCkqN+0xwdVtCHUrSXA==
::ZQ05rAF9IAHYFVzEqQIUDSh4DEymGEieJ/U5+/v+4f6Oo0FdZ+05bJjayLHODOEG5EbscIRktg==
::eg0/rx1wNQPfEVWB+kM9LVsJDACHL2f0BLQIiA==
::fBEirQZwNQPfEVWB+kM9LVsJDACHL2f3FqwN/KX64/qPoy0=
::cRolqwZ3JBvQF1fEqQJQ
::dhA7uBVwLU+EWH2g12YRaFNwQwWJGGSuJboRzOfvzv/Owg==
::YQ03rBFzNR3SWATElA==
::dhAmsQZ3MwfNWATE0GYTDDoUBCCNPWCeCaE/5+Xf4P6mtwRdBrJtLe8=
::ZQ0/vhVqMQ3MEVWAtB9wSA==
::Zg8zqx1/OA3MEVWAtB9wSA==
::dhA7pRFwIByZRRnk
::Zh4grVQjdCyDJGyX8VAjFB5YQA2NAE+1EbsQ5+n//NaDp14RGeMzaIfalLGWJYA=
::YB416Ek+ZG8=
::
::
::978f952a14a936cc963da21a135fa983
@echo off
cls
echo ==============================================
echo DDCDA Essential Software Launcher
echo ==============================================
echo.

:: --- Go to script directory ---
pushd "%~dp0"

:: --- Activate Python Portable Library ---
if not exist ".\lib\python-lib\Scripts\activate.bat" (
    echo [ERROR] Python environment not found at .\lib\python-lib\Scripts\activate.bat
    pause
    exit /b
)
echo Activating Python environment...
call ".\lib\python-lib\Scripts\activate.bat"

if not exist ".\lib\python-lib\Lib\site-packages\PyQt6" (
    echo Installing required Python packages...
    python -m pip install --upgrade pip
    python -m pip install PyQt6 PyQt6-WebEngine
)

:: --- Clean temp folder ---
if exist ".\temp" (
    :: Delete all files (including read-only)
    del /f /q ".\temp\*.*"

    :: Delete all subfolders and their contents
    for /d %%i in (".\temp\*") do rd /s /q "%%i"
)

:: --- Launch the app ---
echo Starting DDCDA Essential Software Launcher...
python "%~dp0wrapper.py" &
cls
exit 0
