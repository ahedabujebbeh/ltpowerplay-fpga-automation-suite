@echo off
REM Fixed JTAG Clock Test - bypasses jtagd server issues

echo ============================================================
echo JTAG Clock Test - Direct Cable Mode
echo ============================================================
echo.

cd /d "C:\PCIE-KX50_Validation\CLK_TEST"

REM Kill any hung processes
taskkill /F /IM jtagserver.exe 2>nul
taskkill /F /IM jtagd.exe 2>nul
timeout /t 2 /nobreak >nul

echo Attempting programming with USB-Blaster...
echo.

REM Try programming with explicit cable specification
REM Cable index starts at 1
FOR %%i IN (1 2 3 4) DO (
    echo Trying cable index %%i...
    quartus_pgm -c %%i -m JTAG -o "p;clktest.sof" 2>nul
    IF NOT ERRORLEVEL 1 (
        echo.
        echo ============================================================
        echo Programming successful with cable %%i
        echo ============================================================
        echo.
        echo Running clock test...
        system-console --script="clktest.tcl"
        GOTO :done
    )
)

echo.
echo ============================================================
echo ERROR: Could not program with any cable
echo ============================================================
echo.
echo Troubleshooting:
echo   1. Check USB cable connection
echo   2. Power cycle the board
echo   3. Try: python c:\fpga_automation\fix_jtag.py
echo   4. Check Device Manager for USB-Blaster errors
echo.

:done
pause
