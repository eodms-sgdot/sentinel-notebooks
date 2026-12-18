# EODMS Sentinel-2: combined PerScene and PerTile architecture

This diagram describes the current local implementation in
[EODMS_LAI_S2_PerScene.py](source/EODMS_LAI_S2_PerScene.py) and
[EODMS_LAI_S2_Tile.py](source/EODMS_LAI_S2_Tile.py).
The latter is the **PerTile** workflow; there is currently no
`EODMS_LAI_S2_PerTile.py` entry point.

## Combined processing flow

Solid arrows show processing/data flow. Dotted arrows supply model configuration.
The green section is a common algorithm implemented separately in both entry
points, not a shared orchestration function.

```mermaid
flowchart TD
    CONFIG["Configuration in each entry point<br/>AOI GeoJSON, dates, project, cloud limit<br/>bands, products, cache and output paths"]

    subgraph SHARED["Shared scene preparation: eodms_s2_tools.py"]
        BBOX["get_bbox<br/>AOI bounds in EPSG:4326"]
        CACHE{"load_or_download_scenes<br/>Matching settings, nonempty scene cache,<br/>all requested COGs exist,<br/>and refresh disabled?"}
        REUSE["Read cached scene records"]
        SEARCH["stac_search / open_ogc_url<br/>Query EODMS Sentinel-2 collection"]
        SAFE["download_safe_make_cog<br/>Select Level-2A products with acquisition dates<br/>process_product_link: download ZIP and extract SAFE"]
        META["find_metadata_values<br/>Read cloud coverage, CRS and sun/view angles"]
        CLOUD{"Cloud coverage<br/>at or below MAX_CLOUD?"}
        SKIP["Skip scene"]
        COG["get_bands_as_cogs<br/>find_band_jp2file_make_cog<br/>Convert 8 spectral bands plus SCL to COGs"]
        SAVE["Save accepted scene records to scenes.txt"]
        SCENES["Scene records<br/>date, SAFE path, CRS, COG paths<br/>SZA, SAA, VZA, VAA"]
        DS["make_ds_from_cogs: once per scene<br/>Open bands as an xarray Dataset<br/>Match bands to the scene's B05 grid<br/>Spectral: average; SCL: nearest"]
    end

    CONFIG --> BBOX --> CACHE
    CACHE -->|Yes| REUSE --> SCENES
    CACHE -->|No| SEARCH --> SAFE --> META --> CLOUD
    CLOUD -->|No| SKIP
    SKIP -->|Next candidate| SAFE
    CLOUD -->|Yes| COG
    COG -->|Next candidate| SAFE
    COG -->|After all candidates| SAVE --> SCENES
    SCENES --> DS

    subgraph PER_SCENE["PerScene: EODMS_LAI_S2_PerScene.py"]
        SLOOP["process_scene<br/>One acquisition at a time"]
        SPREP["Scale reflectance: DN x 0.0001 - 0.1<br/>Mask raw DN at or below zero<br/>Build SCL-valid mask: 4, 5, 7"]
        SANGLES["scene_angles<br/>Use this scene's metadata<br/>cos VZA, cos SZA, cos SAA-minus-VAA"]
        SBLOCK["Read and SCL-mask each 500-row block<br/>No temporal compositing"]
    end

    subgraph PER_TILE["PerTile: EODMS_LAI_S2_Tile.py"]
        TALIGN["run_lai<br/>Sort acquisitions by date<br/>align_dataset / same_grid<br/>Match all scenes to earliest scene's B05 grid"]
        TSTACK["Concatenate scenes along time<br/>Scale reflectance: DN x 0.0001 - 0.1<br/>Mask raw DN at or below zero<br/>Build SCL-valid mask: 4, 5, 7"]
        TANGLES["mean_cos_angles_from_eodms_scenes<br/>Average each metadata angle in degrees<br/>Then calculate cos VZA, cos SZA, cos SAA-minus-VAA"]
        TBLOCK["For each 500-row block<br/>SCL-mask each acquisition<br/>Median reflectance over time, ignoring NaN"]
    end

    DS -->|PerScene mode| SLOOP --> SPREP --> SANGLES --> SBLOCK
    DS -->|PerTile mode| TALIGN --> TSTACK --> TBLOCK
    SCENES --> TANGLES --> TBLOCK

    subgraph MODELS["Shared model functions and local network files"]
        NETFILES[("sl2p_nets<br/>S2_SR 20 m network pickle files")]
        OPTIONS["SL2P_V1.make_DS_options<br/>SL2P_NetsTools.makeModels<br/>SL2P_V1.make_VP_options"]
        NETFILES --> OPTIONS
    end

    subgraph KERNEL["Same block algorithm in both scripts"]
        INPUT["Stack 11 input layers<br/>3 angle cosines plus 8 spectral reflectances"]
        INFER["For LAI, FAPAR, FCOVER and ALBEDO<br/>NT.one_vege_param_map calls applyNet<br/>Take maximum across network estimates"]
        CLEAN["Clip to each product's allowed range<br/>Any missing spectral input: output NaN<br/>Place float32 block into full output maps"]
        INPUT --> INFER --> CLEAN
    end

    SBLOCK --> INPUT
    TBLOCK --> INPUT
    OPTIONS -.-> INFER

    SOUT["PerScene: after all blocks of one scene<br/>4 GeoTIFFs with date, SAFE ID and scene index<br/>Results/EODMS_S2/PerScene<br/>Repeat for remaining scenes"]
    TOUT["PerTile: after all blocks of the composite<br/>4 GeoTIFFs with tile and date range<br/>Results/EODMS_S2/PerTileAvg"]
    CLEAN -->|PerScene mode| SOUT
    CLEAN -->|PerTile mode| TOUT

    classDef shared fill:#e8f1ff,stroke:#4267a8,color:#172b4d;
    classDef scene fill:#fff1df,stroke:#b97520,color:#4d310c;
    classDef tile fill:#f1e8ff,stroke:#8553ac,color:#39214f;
    classDef common fill:#e5f5e8,stroke:#39824b,color:#183d21;
    class BBOX,CACHE,REUSE,SEARCH,SAFE,META,CLOUD,SKIP,COG,SAVE,SCENES,DS shared;
    class SLOOP,SPREP,SANGLES,SBLOCK,SOUT scene;
    class TALIGN,TSTACK,TANGLES,TBLOCK,TOUT tile;
    class NETFILES,OPTIONS,INPUT,INFER,CLEAN common;
```

The candidate loop is abbreviated: an over-cloud scene is skipped after download
and metadata extraction. If no eligible scenes remain, the helper raises an
error rather than producing an empty result. A malformed cache also raises an
error with instructions to force a refresh; it is not silently reused.

## What is actually shared?

| Layer | Functions / resources | Used by both workflows |
| --- | --- | --- |
| AOI and scene retrieval | [eodms_s2_tools.py](source/eodms_s2_tools.py): `get_bbox`, `load_or_download_scenes`, `stac_search`, `open_ogc_url` | Obtain the same scene list; reuse the same cache when settings match. |
| SAFE ingestion | [eodms_s2_tools.py](source/eodms_s2_tools.py): `download_safe_make_cog`, `process_product_link`, `find_metadata_values` | Download/extract products and read cloud, CRS and angle metadata. |
| COG creation | [eodms_s2_tools.py](source/eodms_s2_tools.py): `get_bands_as_cogs`, `find_img_data_dir`, `find_band_jp2file_make_cog`, `find_file_by_band_name` | Read B08 at 10 m; other requested bands and SCL at 20 m; create band COGs. |
| Dataset preparation | [eodms_s2_tools.py](source/eodms_s2_tools.py): `make_ds_from_cogs` | Rename bands, match them to B05's grid and request 1024 x 1024 chunks. |
| Model configuration | [SL2P_V1.py](source/SL2P_V1.py): `make_DS_options`, `make_VP_options`; [SL2P_NetsTools.py](source/SL2P_NetsTools.py): `makeModels` | Load local S2_SR networks and configure output parameters. |
| Inference | [SL2P_NetsTools.py](source/SL2P_NetsTools.py): `one_vege_param_map`, `applyNet` | Run neural-network estimates for the 11-layer input stack. |
| Similar but duplicated logic | Both entry points | Reflectance scaling, SCL masking, block iteration, input stacking, clipping, output-map assembly and GeoTIFF writing are implemented in each script. |

Both call `one_vege_param_map(..., netID_map=None)`. The current helper evaluates
the available networks and takes the pixelwise maximum; these entry points do
not select networks using a land-cover map. Although `makeModels` constructs
both estimate and error networks, these workflows use only estimate networks.

## PerScene versus PerTile

| Aspect | PerScene | PerTile |
| --- | --- | --- |
| Processing unit | Each accepted acquisition independently | All accepted acquisitions combined on one reference grid |
| Grid | Each scene's own B05 grid | Earliest acquisition's B05 grid; inter-scene matching uses nearest-neighbor resampling for every band |
| Time reduction | None | Per-band, per-pixel median of valid reflectance before inference |
| Angles | Scene-specific metadata angles | Arithmetic mean of each metadata angle across scenes, then cosine |
| Model initialization | Once in `main`, before retrieving scenes | Once in `run_lai`, after scenes are loaded and aligned |
| Output count | Four rasters per accepted scene | Four rasters for the requested date range |
| Output values | Float32, product-range-clipped estimates | Float32, product-range-clipped estimates |
| Output format | Deflate-compressed GeoTIFF, CRS preserved, NaN nodata | Same |

### Important interpretation details

- **PerTile is not an average of the PerScene vegetation maps.** It applies SL2P
  to a temporal median of reflectance. The directory name `PerTileAvg` does not
  change this behavior.
- The eight spectral layers are ordered as green, red, rededge1, rededge2,
  rededge3, nir08, swir16 and swir22. The angle layers precede them.
- The configured valid SCL classes are 4 (vegetation), 5 (not vegetated) and
  7 (unclassified). This pixel mask is separate from the scene-level
  `MAX_CLOUD = 60` filter. A legacy 30-percent message in metadata extraction
  does not control scene acceptance.
- The AOI is used for a bounding-box search, not polygon clipping of outputs.
- `MGRS_TILE` labels output filenames; neither entry point explicitly filters
  returned scene records by that tile ID. The tile workflow aligns scenes to
  the reference footprint rather than creating a union-footprint mosaic.
- SAFE/COG creation paths are relative to the working directory, whereas the
  entry points anchor cache and output paths to the repository. Run from the
  repository root to keep these locations consistent.

This is a source-grounded architecture description; creating it does not run
downloads, model inference or modify the processing code.
