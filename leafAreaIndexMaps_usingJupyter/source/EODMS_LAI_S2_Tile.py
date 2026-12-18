"""Search EODMS for Sentinel-2 scenes, create COGs, and run single-tile LAI."""
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import rioxarray  # noqa: F401  (registers the .rio accessor)
import xarray as xr
from rasterio.enums import Resampling

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

import SL2P_V1
import SL2P_NetsTools as NT
import eodms_s2_tools

leafProjectName = "Ottawa_Sep_24_29_2026"
MGRS_TILE = "18TVR"
START, END = "2026-09-24", "2026-09-27"
START_DATETIME = f"{START}T00:00:00Z"
END_DATETIME = f"{END}T23:59:59Z"
STAC_URL = "https://www.eodms-sgdot.nrcan-rncan.gc.ca/search"
GEOJSON_PATH = Path(ROOT).parent / "ottawa_urban_boundary.geojson"
OUTPUT_DIR = Path(ROOT).parent / "Results/EODMS_S2/PerTileAvg/"
MAX_CLOUD = 60
PRODUCTS = ["LAI", "FAPAR", "FCOVER", "ALBEDO"]
BANDS = ["green", "red", "rededge1", "rededge2", "rededge3", "nir08", "swir16", "swir22"]
SSR = {"NAME": "S2_SR", "LEAF_BANDS": BANDS}
SCL_VALID = [4, 5, 7]
REFLECTANCE_SCALE = 0.0001
REFLECTANCE_OFFSET = -0.1
ROWS_PER_BLOCK = 1024
SOURCE_BANDS = ["B03", "B04", "B05", "B06", "B07", "B08", "B11", "B12", "SCL"]
SCENES_CACHE = Path(ROOT).parent / "input_images" / "Input_COG_Images" / leafProjectName / "scenes.txt"
FORCE_REFRESH_SCENES = False


def same_grid(left, right):
    return (
        left.rio.crs == right.rio.crs
        and left.sizes["x"] == right.sizes["x"]
        and left.sizes["y"] == right.sizes["y"]
        and np.array_equal(left.x.values, right.x.values)
        and np.array_equal(left.y.values, right.y.values)
    )


def align_dataset(dataset, template):
    aligned = {}
    for name, band in dataset.data_vars.items():
        if band.rio.crs is None:
            raise ValueError(f"Band {name!r} has no CRS metadata.")
        if same_grid(band, template):
            aligned[name] = band
        else:
            aligned[name] = band.rio.reproject_match(template, resampling=Resampling.nearest)
    return xr.Dataset(aligned)

def mean_cos_angles_from_eodms_scenes(scenes):
    print(f"Calculating mean COS angles for {len(scenes)} EODMS scenes.")
    """Scene-level mean angles from EODMS metadata -> (cosVZA, cosSZA, cosRAA)."""
    sza = np.mean([scene['sza'] for scene in scenes])
    saa = np.mean([scene['saa'] for scene in scenes])
    vza = np.mean([scene['vza'] for scene in scenes])
    vaa = np.mean([scene['vaa'] for scene in scenes])
    print(f"Mean angles (deg): VZA={vza}, SZA={sza}, RAA={saa - vaa}")
    return (np.cos(np.deg2rad(vza)), np.cos(np.deg2rad(sza)), np.cos(np.deg2rad(saa - vaa)))

def run_lai(scene_datasets, tile, start_date, end_date, output_dir, cos_angles):
    scene_datasets = sorted(scene_datasets, key=lambda entry: entry[0])
    template = scene_datasets[0][1]["rededge1"]
    aligned_scenes = []
    for scene_date, dataset in scene_datasets:
        dataset = align_dataset(dataset, template)
        aligned_scenes.append(dataset.expand_dims(time=[pd.Timestamp(scene_date)]))

    ds = xr.concat(aligned_scenes, dim="time", join="exact")
    raw = ds[BANDS].to_dataarray("band").transpose("time", "band", "y", "x")
    refl = (
        raw.astype("float32") * REFLECTANCE_SCALE + REFLECTANCE_OFFSET
    ).where(raw > 0)
    print(f"Stacked reflectance shape: {refl.shape}")

    clear = ds["scl"].isin(SCL_VALID)
    cos_vza, cos_sza, cos_raa = cos_angles
    print("Mean COS Angles:", cos_vza, cos_sza, cos_raa)

    network_dir = Path(ROOT).parent / "sl2p_nets"
    ds_options = SL2P_V1.make_DS_options(str(network_dir), SSR)
    nets, _ = NT.makeModels(ds_options)
    vps = {product: SL2P_V1.make_VP_options(product) for product in PRODUCTS}

    ny, nx = refl.sizes["y"], refl.sizes["x"]
    maps = {product: np.full((ny, nx), np.nan, dtype="float32") for product in PRODUCTS}
    print(f"Processing image of size {ny}x{nx}")
    for y0 in range(0, ny, ROWS_PER_BLOCK):
        rows = slice(y0, min(y0 + ROWS_PER_BLOCK, ny))
        composite = refl.isel(y=rows).where(clear.isel(y=rows)).median("time", skipna=True).compute()
        height, width = composite.sizes["y"], composite.sizes["x"]
        angles = np.stack([
            np.full((height, width), value, dtype="float32")
            for value in (cos_vza, cos_sza, cos_raa)
        ])
        stacked = xr.DataArray(
            np.concatenate([angles, composite.values]),
            coords={"y": composite["y"].values, "x": composite["x"].values},
            dims=["band", "y", "x"],
        )

        no_data = np.isnan(composite.values).any(axis=0)
        for product, vp in vps.items():
            estimate = NT.one_vege_param_map(nets, vp, stacked, None).values
            maps[product][rows] = np.where(
                no_data, np.nan, np.clip(estimate, vp["outmin"], vp["outmax"])
            ).astype("float32")
        print(f"Processed rows {rows.start}-{rows.stop} of {ny}")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    crs = template.rio.crs
    for product, array in maps.items():
        output = xr.DataArray(
            array,
            coords={"y": refl["y"].values, "x": refl["x"].values},
            dims=["y", "x"],
            name=product,
        ).rio.write_crs(crs)
        output.rio.write_nodata(np.nan, inplace=True)
        output_path = output_dir / f"{product}_S2_{tile}_{start_date}_{end_date}.tif"
        output.rio.to_raster(output_path, compress="deflate")
        print("Saved", output_path)


def main():
    if not GEOJSON_PATH.is_file():
        raise FileNotFoundError(f"AOI GeoJSON not found: {GEOJSON_PATH}")
    
    bbox = eodms_s2_tools.get_bbox(str(GEOJSON_PATH))
    datetime_range = f"{START_DATETIME}/{END_DATETIME}"
    scenes = eodms_s2_tools.load_or_download_scenes(
        SCENES_CACHE,
        STAC_URL,
        bbox,
        datetime_range,
        SOURCE_BANDS,
        leafProjectName,
        max_cloud=MAX_CLOUD,
        force_refresh=FORCE_REFRESH_SCENES,
    )
    print(scenes)
    scene_datasets = []
    for scene in scenes:
        print(f"Building dataset from SAFE scene: {scene['safe_path']}")
        dataset = eodms_s2_tools.make_ds_from_cogs(
            scene["cogs"], chunks={"x": 1024, "y": 1024}
        )
        scene_datasets.append((scene["date"], dataset))
    cos_angles = mean_cos_angles_from_eodms_scenes(scenes)
    run_lai(scene_datasets, MGRS_TILE, START, END, OUTPUT_DIR, cos_angles)


if __name__ == "__main__":
    main()
