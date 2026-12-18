@echo on
REM Activate conda environment
call "C:\NRCanWorkData\EODMS_CCRS\EODMS_Sentinel_Notebooks\fireMaps_usingJupyter\fireOpn_env\Scripts\activate.bat"

REM Change directory to your Jupyter working folder
cd "C:\NRCanWorkData\EODMS_CCRS\EODMS_Sentinel_Notebooks\fireMaps_usingJupyter"

REM Set PROJ_DATA path
set PROJ_DATA=C:\NRCanWorkData\EODMS_CCRS\EODMS_Sentinel_Notebooks\fireMaps_usingJupyter\fireOpn_env\Lib\site-packages\pyproj\proj_dir\share\proj

REM Launch Jupyter Lab
jupyter lab