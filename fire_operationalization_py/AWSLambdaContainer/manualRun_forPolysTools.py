import geopandas as gpd
import pandas as pd
from datetime import datetime
from rasterio.features import shapes
from shapely.geometry import shape
from pathlib import Path
from urllib.parse import urlparse
from pathlib import PurePosixPath
import rasterio
import numpy as np
import sys
from shapely.geometry import Polygon,MultiPolygon
import boto3
s3 = boto3.client("s3")

def create_burn_mask(B12_path, SCL_Path, threshold=10000):

    with rasterio.open(B12_path) as b12_src:
        b12 = b12_src.read(1)
        b12_nodata = b12_src.nodata
        transform = b12_src.transform
        crs = b12_src.crs

    with rasterio.open(SCL_Path) as scl_src:
        scl_band = scl_src.read(1)

    # Vegetation, bare soil, unclassified
    valid_scl = [4, 5, 7]

    burn_mask = (
        (b12 > threshold) &
        (b12 != b12_nodata) &
        np.isin(scl_band, valid_scl)
    )

    return burn_mask, transform, crs

def mask_to_polygons(mask, transform):
    polygons = []

    for geom, value in shapes(mask.astype("uint8"), transform=transform):
        if value == 1:
            polygons.append(shape(geom))

    return polygons
    
def extract_datetime(safe_name):
    #S2A_MSIL2A_20260616T161701_N0512_R140_T17TMG_20260617T040935
    #print(f"Safe name is {safe_name}")
    parts = safe_name.split("_")
    
    dt_str = parts[2]  # '20260616T161701'
    #print(f"part to split is {dt_str}")
    dt = datetime.strptime(dt_str, "%Y%m%dT%H%M%S")

    return dt
    
def save_polygons(polygons, crs, fireProjectName, safe_filename):
    dt = extract_datetime(safe_filename)
    acq_date = dt.date()
    output_dir = Path("/tmp/Result_Images/ActiveFire_Polygon_GPKG/")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    #layername = f"suspectedFire_on_{acq_date}" # this wasnt practical since we have to upload back all layers everytime
    layername = "suspectedFire_polygons"
    pixelTo_gpkg = output_dir / "suspectedFire_polygons_manualRun.gpkg"
    dt = extract_datetime(safe_filename)
    s3.download_file(
    	"s2-fire-ard",
    	"Result_Polygons/suspectedFire_polygons_manualRun.gpkg",
    	pixelTo_gpkg)    
    try:
        gdf = gpd.read_file(pixelTo_gpkg, layer=layername)
        exists = True # will always be true now, since we didnt implement separate layers for each date
    except Exception:
        exists = False
    gpkg_file = pixelTo_gpkg
    existing_gdf = gpd.read_file(
    	pixelTo_gpkg,
    	layer=layername)
    print(f"Saved features: {len(existing_gdf)}")

    gdf = gpd.GeoDataFrame(
        {
            "geometry": polygons,
            "scene_id": safe_filename,
            "acq_date": dt.date(),
            "acq_time": dt.time()
        },
        crs=crs
    )
    # UTM units are metres
    gdf["area_sqm"] = gdf.geometry.area
    gdf["area_ha"] = gdf.geometry.area / 10000

    #Keep only polygons > 0.5ha
    large_gdf = gdf[gdf["area_ha"] > 0.5].copy()

    if not large_gdf.empty:
        new_gdf_3978 = large_gdf.to_crs("EPSG:3978")
        existing_gdf_3978 = existing_gdf.to_crs("EPSG:3978")
        # Append new polygons
        updated_gdf = pd.concat([existing_gdf_3978, new_gdf_3978], ignore_index=True)
        print(f"Existing features: {len(existing_gdf_3978)}")
        print(f"New features: {len(new_gdf_3978)}")
        print(f"Updated features: {len(updated_gdf)}")
        output_dir.mkdir(parents=True, exist_ok=True)
        if pixelTo_gpkg.exists():
            pixelTo_gpkg.unlink()
        updated_gdf.to_file(pixelTo_gpkg, layer=layername, driver="GPKG", overwrite=True)
        check_local = gpd.read_file(pixelTo_gpkg, layer=layername)
        print("Local file features:", len(check_local))
        date_str = safe_filename[11:19] # 20260804
        year = date_str[:4]
        month = date_str[4:6]
        day = date_str[6:8]
        print("Before upload:", len(updated_gdf))
        s3.upload_file(
            pixelTo_gpkg,
            "s2-fire-ard",
            #f"Result_Images/Input_COG_Images/{year}/{month}/{day}/{layername}.gpkg"
            f"Result_Polygons/suspectedFire_polygons_manualRun.gpkg"
            )
        print("✅ Polygon file created:", pixelTo_gpkg)
        s3.download_file(
    		"s2-fire-ard",
    		"Result_Polygons/suspectedFire_polygons_manualRun.gpkg",
    		"/tmp/verify.gpkg"
		)
        verify = gpd.read_file(
    		"/tmp/verify.gpkg",
    		layer=layername
		)
        print("Downloaded from S3:", len(verify))
    else:
        print("No larger than 0.5ha polygons here, could be false alarm!")


def merge_polygons(pixelTo_shp, crs, safe_filename, merged_polygons):

    gdf = gpd.read_file(pixelTo_shp)
    
    distance = 500  # meters

    # Expand polygons
    buffered = gdf.buffer(distance)

    # Merge overlapping buffers
    merged = buffered.union_all()  # GeoPandas >= 1.0
    
    #Simplify the edges
    outer = merged.simplify(
        tolerance=500,
        preserve_topology=True
    )
    
    # Shrink back
    shrunk = outer.buffer(-distance)

    if isinstance(shrunk, Polygon):
        shrunk = Polygon(shrunk.exterior)

    elif isinstance(shrunk, MultiPolygon):
        shrunk = MultiPolygon(
            Polygon(poly.exterior)
            for poly in shrunk.geoms
        )
    dt = extract_datetime(safe_filename)
    result = gpd.GeoDataFrame ({
        "geometry": [shrunk],
        "scene_id": safe_filename,
        "acq_date": dt.date(),
        "acq_time": dt.time()
        },
        crs=gdf.crs)
    # explode multipart geometry into individual polygons
    parts = result.explode(index_parts=False)
    has_large_polygon = (parts.geometry.area / 5000 > 1).any()

    if has_large_polygon:
        result.to_file(merged_polygons)
    else:
        print("No larger than 1ha polygons here, could be false alarm!")
        
def convert_firePixels_as_polygons(b12_path, scl_path, fireProjectName, safe_filename):
    #safe_filename = "S2B_MSIL2A_20260702T175909_N0512_R041_T14VMH_20260702T214234"
    input_dir = Path("/tmp/Result_Images/Input_COG_Images/") / fireProjectName / safe_filename
    s3_b12_path = f"s3://s2-fire-ard{b12_path}"
    s3_scl_path = f"s3://s2-fire-ard{scl_path}"
    #print(f"B12 Path is: {s3_b12_path}")  
    #print(f"SCL Path is: {s3_scl_path}")
    mask, transform, crs = create_burn_mask(s3_b12_path, s3_scl_path)

    polygons = mask_to_polygons(mask, transform)

    save_polygons(polygons, crs, fireProjectName, safe_filename)
    #merged_polygons = pixelTo_shp.parent / "burn_polygons_merged_simpl.shp"
    #merge_polygons(pixelTo_shp, crs, safe_filename, merged_polygons)

if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise ValueError("Please provide four arguments")
    b12_path = sys.argv[1]
    scl_path = sys.argv[2]
    fireProjectName = sys.argv[3]
    safe_filename = sys.argv[4]
    convert_firePixels_as_polygons(b12_path, scl_path, fireProjectName, safe_filename)
