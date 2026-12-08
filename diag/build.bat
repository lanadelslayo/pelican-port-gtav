@echo off
rem Builds HaloPelicanDiag.asi with MSVC into build\ (ScriptHookV SDK in third_party\shv).
setlocal
set HERE=%~dp0
if not defined VCVARS for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VCVARS=%%i\VC\Auxiliary\Build\vcvars64.bat"
if not exist "%VCVARS%" (echo No Visual Studio C++ x64 tools found& exit /b 1)
call "%VCVARS%" >nul || exit /b 1
if not exist "%HERE%build" mkdir "%HERE%build"
cl /nologo /LD /O2 /EHsc /std:c++17 /MT /W3 /wd4244 /wd4996 /DWIN32_LEAN_AND_MEAN /DNOMINMAX ^
  /I "%HERE%third_party\shv" "%HERE%src\diag.cpp" ^
  /Fo"%HERE%build\\" /Fe"%HERE%build\HaloPelicanDiag.asi" ^
  /link "%HERE%third_party\shv\ScriptHookV.lib" user32.lib
