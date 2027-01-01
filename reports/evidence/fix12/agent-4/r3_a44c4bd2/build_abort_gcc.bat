@echo off
set SRC=C:\dgps4-a4\work\cand-a16
set BD=C:\dgps4-a4\work\build-a4-r3
set OUT=C:\dgps4-a4\work\verify-a4
set LIBS=
for %%f in ("%BD%\lib\libdg_*.a") do call set LIBS=%%LIBS%% "%%f"
C:\mingw64\bin\g++.exe -std=c++20 -O0 -I"%SRC%\src" "%OUT%\fix12_abort_probe.cpp" -o "%OUT%\fix12_abort_probe.exe" -Wl,--start-group %LIBS% -Wl,--end-group -lwinmm -luser32 -lgdi32 -lole32 -luuid -lws2_32
if errorlevel 1 exit /b 1
"%OUT%\fix12_abort_probe.exe" > "%OUT%\fix12_abort_probe.txt" 2>&1
echo probe_exit=%ERRORLEVEL%
