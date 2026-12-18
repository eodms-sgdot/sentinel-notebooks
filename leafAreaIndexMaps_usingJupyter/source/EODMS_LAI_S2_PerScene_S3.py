"""Run SL2P for one scene whose COGs and metadata JSON are stored in S3.

Configure S3_BUCKET, S3_PREFIX, and METADATA_FILENAME below. The JSON must
include saa, sza, vaa, vza, cloud_percent, and crs. It may include scene_id,
date, and a cogs mapping from source band codes (B03, B04, B05, B06, B07,
B08, B11, B12, SCL) to S3 keys or filenames. If cogs is omitted, COG files
are discovered by band code in their filenames under S3_PREFIX.

Example metadata:
{
    "scene_id": "S2B_MSIL2A_20260924T155909_T18TVR",
    "date": "2026-09-24",
    "cloud_percent": 12.5,
    "crs": "EPSG:32618",
    "saa": 150.0,
    "sza": 35.0,
    "vaa": 145.0,
    "vza": 4.0,
    "cogs": {"B03": "B03.tif", "B04": "B04.tif"}
}
"""
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys

import boto3
import numpy as np
import rioxarray  # noqa: F401
import rasterio
from rasterio.crs import CRS
from rasterio.session import AWSSession
import xarray as xr

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import SL2P_NetsTools as NT
import SL2P_V1
import eodms_s2_tools

S3_BUCKET = "your-bucket-name"
S3_PREFIX = "path/to/one/scene"
METADATA_FILENAME = "metadata.json"
AWS_PROFILE = os.getenv("AWS_PROFILE") or None
AWS_REGION = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or None

MGRS_TILE = "18TVR"
MAX_CLOUD = 60
PRODUCTS = ["LAI", "FAPAR", "FCOVER", "ALBEDO"]
BANDS = ["green", "red", "rededge1", "rededge2", "rededge3", "nir08", "swir16", "swir22"]
SOURCE_BANDS = ["B03", "B04", "B05", "B06", "B07", "B08", "B11", "B12", "SCL"]
SSR = {"NAME": "S2_SR", "LEAF_BANDS": BANDS}
SCL_VALID = [4, 5, 7]
REFLECTANCE_SCALE = 0.0001
REFLECTANCE_OFFSET = -0.1
CHUNKS = {"x": 1024, "y": 1024}
ROWS_PER_BLOCK = 1024
NETWORK_DIR = ROOT.parent / "sl2p_nets"
OUTPUT_DIR = ROOT.parent / "Results" / "EODMS_S2_S3" / "PerScene"


def get_metadata_key():
    prefix = S3_PREFIX.strip("/")
    return f"{prefix}/{METADATA_FILENAME}" if prefix else METADATA_FILENAME


def load_metadata(s3_client):
    response = s3_client.get_object(Bucket=S3_BUCKET, Key=get_metadata_key())
    try:
        metadata = json.loads(response["Body"].read())
    finally:
        response["Body"].close()

    if not isinstance(metadata, dict):
        raise ValueError("Scene metadata JSON must contain a JSON object.")
    required = ("saa", "sza", "vaa", "vza", "cloud_percent", "crs")
    missing = [field for field in required if field not in metadata]
    if missing:
        raise KeyError(f"Missing metadata fields: {', '.join(missing)}")
    return metadata


def list_cog_keys(s3_client):
    prefix = S3_PREFIX.strip("/")
    prefix = f"{prefix}/" if prefix else ""
    keys = []
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=S3_BUCKET, Prefix=prefix):
        for item in page.get("Contents", []):
            key = item["Key"]
            if key.lower().endswith((".tif", ".tiff")):
                keys.append(key)
    return keys


def resolve_cog_key(value):
    value = str(value).strip()
    if value.startswith("s3://"):
        bucket, separator, key = value[5:].partition("/")
        if not separator or bucket != S3_BUCKET:
            raise ValueError(f"COG URI must refer to bucket {S3_BUCKET!r}: {value}")
        return key
    if value.startswith("/vsis3/"):
        bucket, separator, key = value[len("/vsis3/"):].partition("/")
        if not separator or bucket != S3_BUCKET:
            raise ValueError(f"COG path must refer to bucket {S3_BUCKET!r}: {value}")
        return key

    value = value.lstrip("/")
    prefix = S3_PREFIX.strip("/")
    if not prefix or value.startswith(f"{prefix}/") or "/" in value:
        return value
    return f"{prefix}/{value}"


def discover_cogs(s3_client, metadata):
    cogs = {}
    metadata_cogs = metadata.get("cogs", {})
    if metadata_cogs and not isinstance(metadata_cogs, dict):
        raise ValueError("The metadata 'cogs' field must be an object keyed by band code.")

    for band in SOURCE_BANDS:
        value = metadata_cogs.get(band) or metadata_cogs.get(band.lower())
        if value:
            cogs[band] = resolve_cog_key(value)

    missing = [band for band in SOURCE_BANDS if band not in cogs]
    if missing:
        keys = list_cog_keys(s3_client)
        for band in missing:
            pattern = re.compile(rf"(?<![A-Z0-9]){re.escape(band)}(?![A-Z0-9])", re.IGNORECASE)
            matches = [key for key in keys if pattern.search(PurePosixPath(key).name)]
            if band == "B08" and len(matches) > 1:
                ten_meter = [key for key in matches if re.search(r"(?:^|[_-])10m(?:[_\-.]|$)", key, re.IGNORECASE)]
                if ten_meter:
                    matches = ten_meter
            if len(matches) != 1:
                raise ValueError(
                    f"Expected one COG for {band}, found {len(matches)}. "
                    "Provide an explicit metadata 'cogs' mapping."
                )
            cogs[band] = matches[0]

    return {band: f"/vsis3/{S3_BUCKET}/{key}" for band, key in cogs.items()}


def get_scene_crs(metadata):
    value = metadata["crs"]
    if isinstance(value, dict):
        value = value.get("epsg") or value.get("wkt")
    if value is None:
        raise ValueError("Metadata 'crs' must contain an EPSG code or CRS definition.")
    if isinstance(value, int) or str(value).isdigit():
        value = f"EPSG:{value}"
    return CRS.from_user_input(value)


def scene_output_tag(metadata):
    date_value = metadata.get("date") or metadata.get("datetime") or "undated"
    date_tag = re.sub(r"[^0-9]", "", str(date_value))[:8] or "undated"
    scene_id = metadata.get("scene_id") or PurePosixPath(S3_PREFIX.rstrip("/")).name
    scene_tag = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(scene_id))
    return f"{date_tag}_{scene_tag}"


def process_scene(metadata, cog_paths, boto_session, nets, vps):
    cloud_percent = float(metadata["cloud_percent"])
    if cloud_percent > MAX_CLOUD:
        print(f"Skipping scene: cloud cover {cloud_percent}% exceeds {MAX_CLOUD}%.")
        return

    metadata_crs = get_scene_crs(metadata)
    angles = tuple(float(metadata[name]) for name in ("vza", "sza", "saa", "vaa"))
    cos_angles = (
        np.cos(np.deg2rad(angles[0])),
        np.cos(np.deg2rad(angles[1])),
        np.cos(np.deg2rad(angles[2] - angles[3])),
    )

    aws_session = AWSSession(boto_session)
    with rasterio.Env(aws_session, GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        dataset = eodms_s2_tools.make_ds_from_cogs(cog_paths, chunks=CHUNKS)
        source_crs = dataset["rededge1"].rio.crs
        if source_crs is None:
            raise ValueError("The B05 COG has no CRS metadata.")
        if CRS.from_user_input(source_crs) != metadata_crs:
            raise ValueError(
                f"Metadata CRS {metadata_crs} does not match the B05 COG CRS {source_crs}."
            )

        raw = dataset[BANDS].to_dataarray("band").transpose("band", "y", "x")
        reflectance = (
            raw.astype("float32") * REFLECTANCE_SCALE + REFLECTANCE_OFFSET
        ).where(raw > 0)
        clear = dataset["scl"].isin(SCL_VALID)
        ny, nx = reflectance.sizes["y"], reflectance.sizes["x"]
        maps = {product: np.full((ny, nx), np.nan, dtype="float32") for product in PRODUCTS}
        print(f"Processing {scene_output_tag(metadata)}: {ny}x{nx}, {cloud_percent}% cloud")

        for y0 in range(0, ny, ROWS_PER_BLOCK):
            rows = slice(y0, min(y0 + ROWS_PER_BLOCK, ny))
            composite = reflectance.isel(y=rows).where(clear.isel(y=rows)).compute()
            height, width = composite.sizes["y"], composite.sizes["x"]
            angle_bands = np.stack([
                np.full((height, width), value, dtype="float32")
                for value in cos_angles
            ])
            stacked = xr.DataArray(
                np.concatenate([angle_bands, composite.values]),
                coords={"y": composite["y"].values, "x": composite["x"].values},
                dims=["band", "y", "x"],
            )
            no_data = np.isnan(composite.values).any(axis=0)
            for product, vp in vps.items():
                estimate = NT.one_vege_param_map(nets, vp, stacked, None).values
                maps[product][rows] = np.where(
                    no_data,
                    np.nan,
                    np.clip(estimate, vp["outmin"], vp["outmax"]),
                ).astype("float32")
            print(f"Processed rows {rows.start}-{rows.stop} of {ny}")

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        output_tag = scene_output_tag(metadata)
        for product, values in maps.items():
            output = xr.DataArray(
                values,
                coords={"y": reflectance["y"].values, "x": reflectance["x"].values},
                dims=["y", "x"],
                name=product,
            ).rio.write_crs(metadata_crs)
            output.rio.write_nodata(np.nan, inplace=True)
            output_path = OUTPUT_DIR / f"{product}_S2_{MGRS_TILE}_{output_tag}.tif"
            output.rio.to_raster(output_path, compress="deflate")
            print(f"Saved {output_path}")


def main():
    if S3_BUCKET == "your-bucket-name" or S3_PREFIX == "path/to/one/scene":
        raise ValueError("Set S3_BUCKET and S3_PREFIX before running this script.")
    if not NETWORK_DIR.is_dir():
        raise FileNotFoundError(f"SL2P network directory not found: {NETWORK_DIR}")

    boto_session = boto3.Session(profile_name=AWS_PROFILE, region_name=AWS_REGION)
    s3_client = boto_session.client("s3")
    metadata = load_metadata(s3_client)
    cog_paths = discover_cogs(s3_client, metadata)

    ds_options = SL2P_V1.make_DS_options(str(NETWORK_DIR), SSR)
    nets, _ = NT.makeModels(ds_options)
    vps = {product: SL2P_V1.make_VP_options(product) for product in PRODUCTS}
    process_scene(metadata, cog_paths, boto_session, nets, vps)


if __name__ == "__main__":
    main()