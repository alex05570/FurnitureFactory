@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title FurnitureFactory - Blender export watcher
rem  Ждёт файл queue.txt (строки: ALL или код модели, например Sofa_01) и запускает export_all.bat.
rem  Окно можно свернуть, но не закрывать, пока идёт экспорт. Остановить: файл stop.txt или закрыть окно.
set "HERE=%~dp0"
if not exist "%HERE%logs" mkdir "%HERE%logs"
echo WATCHER_ALIVE !date! !time! > "%HERE%logs\watcher_alive.txt"
echo Ожидаю задания в %HERE%queue.txt ...
:loop
if exist "%HERE%stop.txt" (
  del "%HERE%stop.txt"
  echo STOPPED > "%HERE%logs\watcher_alive.txt"
  exit /b 0
)
if exist "%HERE%queue.txt" (
  move /y "%HERE%queue.txt" "%HERE%queue_running.txt" >nul
  for /f "usebackq tokens=1" %%A in ("%HERE%queue_running.txt") do (
    echo [!time!] задание: %%A
    if /i "%%A"=="ALL" (call "%HERE%export_all.bat") else (call "%HERE%export_all.bat" %%A)
  )
  del "%HERE%queue_running.txt"
  echo IDLE !date! !time! > "%HERE%logs\watcher_alive.txt"
)
timeout /t 3 /nobreak >nul
goto loop
