@echo off
setlocal EnableDelayedExpansion
title LTpowerPlay Automation - Full Auto Installer
color 0A

echo.
echo ======================================================================
echo   LTpowerPlay Automation Suite - Full Auto Installer
echo ======================================================================
echo   This script automatically installs EVERYTHING needed.
echo   No manual steps required.
echo ======================================================================
echo.

:: -----------------------------------------------------------------------
:: STEP 1: PYTHON - download + install if missing or broken
:: -----------------------------------------------------------------------
echo [1/6] Python...

set "PY_URL=https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
set "PY_INSTALLER=%TEMP%\python-3.12.8-amd64.exe"

:: Check if python exists and is at least 3.8
set "NEED_PYTHON=0"
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    set "NEED_PYTHON=1"
    echo   Python not found.
) else (
    python -c "import sys; exit(0 if sys.version_info >= (3, 8) else 1)" 2>nul
    if !ERRORLEVEL! neq 0 (
        set "NEED_PYTHON=1"
        echo   Python found but too old (need 3.8+^).
    )
)

if "!NEED_PYTHON!"=="1" (
    echo   Downloading Python 3.12.8...
    powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; try { Invoke-WebRequest -Uri '%PY_URL%' -OutFile '%PY_INSTALLER%' -UseBasicParsing; Write-Host '  Download complete.' } catch { Write-Host '  Download failed:' $_.Exception.Message }" 2>nul

    if exist "!PY_INSTALLER!" (
        echo   Installing Python 3.12.8 (silent, with PATH and tcl/tk^)...
        start /wait "" "!PY_INSTALLER!" /passive InstallAllUsers=0 PrependPath=1 Include_test=0 Include_tcltk=1 Include_pip=1
        echo   Python installed. Refreshing PATH...

        :: Refresh PATH from registry so we can use python immediately
        for /f "tokens=2*" %%A in ('reg query "HKCU\Environment" /v Path 2^>nul') do set "PATH=%%B;!PATH!"
        for /f "tokens=2*" %%A in ('reg query "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment" /v Path 2^>nul') do set "PATH=%%B;!PATH!"

        :: Also check common install locations
        if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
            set "PATH=%LOCALAPPDATA%\Programs\Python\Python312;%LOCALAPPDATA%\Programs\Python\Python312\Scripts;!PATH!"
        )
        if exist "C:\Python312\python.exe" (
            set "PATH=C:\Python312;C:\Python312\Scripts;!PATH!"
        )
    ) else (
        echo   Download failed. Opening browser as fallback...
        start "" "https://www.python.org/downloads/"
        echo   After installing Python, re-run this script.
        pause
        exit /b 1
    )
)

:: Final check
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo   FATAL: Python still not found. You may need to close this window
    echo   and re-open a new terminal so PATH changes take effect, then re-run.
    pause
    exit /b 1
)

for /f "tokens=*" %%i in ('python --version 2^>^&1') do set PY_VER=%%i
echo   OK: %PY_VER%

:: -----------------------------------------------------------------------
:: STEP 2: TKINTER - fix if missing by repairing Python install
:: -----------------------------------------------------------------------
echo.
echo [2/6] tkinter (GUI framework)...

python -c "import tkinter" 2>nul
if %ERRORLEVEL% neq 0 (
    echo   tkinter missing - repairing Python install to add tcl/tk...

    :: Download the installer if we don't have it already
    if not exist "!PY_INSTALLER!" (
        echo   Downloading Python installer for repair...
        powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; try { Invoke-WebRequest -Uri '%PY_URL%' -OutFile '%PY_INSTALLER%' -UseBasicParsing } catch {}" 2>nul
    )

    if exist "!PY_INSTALLER!" (
        echo   Running Python installer with tcl/tk repair...
        start /wait "" "!PY_INSTALLER!" /passive Include_tcltk=1 Include_pip=1 PrependPath=1 Repair=1
        echo   Repair complete.
    )

    :: Verify again
    python -c "import tkinter" 2>nul
    if !ERRORLEVEL! neq 0 (
        echo   Still missing. Trying full reinstall of Python with tcl/tk...
        if exist "!PY_INSTALLER!" (
            start /wait "" "!PY_INSTALLER!" /passive InstallAllUsers=0 PrependPath=1 Include_tcltk=1 Include_pip=1
        )
        python -c "import tkinter" 2>nul
        if !ERRORLEVEL! neq 0 (
            echo   WARNING: tkinter still not available. The GUI may not work.
            echo   Continuing with remaining installs...
        ) else (
            echo   OK: tkinter installed via reinstall.
        )
    ) else (
        echo   OK: tkinter fixed.
    )
) else (
    echo   OK: tkinter available.
)

:: -----------------------------------------------------------------------
:: STEP 3: PIP + PYTHON PACKAGES - install with fallbacks
:: -----------------------------------------------------------------------
echo.
echo [3/6] pip + Python packages...

:: Ensure pip is available
python -m pip --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo   pip not found - bootstrapping pip...
    python -m ensurepip --default-pip 2>nul
    if !ERRORLEVEL! neq 0 (
        echo   ensurepip failed - downloading get-pip.py...
        powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%TEMP%\get-pip.py' -UseBasicParsing" 2>nul
        if exist "%TEMP%\get-pip.py" (
            python "%TEMP%\get-pip.py" --quiet
        )
    )
)

:: Upgrade pip
python -m pip install --upgrade pip --quiet 2>nul
echo   pip ready.

:: Install required packages - try normal first, then --user fallback
echo   Installing ftd2xx + pyserial...
python -m pip install ftd2xx pyserial --quiet 2>nul
if %ERRORLEVEL% neq 0 (
    echo   Normal install failed - trying with --user flag...
    python -m pip install ftd2xx pyserial --user --quiet 2>nul
    if !ERRORLEVEL! neq 0 (
        echo   --user install failed - trying to elevate...
        powershell -Command "Start-Process python -ArgumentList '-m','pip','install','ftd2xx','pyserial' -Verb RunAs -Wait" 2>nul
    )
)

:: Verify each package individually and retry if needed
for %%P in (ftd2xx pyserial) do (
    set "MOD=%%P"
    if "%%P"=="pyserial" set "MOD=serial"
    python -c "import !MOD!" 2>nul
    if !ERRORLEVEL! neq 0 (
        echo   %%P still missing - retrying install...
        python -m pip install %%P --force-reinstall --quiet 2>nul
        if !ERRORLEVEL! neq 0 (
            python -m pip install %%P --user --force-reinstall --quiet 2>nul
        )
    )
)

:: Final verification
set "PKG_OK=1"
for %%P in (ftd2xx serial) do (
    python -c "import %%P" 2>nul
    if !ERRORLEVEL! equ 0 (
        echo   %%P - OK
    ) else (
        echo   %%P - FAILED
        set "PKG_OK=0"
    )
)
if "!PKG_OK!"=="0" (
    echo   WARNING: Some packages failed to install. The tool may not work fully.
) else (
    echo   All Python packages installed.
)

:: -----------------------------------------------------------------------
:: STEP 4: LTPOWERPLAY - download + install if missing
:: -----------------------------------------------------------------------
echo.
echo [4/6] LTpowerPlay (Analog Devices CLI tool)...

set "LTPP_FOUND=0"
set "LTPP_PATH1=C:\Program Files (x86)\Analog Devices\LTpowerPlay\LTpowerPlay.Shell.exe"
set "LTPP_PATH2=C:\Program Files (x86)\Linear Technology\LTpowerPlay\LTpowerPlay.Shell.exe"
set "LTPP_PATH3=C:\Program Files\Analog Devices\LTpowerPlay\LTpowerPlay.Shell.exe"
if exist "!LTPP_PATH1!" set "LTPP_FOUND=1"
if exist "!LTPP_PATH2!" set "LTPP_FOUND=1"
if exist "!LTPP_PATH3!" set "LTPP_FOUND=1"

if "!LTPP_FOUND!"=="1" (
    echo   OK: LTpowerPlay already installed.
) else (
    echo   NOT FOUND - downloading installer...
    set "LTPP_PAGE=https://www.analog.com/en/resources/evaluation-hardware-and-software/software/ltpowerplay.html"
    set "LTPP_INSTALLER=%TEMP%\LTpowerPlay_setup.exe"

    :: Try to find the download link from the Analog Devices page
    powershell -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; try { $page = Invoke-WebRequest -Uri '!LTPP_PAGE!' -UseBasicParsing -ErrorAction Stop; $links = $page.Links | Where-Object { $_.href -match '\.(exe|msi|zip)' }; $dl = ($links | Where-Object { $_.href -match '(?i)ltpowerplay|LTPowerPlay' } | Select-Object -First 1).href; if (-not $dl) { $dl = ($links | Where-Object { $_.href -match '(?i)setup|install' } | Select-Object -First 1).href }; if ($dl) { if ($dl -notmatch '^http') { $dl = 'https://www.analog.com' + $dl }; Write-Host '  Downloading from:' $dl; Invoke-WebRequest -Uri $dl -OutFile '!LTPP_INSTALLER!' -UseBasicParsing; Write-Host '  Download complete.' } else { Write-Host '  No direct link found on page.' } } catch { Write-Host '  Page fetch failed:' $_.Exception.Message }" 2>nul

    if exist "!LTPP_INSTALLER!" (
        echo   Running LTpowerPlay installer...
        start /wait "" "!LTPP_INSTALLER!"
        echo   Installer finished.
    ) else (
        echo   Auto-download could not find a direct link.
        echo   Opening the download page in your browser...
        start "" "!LTPP_PAGE!"
        echo.
        echo   >> After installing LTpowerPlay, press any key to continue...
        pause >nul
    )

    :: Re-check
    set "LTPP_FOUND=0"
    if exist "!LTPP_PATH1!" set "LTPP_FOUND=1"
    if exist "!LTPP_PATH2!" set "LTPP_FOUND=1"
    if exist "!LTPP_PATH3!" set "LTPP_FOUND=1"
    if "!LTPP_FOUND!"=="1" (
        echo   OK: LTpowerPlay now installed.
    ) else (
        echo   WARNING: LTpowerPlay still not detected. Install it before using this tool.
    )
)

:: -----------------------------------------------------------------------
:: STEP 5: FTDI D2XX DRIVER - download + install if missing
:: -----------------------------------------------------------------------
echo.
echo [5/6] FTDI D2XX Driver (USB driver for DC1613A)...

set "FTDI_OK=0"
python -c "import ftd2xx; ftd2xx.createDeviceInfoList()" 2>nul && set "FTDI_OK=1"

:: Also check if the DLL exists in system even if no device is plugged in
if "!FTDI_OK!"=="0" (
    if exist "%SystemRoot%\System32\ftd2xx.dll" set "FTDI_OK=1"
    if exist "%SystemRoot%\SysWOW64\ftd2xx.dll" set "FTDI_OK=1"
)

if "!FTDI_OK!"=="1" (
    echo   OK: D2XX driver installed.
) else (
    echo   NOT FOUND - downloading FTDI D2XX driver...
    set "FTDI_URL=https://ftdichip.com/wp-content/uploads/2023/09/CDM-v2.12.36.4-WHQL-Certified.zip"
    set "FTDI_ZIP=%TEMP%\ftdi_d2xx_driver.zip"
    set "FTDI_DIR=%TEMP%\ftdi_d2xx_driver"

    powershell -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; try { Invoke-WebRequest -Uri '!FTDI_URL!' -OutFile '!FTDI_ZIP!' -UseBasicParsing; Write-Host '  Downloaded.' } catch { Write-Host '  Download failed:' $_.Exception.Message }" 2>nul

    if exist "!FTDI_ZIP!" (
        echo   Extracting driver package...
        powershell -Command "if (Test-Path '!FTDI_DIR!') { Remove-Item '!FTDI_DIR!' -Recurse -Force }; Expand-Archive -Path '!FTDI_ZIP!' -DestinationPath '!FTDI_DIR!' -Force" 2>nul

        :: Look for an EXE installer first
        set "FTDI_SETUP="
        for /r "!FTDI_DIR!" %%F in (*.exe) do (
            if /i "%%~nxF" neq "thumbs.db" set "FTDI_SETUP=%%F"
        )

        if defined FTDI_SETUP (
            echo   Running FTDI driver installer: !FTDI_SETUP!
            start /wait "" "!FTDI_SETUP!"
            echo   FTDI installer finished.
        ) else (
            echo   No EXE installer found. Installing driver files directly...

            :: Install INF files using pnputil (modern Windows)
            for /r "!FTDI_DIR!" %%F in (*.inf) do (
                echo   Installing: %%~nxF
                pnputil /add-driver "%%F" /install 2>nul
            )

            :: Copy DLLs to make them available
            for /r "!FTDI_DIR!" %%F in (ftd2xx64.dll) do (
                echo   Copying ftd2xx64.dll to System32...
                copy /y "%%F" "%SystemRoot%\System32\ftd2xx.dll" >nul 2>&1
            )
            for /r "!FTDI_DIR!" %%F in (ftd2xx.dll) do (
                set "FNAME=%%~nxF"
                if /i "!FNAME!"=="ftd2xx.dll" (
                    echo   Copying ftd2xx.dll to SysWOW64...
                    copy /y "%%F" "%SystemRoot%\SysWOW64\ftd2xx.dll" >nul 2>&1
                )
            )
            echo   Driver files installed.
        )
    ) else (
        echo   Auto-download failed. Opening FTDI download page...
        start "" "https://ftdichip.com/drivers/d2xx-drivers/"
        echo.
        echo   >> After installing the driver, press any key to continue...
        pause >nul
    )

    :: Re-check
    set "FTDI_OK2=0"
    if exist "%SystemRoot%\System32\ftd2xx.dll" set "FTDI_OK2=1"
    if exist "%SystemRoot%\SysWOW64\ftd2xx.dll" set "FTDI_OK2=1"
    if "!FTDI_OK2!"=="1" (
        echo   OK: D2XX driver now installed.
    ) else (
        echo   WARNING: D2XX driver may still be missing. You might need to restart.
    )
)

:: -----------------------------------------------------------------------
:: STEP 6: DC1613A hardware check (informational only)
:: -----------------------------------------------------------------------
echo.
echo [6/6] DC1613A USB-SMBus Adapter (hardware check)...

python -c "import ftd2xx; devs=ftd2xx.listDevices(); assert devs; print('  OK:', len(devs), 'FTDI device(s) detected')" 2>nul
if %ERRORLEVEL% neq 0 (
    echo   No DC1613A detected on USB. Plug it in when ready.
    echo   (This is just an info check - everything else is installed.^)
)

:: -----------------------------------------------------------------------
:: FINAL SUMMARY
:: -----------------------------------------------------------------------
echo.
echo ======================================================================
echo   VERIFICATION SUMMARY
echo ======================================================================
echo.

set "ALL_GOOD=1"

:: Python
where python >nul 2>&1
if %ERRORLEVEL% equ 0 (
    for /f "tokens=*" %%i in ('python --version 2^>^&1') do echo   [OK] %%i
) else (
    echo   [!!] Python - NOT FOUND
    set "ALL_GOOD=0"
)

:: tkinter
python -c "import tkinter" 2>nul
if %ERRORLEVEL% equ 0 (
    echo   [OK] tkinter
) else (
    echo   [!!] tkinter - NOT AVAILABLE
    set "ALL_GOOD=0"
)

:: pip packages
python -c "import ftd2xx" 2>nul
if %ERRORLEVEL% equ 0 (echo   [OK] ftd2xx) else (echo   [!!] ftd2xx - MISSING & set "ALL_GOOD=0")

python -c "import serial" 2>nul
if %ERRORLEVEL% equ 0 (echo   [OK] pyserial) else (echo   [!!] pyserial - MISSING & set "ALL_GOOD=0")

:: LTpowerPlay
set "LTPP_FINAL=0"
if exist "!LTPP_PATH1!" set "LTPP_FINAL=1"
if exist "!LTPP_PATH2!" set "LTPP_FINAL=1"
if exist "!LTPP_PATH3!" set "LTPP_FINAL=1"
if "!LTPP_FINAL!"=="1" (echo   [OK] LTpowerPlay) else (echo   [!!] LTpowerPlay - NOT INSTALLED & set "ALL_GOOD=0")

:: FTDI
set "FTDI_FINAL=0"
if exist "%SystemRoot%\System32\ftd2xx.dll" set "FTDI_FINAL=1"
if exist "%SystemRoot%\SysWOW64\ftd2xx.dll" set "FTDI_FINAL=1"
python -c "import ftd2xx; ftd2xx.createDeviceInfoList()" 2>nul && set "FTDI_FINAL=1"
if "!FTDI_FINAL!"=="1" (echo   [OK] FTDI D2XX Driver) else (echo   [!!] FTDI D2XX Driver - NOT INSTALLED & set "ALL_GOOD=0")

echo.
if "!ALL_GOOD!"=="1" (
    echo   *** ALL DEPENDENCIES INSTALLED SUCCESSFULLY ***
) else (
    echo   *** SOME ITEMS STILL NEED ATTENTION (see [!!] above^) ***
)

echo.
echo ======================================================================
echo   USAGE
echo ======================================================================
echo.
echo   Launch GUI:        python main.py
echo   CLI programming:   python main.py --project "config.proj" --program --verify
echo   Check prereqs:     python main.py --check
echo.
echo ======================================================================

endlocal
pause
