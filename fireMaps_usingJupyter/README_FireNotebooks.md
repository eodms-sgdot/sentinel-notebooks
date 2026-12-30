# FireMaps Using Jupyter - Notebook Documentation

This document describes the Jupyter notebooks currently available in `fireMaps_usingJupyter`. They demonstrate Sentinel-2 data discovery, download, and fire-analysis workflows using EODMS and an external STAC API.

---

## Overview of Notebooks

This directory contains **3 Jupyter notebooks** in two locations:

1. **Examples** (in `examples/`) - Two EODMS-based workflows
2. **External STAC API Example** (in `examples/external_stacAPI_example/`) - A workflow using an external STAC catalog

---

## Detailed Notebook Descriptions

### Examples Folder

#### **Sentinel2_Jun2025_FlinFlonDenareBeach_FireDemo.ipynb**

**Location:** `examples/`

**Purpose:** A step-by-step example of searching EODMS for Sentinel-2 data for an area of interest, downloading a product, and preparing and displaying an RGB image.

**Key Features:**
- Reads an AOI from a GeoJSON file and calculates its bounding box
- Searches the EODMS Sentinel-2 STAC collection for a selected date range
- Downloads and extracts a Sentinel-2 product
- Builds and displays an RGB composite

**Example AOI:** Flin Flon and Denare Beach, Manitoba (`FireNearFlinFlonMay302025.geojson`). The notebook also includes `nwt_example.geojson` as an alternate AOI.

**Use This Notebook If:**
- You are learning the basic EODMS search and product download workflow
- You want to adapt the example AOI and acquisition dates

---

#### **Sentinel2_diffNBR_ToCreateFireSpreadPolygon.ipynb**

**Location:** `examples/`

**Purpose:** An EODMS-based workflow that downloads Sentinel-2 scenes, creates masked NBR outputs, and converts NBR results to polygons.

**Key Features:**
- Uses `ForestFire_Opn_Tools.py` to search and process EODMS products
- Uses `createNBRFiles_AndMaskwithSCL_eodmsCOG.py` to create masked NBR outputs
- Uses `save_nbr_beyond_th_as_polygons.py` to create polygons from NBR outputs
- Includes a dNBR function and example paths, but the dNBR processing section is marked as still in development and is not run as a finished workflow

**Use This Notebook If:**
- You want to explore the current NBR and polygon-generation workflow
- You are prepared to update the example's project name, dates, and paths for your event

**Output:** NBR rasters and polygon outputs, written to the notebook's configured output directories.

---

### External STAC API Example Folder

#### **FireAlgorithmVerify_Download.ipynb**

**Location:** `examples/external_stacAPI_example/`

**Purpose:** Demonstrates searching Sentinel-2 data for NFDB fire polygons with the external Element 84 Earth Search STAC API. It also contains an EODMS search implementation, but that call is commented out in the current workflow. See [the example's README](examples/external_stacAPI_example/README_external_stac_api.md) for its short overview.

**Key Features:**
- References the NFDB fire polygons in `data/NFDB_poly_large_fires.gpkg`
- Uses Earth Search for Sentinel-2 imagery in the current workflow
- Includes an EODMS search function, but its call is commented out
- Uses PySTAC Client, StackSTAC, and Rasterio for catalog access and raster handling

**Use This Notebook If:**
- You want to experiment with Earth Search queries based on NFDB fire records
- You want to inspect or adapt the included EODMS search function

---

## Workflow Comparison

### Quick Selection Guide

| Use Case | Recommended Notebook | Reason |
|----------|----------------------|--------|
| Learning EODMS search and download basics | `Sentinel2_Jun2025_FlinFlonDenareBeach_FireDemo.ipynb` | Walks through an AOI search, product download, and RGB display |
| NBR processing and polygon output | `Sentinel2_diffNBR_ToCreateFireSpreadPolygon.ipynb` | Uses the provided NBR and polygon helper modules |
| External STAC searches for fire records | `FireAlgorithmVerify_Download.ipynb` | Uses Earth Search with NFDB records; an EODMS query is included but currently commented out |

### Feature Matrix

| Feature | FireDemo | NBR/Polygon | External STAC |
|---------|----------|-------------|---------------|
| EODMS search code | ✓ | ✓ | Included, not active |
| External STAC search | - | - | ✓ |
| RGB display | ✓ | ✓ | ✓ |
| NBR and polygon helpers | - | ✓ | - |
| NFDB fire records | - | - | ✓ |
| dNBR workflow | - | In development | - |

---

## Supporting Python Modules

The EODMS NBR/polygon notebook uses these Python scripts in `examples/`:

### **ForestFire_Opn_Tools.py**
EODMS product handling, band/COG processing, and related fire-workflow utilities.

### **createNBRFiles_AndMaskwithSCL_eodmsCOG.py**
Creates NBR outputs and applies masking based on Sentinel-2 scene classification.

### **save_nbr_beyond_th_as_polygons.py**
Converts NBR raster results to polygon outputs.

The external STAC notebook uses the packages listed in `requirements.txt`, including PySTAC Client, StackSTAC, and Rasterio.

---

## Input Data

### Reference Datasets

Located in the `data/` folder:

- **NFDB_poly_large_fires.gpkg** - National Fire Database large-fire polygons referenced by the external STAC example. Check the notebook's relative path against the Jupyter working directory before running it.

### Example AOI Files

Located in `examples/`:

- **FireNearFlinFlonMay302025.geojson** - Flin Flon area example
- **nwt_example.geojson** - Alternate example area

---

## Running the Notebooks

The setup references are [How_to_run_the_code_the_first_time.txt](How_to_run_the_code_the_first_time.txt) and [How_to_run_the_code_regularly.txt](How_to_run_the_code_regularly.txt). They describe a Windows PowerShell workflow. For a first-time setup, create and activate the environment, install the requirements, set `PROJ_DATA`, and start JupyterLab:

```powershell
cd <your folder>\EODMS_Sentinel_Notebooks\fireMaps_usingJupyter
py -3.12 -m venv fireOpn_env
.\fireOpn_env\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
$env:PROJ_DATA = (Resolve-Path .\fireOpn_env\Lib\site-packages\pyproj\proj_dir\share\proj).Path
jupyter lab
```

For later sessions, activate the existing environment, set `PROJ_DATA` to the same environment path, and start JupyterLab. The setup text files are reference notes; use the notebook filenames and locations in this README when choosing a workflow. In particular, `How_to_run_the_code_regularly.txt` refers to `Sentinel2_modularized_withNBR_ARComposite.ipynb`, which is not present in the current files.

---

## Getting Started

### For First-Time Users

1. Start with `examples/Sentinel2_Jun2025_FlinFlonDenareBeach_FireDemo.ipynb` to learn the EODMS search and download steps.
2. Try `examples/Sentinel2_diffNBR_ToCreateFireSpreadPolygon.ipynb` for NBR processing and polygon creation. Its dNBR section is still in development.

### For Operational Use

Adapt the EODMS NBR/polygon notebook for your AOI, dates, and output locations. Check paths in the notebook and helper modules before running; product downloads and processing can take time.

### For Algorithm Development

Use `examples/external_stacAPI_example/FireAlgorithmVerify_Download.ipynb` to experiment with Earth Search based on NFDB fire records. Its EODMS query function is available in the notebook but is not called in the current workflow.

---

## Key Concepts

### Normalized Burn Ratio (NBR)
- Spectral index combining SWIR and NIR bands
- Used to detect fire extent and severity
- Formula: (NIR - SWIR) / (NIR + SWIR)

### Differenced NBR (dNBR)
- Difference between pre-fire and post-fire NBR
- Quantifies fire severity
- Classification thresholds: Unburned < Low Severity < Moderate Severity < High Severity

### Scene Classification Layer (SCL)
- Sentinel-2 quality layer indicating:
  - Clouds and cloud shadows
  - Water bodies
  - Snow and ice
  - Vegetation and built-up areas
- Used for masking low-quality pixels

### Cloud Optimized GeoTIFF (COG)
- EODMS data format
- Enables efficient cloud-based access
- Supported by all notebooks

---

## Common Parameters to Adapt

When using these notebooks for your own analysis:

1. **Geographic Area** - Modify `lat`, `lon`, or bbox values
2. **Date Range** - Adjust `start_date` and `end_date` parameters
3. **Cloud Threshold** - Change cloud cover percentage limits
4. **Fire Severity Thresholds** - Modify dNBR classification cutoffs
5. **Output Directory** - Set paths to your storage location

---

## Troubleshooting

### No Data Found
- Check date range matches available Sentinel-2 coverage
- Verify bounding box coordinates are correct
- Ensure date format matches API requirements (ISO 8601)

### High Cloud Cover
- Expand date range to find clearer scenes
- Adjust cloud percentage threshold
- Consider different seasonal windows

### Module Import Errors
- Ensure Python scripts are in the same directory as notebook
- Check that all dependencies are installed (see requirements in parent README)
- Verify file paths in imports match your directory structure

---

## Next Steps

After exploring the notebooks, adapt the available example workflows and helper scripts to your AOI and processing needs. Review output paths and experimental code sections before using results operationally.

---

## Related Documentation

- Main repository README: `README.md` in the parent directory
- External STAC example notes: [README_external_stac_api.md](examples/external_stacAPI_example/README_external_stac_api.md)
- EODMS Portal: https://www.eodms-sgdot.nrcan-rncan.gc.ca/

---

## Version Information

- **Last Updated:** December 2026
- **Sentinel-2 Data:** Current and historical coverage
- **Python Version:** The setup notes use Python 3.12
- **Dependencies:** See `requirements.txt`

