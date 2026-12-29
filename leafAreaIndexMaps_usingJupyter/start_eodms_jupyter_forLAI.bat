@echo off
REM Activate conda environment - if relevant to this project, and if there is any
REM We are only using a windows virtual env - so ignore the line below
REM call "%UserProfile%\AppData\Local\miniconda3\Scripts\activate.bat" py310_rcm_card

REM Change directory to your Jupyter working folder
REM cd "C:\Users\kgurusam\OneDrive - NRCan RNCan\Documents\Work\EODMS_CCRS\EODMS_Jupyter"
cd /d "C:\NRCanWorkData\EODMS_CCRS\EODMS_Sentinel_Notebooks\leafAreaIndexMaps_usingJupyter"

REM actuvate the virtual env
call leaf_py312\Scripts\activate.bat

REM Set PROJ_DATA path
REM set PROJ_DATA=
REM $env:PROJ_DATA= /d "C:\..."#works for powershell not in command prompt 
set "PROJ_DATA=C:\NRCanWorkData\EODMS_CCRS\EODMS_Sentinel_Notebooks\leafAreaIndexMaps_usingJupyter\leaf_py312\Lib\site-packages\rasterio\proj_data"

REM echo %VIRTUAL_ENV%

REM Launch Jupyter Lab
leaf_py312\Scripts\python.exe -m jupyter lab
pause