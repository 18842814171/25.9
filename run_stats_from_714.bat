@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul

rem Local-drawing batch from 7.14 onward (5.29 geometry already finished per drawing).
rem Reuses full-drawing retrieval_rules; skips legend extract / rule calibration.
rem Prerequisite: run_full_drawing.bat or run_full_drawing_from_714.bat --src <full path>
rem   and per local drawing: {stem}_output\529-stage4\{stem}_structure_graph.pkl
rem
rem Usage:
rem   run_stats_from_714.bat --src 2026.1-1
rem   run_stats_from_714.bat --src 2026.1-2\2026.1-2
rem   run_stats_from_714.bat --src 2026.1-1 --output-root D:\out
rem
rem --src = full-drawing path (relative to code root); stem = basename.
rem Scans test_input\*.dxf, skips full DXF; Python gets --stem=<name>.

set "CODE_ROOT=%~dp0"
set "TEST_INPUT=%CODE_ROOT%test_input"
set "SRC="
set "OUTPUT_ROOT="

:parse_args
if "%~1"=="" goto args_done
if /I "%~1"=="--src" (
  if "%~2"=="" (
    echo Missing value for --src
    exit /b 1
  )
  set "SRC=%~2"
  shift
  shift
  goto parse_args
)
if /I "%~1"=="--output-root" (
  if "%~2"=="" (
    echo Missing value for --output-root
    exit /b 1
  )
  set "OUTPUT_ROOT=%~2"
  shift
  shift
  goto parse_args
)
echo Unknown argument: %~1
echo Usage: run_stats_from_714.bat --src ^<path^> [--output-root DIR]
echo Prerequisite: run_full_drawing.bat --src ^<path^> ^(or run_full_drawing_from_714.bat^)
echo Example: run_stats_from_714.bat --src 2026.1-1
echo Example: run_stats_from_714.bat --src 2026.1-2\2026.1-2
exit /b 1

:args_done
if not defined SRC (
  echo Usage: run_stats_from_714.bat --src ^<path^> [--output-root DIR]
  echo Prerequisite: run_full_drawing.bat --src ^<path^> ^(or run_full_drawing_from_714.bat^)
  echo Example: run_stats_from_714.bat --src 2026.1-1
  exit /b 1
)

if not exist "%TEST_INPUT%\" (
  echo Missing folder: %TEST_INPUT%
  exit /b 1
)

set "REL=%SRC%"
set "REL=%REL:/=\%"
if /I "%REL:~-4%"==".dxf" set "REL=%REL:~0,-4%"
for %%I in ("%REL%") do set "FULL_STEM=%%~nxI"

if "%OUTPUT_ROOT%"=="" (
  set "FULL_OUT=%CODE_ROOT%%FULL_STEM%_output"
) else (
  set "FULL_OUT=%OUTPUT_ROOT%\%FULL_STEM%_output"
)

set "RULES_JSON=%FULL_OUT%\714-stage1\%FULL_STEM%-retrieval_rules.json"
set "EXPORT_CFG=%CODE_ROOT%%FULL_STEM%\config.json"
if not exist "%EXPORT_CFG%" (
  for %%I in ("%REL%") do set "REL_CFG_DIR=%%~dpI"
  set "EXPORT_CFG=!REL_CFG_DIR!config.json"
  if /I not "!REL_CFG_DIR:~1,1!"==":" set "EXPORT_CFG=!CODE_ROOT!!REL_CFG_DIR!config.json"
)

if not exist "%RULES_JSON%" (
  echo Missing retrieval rules: %RULES_JSON%
  echo Run first: run_full_drawing.bat --src %SRC%
  echo Or: run_full_drawing_from_714.bat --src %SRC%
  exit /b 1
)
if not exist "%EXPORT_CFG%" (
  echo Missing export config: %EXPORT_CFG%
  exit /b 1
)

echo Using full-drawing rules:     %RULES_JSON%
echo Using export config:          %EXPORT_CFG%

set "COUNT=0"
for %%F in ("%TEST_INPUT%\*.dxf") do (
  if exist "%%~fF" (
    set "STEM=%%~nF"
    if /I "!STEM!"=="%FULL_STEM%" (
      echo Skip full drawing DXF: !STEM!
    ) else (
      set /a COUNT+=1
      if "!OUTPUT_ROOT!"=="" (
        set "OUT=%CODE_ROOT%!STEM!_output"
      ) else (
        set "OUT=!OUTPUT_ROOT!\!STEM!_output"
      )
      echo.
      echo ========== LOCAL pipeline !STEM! 7.14+ -^> !OUT! ==========
      call :run_one "!STEM!" "!OUT!"
      if errorlevel 1 (
        echo FAILED: !STEM!
        exit /b 1
      )
    )
  )
)

if %COUNT%==0 (
  echo No local DXF found under %TEST_INPUT% ^(excluding %FULL_STEM%^)
  exit /b 1
)

echo.
echo All local pipelines ^(7.14+^) finished. drawings=%COUNT% src=%FULL_STEM%
exit /b 0


:run_one
set "STEM=%~1"
set "OUT=%~2"

set "S529_4=%OUT%\529-stage4"
set "S714_1=%OUT%\714-stage1"
set "S714_2=%OUT%\714-stage2"

set "GEO_JSON=%TEST_INPUT%\%STEM%-巷道.json"
set "TEXT_JSON=%TEST_INPUT%\%STEM%-文字.json"
set "FACILITY_JSON=%TEST_INPUT%\%STEM%-设施.json"
set "STRUCTURE_PKL=%S529_4%\%STEM%_structure_graph.pkl"
set "TEXTS_PKL=%S714_1%\%STEM%-structure_graph_with_texts.pkl"

if not exist "%GEO_JSON%" (
  echo Missing %GEO_JSON% — run: python batch_export_test_input.py --cfg ^<export-config.json^>
  exit /b 1
)
if not exist "%STRUCTURE_PKL%" (
  echo Missing 5.29 structure graph: %STRUCTURE_PKL%
  echo Run first: run_stats.bat --src %SRC% ^(5.29 only for this drawing^)
  echo Or complete the 5.29 pipeline for %STEM%.
  exit /b 1
)

mkdir "%S714_1%" 2>nul
mkdir "%S714_2%" 2>nul

cd /d "%CODE_ROOT%7.14" || exit /b 1

rem 局部图：跳过 step1a 脚本1/2；识别规则取自整图
python step1a\0_retrieved_elements_graph.py --stem=%STEM% --text-json "%TEXT_JSON%" --corridor-json "%GEO_JSON%" --output-dir "%S714_1%"
if errorlevel 1 exit /b 1
python step1a\3_apply_retrieval_rules.py --stem=%STEM% --corridor-json "%GEO_JSON%" --output-dir "%S714_1%" --rules-json "%RULES_JSON%"
if errorlevel 1 exit /b 1
python step1a\4_final_clusters.py --stem=%STEM% --corridor-json "%GEO_JSON%" --output-dir "%S714_1%"
if errorlevel 1 exit /b 1

python step1b\0_structure_graph_with_texts.py --stem=%STEM% --structure-pkl "%STRUCTURE_PKL%" --step1a-output-dir "%S714_1%" --output-dir "%S714_1%"
if errorlevel 1 exit /b 1
python step1b\1_visualize.py --stem=%STEM% --output-dir "%S714_1%"
if errorlevel 1 exit /b 1

python stage2\0_facility_primitives_graph.py --stem=%STEM% --export-cfg "%EXPORT_CFG%" --facility-json "%FACILITY_JSON%" --output-dir "%S714_2%"
if errorlevel 1 exit /b 1
python stage2\2_build_facility_graph.py --stem=%STEM% --output-dir "%S714_2%"
if errorlevel 1 exit /b 1
python stage2\3_structure_graph_with_facilities.py --stem=%STEM% --structure-pkl "%TEXTS_PKL%" --output-dir "%S714_2%" --corridor-json "%GEO_JSON%"
if errorlevel 1 exit /b 1
python stage2\4_visualize.py --stem=%STEM% --output-dir "%S714_2%" --corridor-json "%GEO_JSON%"
if errorlevel 1 exit /b 1

cd /d "%CODE_ROOT%" || exit /b 1
python collect_pipeline_stats.py --stem=%STEM% --output-root "%OUT%"
if errorlevel 1 exit /b 1

exit /b 0
