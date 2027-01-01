@echo off
set SRC=C:\dgps4-a4\work\cand-final-af2
set BD=C:\dgps4-a4\work\build-r4-final
set OUT=C:\dgps4-a4\work\r4-evidence\af2ddd78
set LIBS=
for %%f in ("%BD%\lib\libdg_*.a") do call set LIBS=%%LIBS%% "%%f"
C:\mingw64\bin\g++.exe -std=c++20 -O0 -I"%SRC%\src" "C:\dgps4-a4\work\r4-evidence\fix12_abort_probe_r4.cpp" -o "%OUT%\fix12_abort_probe_r4.exe" -Wl,--start-group %LIBS% -Wl,--end-group -lwinmm -luser32 -lgdi32 -lole32 -luuid -lws2_32
if errorlevel 1 exit /b 1
"%OUT%\fix12_abort_probe_r4.exe" > "%OUT%\fix12_abort_probe_r4.txt" 2>&1
echo probe_exit=%ERRORLEVEL%
