@echo off
rem  build.bat <commonlibf4 checkout> <spdlog checkout> <build folder> [diagnostics: ON or OFF] [target]
setlocal
set "VSW=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
for /f "usebackq delims=" %%i in (`"%VSW%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"
if not defined VS echo Install the x64 C++ build tools for Visual Studio. & exit /b 1
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul
set "PATH=%VS%\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;%VS%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;%PATH%"
set "DIAG=%~4"
if not defined DIAG set "DIAG=OFF"
set "TARGET=%~5"
if not defined TARGET set "TARGET=ScrapRollCollector"
cmake -S "%~dp0." -B "%~3" -G Ninja -DCMAKE_BUILD_TYPE=Release "-DCLF4=%~1" "-DSPDLOG=%~2" -DSRC_DIAGNOSTICS=%DIAG% && cmake --build "%~3" --target %TARGET%
