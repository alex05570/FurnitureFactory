@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title FurnitureFactory - экспорт моделей Blender в GLB
rem  Экспорт 30 моделей коллекции (source_blend\*.blend) в models\<id>\model.glb.
rem  Исходные .blend не изменяются и не сохраняются.
rem  Запуск: двойной щелчок. Одна модель: export_all.bat Sofa_01
set "HERE=%~dp0"
for %%I in ("%HERE%..\..") do set "PROJ=%%~fI"
set "BL="
for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender*") do if exist "%%D\blender.exe" set "BL=%%D\blender.exe"
if exist "%HERE%blender_path.txt" set /p BL=<"%HERE%blender_path.txt"
if not defined BL (
  echo Blender не найден. Укажите путь к blender.exe в файле tools\blender_export\blender_path.txt
  pause
  exit /b 1
)
if not exist "%HERE%logs" mkdir "%HERE%logs"
if exist "%HERE%logs\export_done.txt" del "%HERE%logs\export_done.txt"
echo Blender: !BL!
echo Проект:  %PROJ%
echo START !date! !time! > "%HERE%logs\progress.txt"
for /f "usebackq eol=# tokens=1,2,3" %%A in ("%HERE%models.txt") do (
  set "RUN=1"
  if not "%~1"=="" if /i not "%~1"=="%%A" set "RUN="
  if defined RUN (
    echo [!time!] %%A -^> models\%%B
    echo %%A started !time!>> "%HERE%logs\progress.txt"
    "!BL!" -b --factory-startup "%PROJ%\source_blend\%%C\%%A.blend" -P "%HERE%export_glb.py" -- %%A %%B "%PROJ%\models\%%B" > "%HERE%logs\%%A.log" 2>&1
    echo %%A finished !errorlevel! !time!>> "%HERE%logs\progress.txt"
  )
)
echo DONE !date! !time! > "%HERE%logs\export_done.txt"
echo Готово. Отчёты: models\^<id^>\export_report.json, журналы: tools\blender_export\logs
