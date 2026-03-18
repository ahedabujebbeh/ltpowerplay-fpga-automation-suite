@echo off
REM Automated JTAG Clock Test with Error Handling
REM This script calls the Python automation which handles cable detection and errors

echo ============================================================
echo JTAG Clock Test Automation
echo ============================================================
echo.

REM Change to test directory
cd /d "C:\PCIE-KX50_Validation\CLK_TEST"

REM Run the Python automation script
python "c:\fpga_automation\jtag_clock_test.py"

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ============================================================
    echo SUCCESS: Test completed successfully
    echo ============================================================
) else (
    echo.
    echo ============================================================
    echo FAILURE: Test encountered errors
    echo ============================================================
    echo Check the output above for details
)

echo.
pause
