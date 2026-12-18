# Sentinel Notebooks - Jupyter Notebook Documentation

This document provides an overview and guide to all Jupyter notebooks available in the sentinel-notebooks repository. These notebooks demonstrate Sentinel-based workflows for geospatial analysis using Canada's Sentinel Products.

---

## Repository Overview

This repository provides **reusable Sentinel workflows for notebook-based geospatial analysis**, including reference notebooks and Python scripts for common Earth observation tasks:

- **Data discovery** - Query and filter satellite imagery
- **Download and preprocessing** - Retrieve and prepare data
- **Spectral index generation** - Calculate indices for various phenomena
- **Quick-look visualization** - Create visual outputs for quality control

The repository supports multiple application domains including:
- **Wildfire mapping** (fire detection and severity assessment)
- **Vegetation analysis** (Leaf Area Index, LEAF toolbox workflows)
- **Disturbance monitoring**
- **Environmental change assessment** across Sentinel missions

### Key Features

1. **Reproducible analysis** - End-to-end processing documented in notebooks and scripts
2. **Flexible spectral workflows** - Code structured for adaptation to different phenomena
3. **Quality control visibility** - Inspect intermediate outputs to catch issues early
4. **Path to operationalization** - Notebook logic paired with script-based automation patterns

---

## Data Source Alignment

These notebooks are designed to work with:
- **Sentinel Products Canada Mirror**: https://registry.opendata.aws/sentinel-products-ca-mirror/
- **EODMS Portal**: https://www.eodms-sgdot.nrcan-rncan.gc.ca/

The Sentinel Products Canada Mirror is Canada's value-add contribution to the Sentinel community, curated for Canadian applications and complementing the radarsat-notebooks repository for multi-mission workflows.

---

## Application-Specific Notebooks

This repository provides specialized notebook collections for different Earth observation applications. Select the section that matches your use case:

### 🔥 **Fire Mapping & Analysis**

For wildfire detection, extent mapping, and severity assessment using Sentinel-2 data.

**Documentation:** See [`fireMaps_usingJupyter/README_FireNotebooks.md`](./fireMaps_usingJupyter/README_FireNotebooks.md)

**Location:** `fireMaps_usingJupyter/`

**Key Notebooks:**
- `examples/Sentinel2_Jun2025_FlinFlonDenareBeach_FireDemo.ipynb` - Introduction to fire detection workflow
- `examples/Sentinel2_diffNBR_Polygon_STACwithCloudProp.ipynb` - Fire severity assessment with dNBR
- `examples/Sentinel2_modularized_withNBR_ARComposite.ipynb` - Advanced modularized fire analysis
- `external_stacAPI_example/FireAlgorithmVerify_Download.ipynb` - Algorithm verification using STAC APIs

**Common Use Cases:**
- Detecting active fire perimeters
- Calculating fire severity indices (NBR, dNBR)
- Generating burn extent maps
- Verifying fire detection algorithms

**📖 For detailed fire notebook information, see: [`fireMaps_usingJupyter/README_FireNotebooks.md`](./fireMaps_usingJupyter/README_FireNotebooks.md)**

---

### 🌿 **Leaf Area Index & Vegetation Monitoring**

For vegetation analysis and LAI (Leaf Area Index) mapping using Sentinel-2 data.

**Documentation:** See [`leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md`](./leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md)

**Location:** `leafAreaIndexMaps_usingJupyter/`

**Key Application Areas:**
- Forest health monitoring
- Vegetation change detection
- LEAF toolbox workflows
- Crop assessment and monitoring

**📖 For detailed LAI notebook information, see: [`leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md`](./leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md)**

---

## Repository Structure

```
sentinel-notebooks/
├── README.md                           # Main repository README
├── NOTEBOOKS.md                        # This file - notebook index and overview
│
├── fireMaps_usingJupyter/             # Fire mapping notebooks and utilities
│   ├── README_FireNotebooks.md        # Detailed fire notebook documentation ⭐
│   ├── README.md                      # Fire folder README
│   ├── examples/                       # Fire analysis example notebooks
│   ├── external_stacAPI_example/      # External STAC API example
│   └── data/                          # Reference fire datasets
│
├── leafAreaIndexMaps_usingJupyter/    # Vegetation/LAI notebooks and utilities
│   ├── README_LeafAreaIndex_Notebooks.md  # Detailed LAI notebook documentation ⭐
│   ├── examples/                       # LAI analysis example notebooks
│   └── data/                          # Reference vegetation datasets
│
└── landUseChange_usingJupyter/        # Additional analysis workflows
```

---

## Getting Started

### Quick Start

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd sentinel-notebooks
   ```

2. **Choose your application**
   - For **fire analysis** → Open and read [`fireMaps_usingJupyter/README_FireNotebooks.md`](./fireMaps_usingJupyter/README_FireNotebooks.md)
   - For **vegetation analysis** → Open and read [`leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md`](./leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md)

3. **Follow application-specific documentation**
   - Each application folder includes detailed README with notebook descriptions, workflows, and use cases
   - Start with entry-level notebooks for learning
   - Progress to advanced notebooks for operational workflows

4. **Set up Python environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt  # Path varies by application
   ```

5. **Run notebooks step by step**
   - Open notebook in Jupyter Lab or VS Code
   - Adapt parameters for your area of interest (AOI)
   - Inspect intermediate outputs for quality control

---

## Workflow Patterns

### Common Sentinel Processing Pipeline

All application-specific notebooks follow a similar core pattern:

1. **Data Discovery** - Query EODMS or external STAC APIs for imagery
2. **Cloud & Quality Filtering** - Apply Scene Classification Layer masks
3. **Spectral Index Generation** - Calculate domain-specific indices:
   - Fire: NBR (Normalized Burn Ratio), dNBR (differenced NBR)
   - Vegetation: LAI (Leaf Area Index), NDVI (Normalized Difference Vegetation Index), and related metrics
4. **Analysis & Classification** - Apply thresholds or ML models
5. **Output Generation** - Create rasters and/or vectors
6. **Visualization** - Quick-look images and maps

### Scaling from Notebook to Operations

Each application includes patterns for moving from interactive notebook development to automated processing:

- **Modular script design** - Core logic extracted to Python modules
- **Parameterization** - Configuration files for different AOIs/dates
- **Batch processing** - Process multiple events programmatically
- **Monitoring patterns** - Watch for new data and trigger analysis
- **Quality assurance** - Automated checks and reporting

---

## Key Concepts & Terminology

### Sentinel-2 Bands Used Across Applications

| Band | Wavelength | Common Use |
|------|-----------|-----------|
| B4 (Red) | 665 nm | NDVI, fire composites |
| B8 (NIR) | 842 nm | NBR, LAI calculations |
| B11 (SWIR) | 1610 nm | NBR, fire detection |
| B12 (SWIR-2) | 2190 nm | Fire composites |

### Scene Classification Layer (SCL)

Sentinel-2 quality layer indicating:
- Clouds and cloud shadows
- Water bodies
- Snow and ice
- Vegetation and built-up areas
- Used for masking low-quality pixels across all workflows

### Cloud Optimized GeoTIFF (COG)

- EODMS data format
- Enables efficient cloud-based access
- Supported by all notebooks in this repository

### Application-Specific Indices

**Fire Analysis:**
- **NBR** (Normalized Burn Ratio) - Combines NIR and SWIR bands to highlight burned areas
- **dNBR** (Differenced NBR) - Pre-fire minus post-fire NBR to quantify burn severity

**Vegetation Analysis:**
- **LAI** (Leaf Area Index) - Measure of vegetation density and coverage
- **NDVI** (Normalized Difference Vegetation Index) - Overall vegetation greenness

---

## Common Parameters to Adapt

When using these notebooks for your own analysis:

1. **Geographic Area** - Modify coordinates or bounding boxes to your area of interest
2. **Date Range** - Adjust temporal window for data search
3. **Cloud Threshold** - Set acceptable cloud cover percentage
4. **Index Thresholds** - Configure classification cutoffs (varies by application - see specific README)
5. **Output Directory** - Specify where results should be saved

---

## Troubleshooting & FAQ

### No Data Found
- **Solution:** Verify date range matches Sentinel-2 acquisition schedule in your region
- **Solution:** Check bounding box coordinates are in EPSG:4326 (WGS84 geographic coordinates)
- **Solution:** Ensure date format matches API requirements (ISO 8601: YYYY-MM-DDTHH:MM:SSZ)

### High Cloud Cover
- **Solution:** Expand temporal search window to find clearer scenes
- **Solution:** Adjust cloud percentage threshold based on application tolerance
- **Solution:** Consider seasonal windows with better weather conditions for your region

### Module Import Errors
- **Solution:** Verify Python scripts are in same directory as notebook
- **Solution:** Check all dependencies installed (see application-specific requirements.txt)
- **Solution:** Confirm file paths in imports match your directory structure

### Performance Issues
- **Solution:** COGs enable efficient cloud access; use them when available
- **Solution:** Consider sub-setting to smaller AOIs for initial testing
- **Solution:** Use data download patterns shown in notebooks for local processing

---

## Next Steps by Use Case

### For Fire Analysis
📖 **Open:** [`fireMaps_usingJupyter/README_FireNotebooks.md`](./fireMaps_usingJupyter/README_FireNotebooks.md)

This comprehensive guide includes:
- Detailed fire notebook descriptions and workflows
- Quick selection guide to choose the right notebook
- Feature comparison matrix
- Getting started guides for different user types
- Key fire detection concepts (NBR, dNBR, SCL)

### For Vegetation/LAI Analysis
📖 **Open:** [`leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md`](./leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md)

This comprehensive guide includes:
- Detailed LAI notebook descriptions and workflows
- Vegetation monitoring use cases
- Quick selection guide for different analysis types
- Getting started guides for different user types
- Key vegetation indices and concepts

### For Operational Deployment
- Review automation scripts and patterns in application folders
- Examine batch processing examples
- Implement monitoring and scheduling for your infrastructure
- Refer to operationalization patterns shown in advanced notebooks

### For Custom Applications
- Adapt spectral index logic for different phenomena
- Reuse data discovery and masking patterns shown in notebooks
- Build verification workflows with reference datasets
- Extend the modular Python scripts for your use case

---

## Related Documentation

- **Main Repository README:** [`README.md`](./README.md)
- **Fire Notebooks Guide:** [`fireMaps_usingJupyter/README_FireNotebooks.md`](./fireMaps_usingJupyter/README_FireNotebooks.md) ⭐
- **Leaf Area Index Guide:** [`leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md`](./leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md) ⭐
- **External STAC Example:** [`fireMaps_usingJupyter/external_stacAPI_example/README.md`](./fireMaps_usingJupyter/external_stacAPI_example/README.md)
- **EODMS Portal:** https://www.eodms-sgdot.nrcan-rncan.gc.ca/
- **Sentinel Products Canada Mirror:** https://registry.opendata.aws/sentinel-products-ca-mirror/

---

## Version Information

- **Last Updated:** December 2026
- **Supported Data:** Sentinel-1, Sentinel-2, Sentinel-3
- **Python Version:** 3.8+
- **Key Dependencies:** geopandas, rasterio, matplotlib, numpy, requests, pystac-client, stackstac
- **Data Format:** Cloud Optimized GeoTIFF (COG), GeoJSON, Shapefile, GeoPackage

---

## Support & Contributing

For detailed information on specific applications and notebooks:

- **Fire applications:** See [`fireMaps_usingJupyter/README_FireNotebooks.md`](./fireMaps_usingJupyter/README_FireNotebooks.md)
- **Vegetation applications:** See [`leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md`](./leafAreaIndexMaps_usingJupyter/README_LeafAreaIndex_Notebooks.md)

Each application README provides:
- Complete notebook descriptions and workflows
- Use case guidance and selection help
- Troubleshooting and FAQ specific to that application
- Next steps and advanced topics
