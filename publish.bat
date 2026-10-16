@echo off
chcp 65001 >nul
echo ========================================================
echo   BAT DAU DONG GOI UNG DUNG (PUBLISH RELEASE WIN-X64)
echo ========================================================

if exist "publish_output" (
    echo Dang xoa thu muc publish_output cu...
    rmdir /s /q "publish_output"
)

echo \profiles\>exclude.txt
echo \__pycache__\>>exclude.txt
echo .gitignore>>exclude.txt

echo [1/4] Dang bien dich va publish .NET...
dotnet publish FPlusClone.csproj -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -o "publish_output"

if %ERRORLEVEL% NEQ 0 (
    echo [LOI] Publish that bai!
    if exist "exclude.txt" del /Q "exclude.txt" 2>nul
    pause
    exit /b %ERRORLEVEL%
)

echo [2/4] Dang sao chep thu muc Logic...
xcopy "Logic" "publish_output\Logic" /E /I /Y /EXCLUDE:exclude.txt

echo [3/4] Dang sao chep resources...
xcopy "resources\*.txt" "publish_output\resources\" /E /I /Y

echo [4/4] Don dep file debug pdb...
del /Q "publish_output\*.pdb" 2>nul
if exist "exclude.txt" del /Q "exclude.txt" 2>nul

echo ========================================================
echo   Done! Folder: publish_output
echo ========================================================
pause
