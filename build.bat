@echo off
echo ============================================
echo  电赛串口调试助手 - PyInstaller 打包脚本
echo ============================================

echo.
echo [1/3] Installing dependencies...
pip install -r requirements.txt

echo.
echo [2/3] Cleaning old builds...
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"

echo.
echo [3/3] Building executable...
pyinstaller --onefile --windowed ^
    --name "SerialAssistant" ^
    --icon "app/resources/icon.ico" ^
    --add-data "app/resources;app/resources" ^
    --hidden-import serial.tools.list_ports_windows ^
    --hidden-import pyqtgraph ^
    --hidden-import numpy ^
    --clean ^
    main.py

echo.
echo ============================================
echo  Build complete! Check dist\SerialAssistant.exe
echo ============================================
pause
