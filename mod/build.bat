@echo off
rem Builds HaloPelican.asi (companion script shipped with the add-on) with MSVC into build\.
rem Needs the ScriptHookV SDK headers + lib in ..\diag\third_party\shv (fetched from dev-c.com, not redistributed).
setlocal
set HERE=%~dp0
set SHV=%HERE%..\diag\third_party\shv
if not defined VCVARS for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VCVARS=%%i\VC\Auxiliary\Build\vcvars64.bat"
if not exist "%VCVARS%" (echo No Visual Studio C++ x64 tools found& exit /b 1)
call "%VCVARS%" >nul || exit /b 1
if not exist "%HERE%build" mkdir "%HERE%build"
cl /nologo /LD /O2 /EHsc /std:c++17 /MT /W3 /wd4244 /wd4996 /DWIN32_LEAN_AND_MEAN /DNOMINMAX ^
  /I "%SHV%" "%HERE%src\halopelican.cpp" "%HERE%src\audio.cpp" ^
  /Fo"%HERE%build\\" /Fe"%HERE%build\HaloPelican.asi" ^
  /link "%SHV%\ScriptHookV.lib" user32.lib xaudio2.lib ole32.lib
