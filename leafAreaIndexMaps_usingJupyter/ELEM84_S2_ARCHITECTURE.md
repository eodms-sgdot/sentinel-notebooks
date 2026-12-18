# Element 84 Sentinel-2: combined PerScene and PerTile architecture

This document describes the current implementation in
[Elem84_LAI_S2_PerScene.py](source/Elem84_LAI_S2_PerScene.py) and
[Elem84_LAI_S2_Tile.py](source/Elem84_LAI_S2_Tile.py).
Open this file in a Mermaid-capable Markdown preview to visualize the diagram.

## Combined processing flow

The two entry points run independently. This diagram combines their equivalent
steps for comparison; it does not imply that one script calls the other.
Solid arrows show processing/data flow, and dotted arrows supply model options.

```mermaid
flowchart TD
    CONFIG["Configuration in each entry point<br/>MGRS tile, dates, cloud limit, 20 m resolution<br/>8 spectral bands, SCL, 4 products"]

    subgraph ACCESS["Same access pattern, implemented in both scripts"]
        SEARCH["search_items<br/>pystac_client.Client.open: Element 84 Earth Search v1<br/>Collection: sentinel-2-l2a"]
        FILTER["Filter grid:code = MGRS tile<br/>Date range and eo:cloud_cover below MAX_CLOUD"]
        FOUND{"Any STAC items?"}
        STOP["Exit with no-scenes message"]
        ITEMS["STAC items<br/>Asset URLs, bounding boxes, projection,<br/>acquisition times and angle metadata"]
    end

    CONFIG --> SEARCH --> FILTER --> FOUND
    FOUND -->|No| STOP
    FOUND -->|Yes| ITEMS

    subgraph SCENE["PerScene: Elem84_LAI_S2_PerScene.py"]
        SLOOP["process_scene<br/>Loop over individual STAC items"]
        SLOAD["load_scene: odc.stac.load with one item<br/>Use this item's CRS and bounding box<br/>20 m grid, groupby=id, 1024 x 1024 chunks"]
        SREFL["Read scale and offset from this item's green asset<br/>Apply to all 8 spectral bands<br/>Mask raw DN at or below zero"]
        SANGLES["scene_angles<br/>Use this item's sun and viewing angles<br/>Compute cos VZA, cos SZA and cos RAA"]
        SBLOCK["For each 1024-row block<br/>Select time=0 and mask with SCL classes 4, 5, 7<br/>Compute block; no temporal composite"]
        SLOOP --> SLOAD --> SREFL --> SBLOCK
        SLOOP --> SANGLES --> SBLOCK
    end

    subgraph TILE["PerTile: Elem84_LAI_S2_Tile.py"]
        TLOAD["main: odc.stac.load with all items<br/>Use first returned item's CRS and bounding box<br/>20 m grid, groupby=id, 1024 x 1024 chunks"]
        TREFL["Read scale and offset from first item's green asset<br/>Apply to all items and all 8 spectral bands<br/>Mask raw DN at or below zero"]
        TANGLES["mean_cos_angles<br/>Average metadata angles in degrees across items<br/>Then compute cos VZA, cos SZA and cos RAA"]
        TBLOCK["For each 500-row block<br/>Mask each acquisition with SCL classes 4, 5, 7<br/>Median reflectance over time, ignoring NaN"]
        TLOAD --> TREFL --> TBLOCK
        TANGLES --> TBLOCK
    end

    ITEMS -->|PerScene mode| SLOOP
    ITEMS -->|PerTile mode| TLOAD
    ITEMS --> TANGLES

    subgraph MODELS["Actually shared model functions"]
        FILES[("Local sl2p_nets<br/>S2_SR 20 m network pickle files")]
        OPTIONS["SL2P_V1.make_DS_options<br/>NT.makeModels<br/>SL2P_V1.make_VP_options"]
        FILES --> OPTIONS
    end

    subgraph BLOCK["Same block algorithm, implemented in each entry point"]
        STACK["Stack 11 layers<br/>3 angle cosines followed by 8 spectral bands"]
        INFER["For LAI, FAPAR, FCOVER and ALBEDO<br/>NT.one_vege_param_map calls NT.applyNet<br/>Take pixelwise maximum across network estimates"]
        CLIP["Clip to product range<br/>Any missing spectral input: output NaN<br/>Insert float32 block into full output maps"]
        STACK --> INFER --> CLIP
    end

    SBLOCK --> STACK
    TBLOCK --> STACK
    OPTIONS -.-> INFER
    CLIP -->|PerScene: next block| SBLOCK
    CLIP -->|PerTile: next block| TBLOCK
    CLIP -->|PerScene: all blocks complete| SOUT
    CLIP -->|PerTile: all blocks complete| TOUT
    SOUT["4 GeoTIFFs for this acquisition<br/>Results/Elem84/PerScene<br/>Names contain tile, timestamp and item ID"]
    TOUT["4 GeoTIFFs for the date-range composite<br/>Results/Elem84/PerTileAvg<br/>Names contain tile, start date and end date"]
    SOUT -->|Next item, if any| SLOOP

    classDef shared fill:#e8f1ff,stroke:#4267a8,color:#172b4d;
    classDef scene fill:#fff1df,stroke:#b97520,color:#4d310c;
    classDef tile fill:#f1e8ff,stroke:#8553ac,color:#39214f;
    classDef common fill:#e5f5e8,stroke:#39824b,color:#183d21;
    class SEARCH,FILTER,FOUND,STOP,ITEMS shared;
    class SLOOP,SLOAD,SREFL,SANGLES,SBLOCK,SOUT scene;
    class TLOAD,TREFL,TANGLES,TBLOCK,TOUT tile;
    class FILES,OPTIONS,STACK,INFER,CLIP common;
```

Only the arrows for the active workflow apply: each repeats block preparation
and inference until its output maps are complete.

## Shared components versus duplicated logic

| Component | Implementation | Relationship |
| --- | --- | --- |
| STAC discovery | `search_items` in each entry point, using `pystac_client` | Separate functions with the same search pattern, not one shared helper. |
| Raster access | `odc.stac.load` | Common library; one item per load in PerScene, all items in one load in PerTile. |
| Preprocessing | Each entry point | Similar scaling, raw-DN masking, SCL filtering and xarray stacking logic. |
| Network configuration | [SL2P_V1.py](source/SL2P_V1.py): `make_DS_options`, `make_VP_options` | Actually shared functions loading local network data and product options. |
| Network construction | [SL2P_NetsTools.py](source/SL2P_NetsTools.py): `makeModels` | Actually shared function; both scripts use the estimate networks and discard the returned error networks. |
| Inference | [SL2P_NetsTools.py](source/SL2P_NetsTools.py): `one_vege_param_map`, `applyNet` | Actually shared functions; both scripts pass `netID_map=None` and take the maximum across available network estimates. |
| Output assembly | Each entry point | Similar clipping, NaN restoration, float32 map assembly and GeoTIFF writing. |

Unlike the EODMS workflow, neither script calls the EODMS SAFE download, COG
conversion or scene-cache helpers. The tile script imports
[eodms_s2_tools.py](source/eodms_s2_tools.py), but does not call its functions.
Raster data are loaded through STAC asset URLs; these scripts do not explicitly
create a local input cache or download and extract SAFE ZIP archives.

## PerScene versus PerTile

| Aspect | PerScene | PerTile |
| --- | --- | --- |
| Current configured dates | September 24-30, 2026 | September 24-27, 2026 |
| Processing unit | One returned STAC item at a time | All returned items on one output grid |
| Grid and footprint | Each item's CRS and bounding box | First returned item's CRS and bounding box; not an explicitly sorted earliest item or a union footprint |
| Reflectance calibration | Each item's green-asset scale/offset applied to all spectral bands | First item's green-asset scale/offset applied to all spectral bands and items |
| Time reduction | Select the single item's `time=0` slice | Median of valid reflectance over `time`, before SL2P inference |
| Angles | Per-item angles | Arithmetic mean of metadata angles, followed by cosine |
| Inference block height | 1024 rows | 500 rows |
| Model initialization | Once in `main`, before STAC search | Once in `main`, after loading/preprocessing setup |
| Output count | Four rasters per item | Four rasters for the composite |
| Output encoding | Float32, deflate-compressed GeoTIFF, CRS and NaN nodata | Same |

### Interpretation details

- **PerTile is not the average or median of PerScene vegetation products.**
  It runs SL2P on a per-band temporal median of masked reflectance, despite the
  output directory name `PerTileAvg`.
- The current date windows differ. Set matching dates and other settings before
  comparing the workflows using the same acquisitions.
- Both searches explicitly filter the MGRS tile and require scene cloud cover
  **strictly below 60 percent**. The separate pixel-level SCL mask accepts classes
  4 (vegetation), 5 (not vegetated) and 7 (unclassified).
- Scale and offset default to `0.0001` and `-0.1` when those keys are absent in
  the selected asset's first `raster:bands` record. That metadata record itself
  is required by the code.
- SZA is `90 - view:sun_elevation`; RAA is sun azimuth minus viewing azimuth.
  Missing viewing-incidence angle defaults to zero. Missing viewing azimuth
  defaults to the item's sun azimuth in PerScene, or the mean sun azimuth in
  PerTile. These are scene-level constants, not per-pixel angle rasters.
- Input order is cosVZA, cosSZA, cosRAA, green, red, rededge1, rededge2,
  rededge3, nir08, swir16 and swir22.
- Output clipping ranges are LAI 0-8, FAPAR 0-1, FCOVER 0-1 and ALBEDO 0-0.2.
  If any spectral input remains NaN, all four outputs at that pixel are NaN.
- The workflows request 1024 x 1024 load chunks but allocate full-sized output
  arrays for all four products; block inference does not make the whole
  pipeline constant-memory.

See also the [EODMS combined architecture](EODMS_S2_ARCHITECTURE.md).
This description is based on source inspection; creating it does not execute
remote searches, raster loading or model inference.
