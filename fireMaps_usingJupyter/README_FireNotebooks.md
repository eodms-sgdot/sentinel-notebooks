# FireMaps Using Jupyter - Notebook Documentation

This document provides a detailed overview of all Jupyter notebooks available in the `fireMaps_usingJupyter` directory. These notebooks demonstrate Sentinel-2 based workflows for wildfire mapping, detection, and analysis using Canada's Sentinel Products.

---

## Overview of Notebooks

This directory contains **4 Jupyter notebooks** organized into two main categories:

1. **Standard Examples** (in `examples/`) - Main workflow notebooks with modularized approaches
2. **External STAC API Example** (in `external_stacAPI_example/`) - Alternative data access patterns

---

## Detailed Notebook Descriptions

### Examples Folder

#### 1. **Sentinel2_Jun2025_FlinFlonDenareBeach_FireDemo.ipynb**

**Location:** `examples/`

**Purpose:** A comprehensive demonstration notebook that provides a complete end-to-end workflow for fire detection and mapping using Sentinel-2 data.

**Key Features:**
- Uses utility functions to extract bounding boxes from vector data files (GeoJSON or Shapefile)
- Queries the EODMS OGC API for Sentinel-2 imagery within a specified geographic area and date range
- Implements cloud cover filtering and quality checks
- Demonstrates basic fire detection workflow setup
- Includes visualization of results

**Typical Workflow:**
1. Load area of interest (AOI) from GeoJSON or Shapefile
2. Define date range for imagery acquisition
3. Search EODMS OGC API for Sentinel-2 products
4. Filter results based on cloud cover and other criteria
5. Prepare data for fire detection analysis

**Example Case Study:** Flin Flon, Denare Beach area in Manitoba

**Use This Notebook If:**
- You're new to the fire detection workflow
- You need a step-by-step introduction to data discovery and retrieval
- You want to work with the EODMS OGC API directly
- You're analyzing fire events at the initial/exploratory stage

---

#### 2. **Sentinel2_diffNBR_Polygon_STACwithCloudProp.ipynb**

**Location:** `examples/`

**Purpose:** A modularized workflow that calculates differenced Normalized Burn Ratio (dNBR) for fire extent mapping and converts results to polygon format while accounting for cloud properties.

**Key Features:**
- Integrates custom fire analysis tools (`ForestFire_Opn_Tools`)
- Creates NBR (Normalized Burn Ratio) files from Sentinel-2 bands
- Applies cloud/shadow masking using the Scene Classification Layer (SCL)
- Calculates differenced NBR (dNBR) for fire severity assessment
- Converts raster outputs to vector polygons
- Includes cloud property analysis in results

**Technical Implementation:**
- Uses EODMS-specific COG (Cloud Optimized GeoTIFF) handling
- Applies raster masking and filtering
- Leverages modular Python scripts:
  - `createNBRFiles_AndMaskwithSCL_eodmsCOG.py` - NBR index generation and masking
  - `save_nbr_beyond_th_as_polygons.py` - Raster-to-vector conversion

**Use This Notebook If:**
- You need quantitative fire severity assessment (dNBR calculations)
- You want vector polygon outputs for GIS analysis
- You need to account for clouds and shadows in your analysis
- You're working with EODMS COG format data

**Output:** Polygon shapefiles with NBR values and cloud property metadata

---

#### 3. **Sentinel2_modularized_withNBR_ARComposite.ipynb**

**Location:** `examples/`

**Purpose:** An advanced, fully modularized workflow combining NBR calculations with Automatic Radiative (AR) composite generation for comprehensive fire analysis.

**Key Features:**
- Implements the same NBR calculation as notebook #2
- Adds Automatic Radiative (AR) composite band creation
- Modular design allows easy adaptation for different spectral indices
- Integrates multiple fire detection and analysis tools
- Supports batch processing patterns
- Cloud cover filtering and quality control

**Technical Implementation:**
- Modular Python utilities for:
  - NBR index calculation
  - Scene masking and cloud filtering
  - AR composite generation
  - Fire algorithm implementation
- Reuses tools from `ForestFire_Opn_Tools`

**Workflow Stages:**
1. Data discovery and retrieval
2. Cloud/shadow masking
3. Spectral index generation (NBR)
4. AR composite creation
5. Fire detection and mapping
6. Output generation (rasters and vectors)

**Use This Notebook If:**
- You need multiple spectral indices for comprehensive fire analysis
- You want a template for scaling to multiple events or AOIs
- You need AR composites for visualization or further analysis
- You're developing operational fire monitoring systems

**Comparison to Notebook #2:** Adds AR composite generation and additional analysis capabilities

---

### External STAC API Example Folder

#### 4. **FireAlgorithmVerify_Download.ipynb**

**Location:** `external_stacAPI_example/`

**Purpose:** Demonstrates fire detection algorithm verification and data downloading using external STAC (Spatiotemporal Asset Catalog) APIs for Sentinel-2 data before 2022.

**Key Features:**
- Uses PySTAC client for external STAC API access patterns
- Integrates with historical fire data (NFDB - National Fire Database)
- Demonstrates how to search for data across multiple fire events
- Shows download patterns for Sentinel-2 assets
- Implements fire composite creation (SWIR-NIR-Red composites)
- Includes rasterio operations for data manipulation

**Technical Implementation:**
- PySTAC-client for catalog search
- StackSTAC for data stacking
- Rasterio for GeoTIFF manipulation and VRT creation
- GDAL integration for composite creation

**Use Case:** Verification workflow for fire detection algorithms using reference fire data

**Input Data:**
- NFDB large fires shapefile (`../data/NFDB_poly_20210707_large_fires.shp`)
- Reference date-based searches

**Key Outputs:**
- Downloaded Sentinel-2 assets
- Fire composite VRTs (Virtual Raster files)
- Verification imagery for algorithm testing

**Use This Notebook If:**
- You need to work with data before Sentinel-2 COG conversion
- You want to understand external STAC API patterns
- You're verifying fire detection algorithms
- You need historical fire event datasets (NFDB integration)
- You're setting up data pipelines that may migrate to future STAC-based systems

**Note:** This notebook demonstrates patterns that can be reused once Sentinel data is fully converted to COG and STAC format at EODMS (similar to Sentinel-1).

---

## Workflow Comparison

### Quick Selection Guide

| Use Case | Recommended Notebook | Reason |
|----------|----------------------|--------|
| Learning the basics | #1: FireDemo | Simplest workflow, good introduction |
| Fire severity analysis | #2: diffNBR_Polygon | Quantitative metrics with vector output |
| Operational processing | #3: modularized_ARComposite | Reusable, scalable architecture |
| Algorithm verification | #4: FireAlgorithmVerify | Reference data integration, testing patterns |
| Legacy data (pre-2022) | #4: FireAlgorithmVerify | External STAC API patterns |

### Feature Matrix

| Feature | #1 | #2 | #3 | #4 |
|---------|----|----|----|----|
| Data discovery | ✓ | ✓ | ✓ | ✓ |
| Cloud masking | ✓ | ✓ | ✓ | ✓ |
| NBR calculation | - | ✓ | ✓ | - |
| dNBR (fire severity) | - | ✓ | ✓ | - |
| AR composite | - | - | ✓ | ✓ |
| Vector output | - | ✓ | ✓ | - |
| Modular design | - | Partial | ✓ | - |
| External STAC API | - | - | - | ✓ |
| Reference fire data | - | - | - | ✓ |

---

## Supporting Python Modules

Each notebook relies on custom Python scripts located in the `examples/` directory:

### **ForestFire_Opn_Tools.py**
Core fire analysis utilities including:
- Bounding box creation from point coordinates
- API query construction
- Scene filtering and validation

### **createNBRFiles_AndMaskwithSCL_eodmsCOG.py**
Specialized functions for:
- NBR index calculation from Sentinel-2 bands
- Cloud/shadow masking using Scene Classification Layer (SCL)
- Cloud cover percentage calculation
- Output to COG format

### **save_nbr_beyond_th_as_polygons.py**
Raster-to-vector conversion:
- Converts NBR rasters to polygon geometries
- Filters based on user-defined thresholds
- Preserves spectral index values in output

### **watch_for_ActiveFires_inS3.py** & **watch_for_Newfiles_inS3.py**
Automation and monitoring scripts:
- Monitor S3 for new fire detection data
- Event-driven processing patterns
- Useful for operational deployments

---

## Input Data

### Reference Datasets

Located in `data/` folder:

- **NFDB_poly_large_fires.gpkg** - National Fire Database (large fires polygon database)
- **NFDB_poly_20210707_large_fires.shp** - Alternative shapefile format of same data

### Example AOI Files

Located in `examples/` folder:

- **FireNearFlinFlonMay302025.geojson** - Flin Flon area fire polygon (GeoJSON format)
- **nwt_example.geojson** - Northwest Territories example area

---

## Getting Started

### For First-Time Users

1. **Start with Notebook #1** (`Sentinel2_Jun2025_FlinFlonDenareBeach_FireDemo.ipynb`)
   - Understand data discovery workflow
   - Learn how to query EODMS
   - Familiarize yourself with the structure

2. **Then try Notebook #2** (`Sentinel2_diffNBR_Polygon_STACwithCloudProp.ipynb`)
   - Implement spectral indices
   - Learn about fire severity assessment
   - Create vector outputs

### For Operational Use

1. Use Notebook #3 as a template
2. Adapt the modular structure for your AOI
3. Consider scaling patterns shown in the automation scripts

### For Algorithm Development

1. Use Notebook #4 for algorithm verification patterns
2. Reference the NFDB data for testing
3. Build verification workflows before deployment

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

After exploring these notebooks:

1. **For Production Workflows** → Review `fire_operationalization_py/` automation patterns
2. **For Custom Applications** → Adapt the modular scripts for different spectral indices or phenomena
3. **For Advanced Analysis** → Combine with external datasets (topography, land cover, climate data)
4. **For Operational Deployment** → Review monitoring and scheduling patterns in automation scripts

---

## Related Documentation

- Main repository README: See `README.md` in parent directory
- Fire operationalization details: See `fire_operationalization_py/README.md`
- STAC API documentation: External STAC API example folder README
- EODMS Portal: https://www.eodms-sgdot.nrcan-rncan.gc.ca/

---

## Version Information

- **Last Updated:** December 2026
- **Sentinel-2 Data:** Current and historical coverage
- **Python Version:** 3.8+
- **Key Dependencies:** geopandas, rasterio, matplotlib, numpy, requests, pystac-client

