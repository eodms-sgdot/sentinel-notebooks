"""Compute SL2P products separately for each EODMS Sentinel-2 SAFE scene."""
import os
from pathlib import Path
import re
import sys

import numpy as np
import rioxarray  # noqa: F401  (registers the .rio accessor)
import xarray as xr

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
OUTPUT_DIR = Path(ROOT).parent / "Results/EODMS_S2/PerScene/"
NETWORK_DIR = Path(ROOT).parent / "sl2p_nets"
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


def scene_angles(scene):
    sza = float(scene["sza"])
    saa = float(scene["saa"])
    vza = float(scene["vza"])
    vaa = float(scene["vaa"])
    return (np.cos(np.deg2rad(vza)), np.cos(np.deg2rad(sza)), np.cos(np.deg2rad(saa - vaa)))


def scene_output_tag(scene, index):
    date_tag = scene["date"].strftime("%Y%m%d")
    scene_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", Path(scene["safe_path"]).stem)
    return f"{date_tag}_{scene_id}_scene{index:03d}"


def process_scene(scene, index, nets, vps):
    print(f"Processing scene {index}: {scene['safe_path']}")
    dataset = eodms_s2_tools.make_ds_from_cogs(
        scene["cogs"], chunks={"x": 1024, "y": 1024}
    )
    crs = dataset["rededge1"].rio.crs
    if crs is None:
        raise ValueError(f"Scene has no CRS metadata: {scene['safe_path']}")
    raw = dataset[BANDS].to_dataarray("band").transpose("band", "y", "x")
    refl = (
        raw.astype("float32") * REFLECTANCE_SCALE + REFLECTANCE_OFFSET
    ).where(raw > 0)
    clear = dataset["scl"].isin(SCL_VALID)
    cos_angles = scene_angles(scene)

    ny, nx = refl.sizes["y"], refl.sizes["x"]
    maps = {product: np.full((ny, nx), np.nan, dtype="float32") for product in PRODUCTS}
    print(f"Processing image of size {ny}x{nx}")
    for y0 in range(0, ny, ROWS_PER_BLOCK):
        rows = slice(y0, min(y0 + ROWS_PER_BLOCK, ny))
        composite = refl.isel(y=rows).where(clear.isel(y=rows)).compute()
        height, width = composite.sizes["y"], composite.sizes["x"]
        angles = np.stack([
            np.full((height, width), value, dtype="float32")
            for value in cos_angles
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

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_tag = scene_output_tag(scene, index)
    for product, array in maps.items():
        output = xr.DataArray(
            array,
            coords={"y": refl["y"].values, "x": refl["x"].values},
            dims=["y", "x"],
            name=product,
        ).rio.write_crs(crs)
        output.rio.write_nodata(np.nan, inplace=True)
        output_path = OUTPUT_DIR / f"{product}_S2_{MGRS_TILE}_{output_tag}.tif"
        output.rio.to_raster(output_path, compress="deflate")
        print("Saved", output_path)


def main():
    if not GEOJSON_PATH.is_file():
        raise FileNotFoundError(f"AOI GeoJSON not found: {GEOJSON_PATH}")
    if not NETWORK_DIR.is_dir():
        raise FileNotFoundError(f"SL2P network directory not found: {NETWORK_DIR}")

    ds_options = SL2P_V1.make_DS_options(str(NETWORK_DIR), SSR)
    nets, _ = NT.makeModels(ds_options)
    vps = {product: SL2P_V1.make_VP_options(product) for product in PRODUCTS}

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
    print(f"Found {len(scenes)} EODMS scenes")
    for index, scene in enumerate(scenes, start=1):
        process_scene(scene, index, nets, vps)


if __name__ == "__main__":
    main()
