import xarray as xr
import rioxarray as rxr
from pathlib import Path
import geopandas as gpd
import os

import requests
import math
import io
import zipfile
import json
from datetime import date, datetime

import rasterio
from rasterio.shutil import copy as rio_copy
from rasterio.enums import Resampling

#import matplotlib.pyplot as plt
import numpy as np

#For finding cloud level
import xml.etree.ElementTree as ET
import glob
import stat #for read only deletions
# --------------------------------------------------------------
# Function to get bbox for a given lat long and a radius length
# --------------------------------------------------------------
def bbox_from_point(lat, lon, half_size_km=1):
    # Convert km to degrees
    d_lat = half_size_km / 111.0
    d_lon = half_size_km / (111.0 * math.cos(math.radians(lat)))
    
    min_lat = lat - d_lat
    max_lat = lat + d_lat
    min_lon = lon - d_lon
    max_lon = lon + d_lon

    return [min_lon, min_lat, max_lon, max_lat]
    
# ---------------------------------------------
# Function to get bbox for a given geojson file
# ---------------------------------------------
def get_bbox(geojson_path):
    """Extracts bounding box coordinates from an input vector data file"""
    gdf = gpd.read_file(geojson_path) # you can use a .shp file also here directly

    if gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(4326)
    bbox = tuple([float(b) for b in gdf.total_bounds])

    return bbox

# ---------------------------------------------
# Function to search any ogc_api_url for a given space and time
# ---------------------------------------------
def stac_search(ogc_api_url, bbox, datetime_range):
    collections_url = open_ogc_url(ogc_api_url)
    if collections_url is None:
        raise ConnectionError("The OGC API collections endpoint is not available.")

    collection_id = "Sentinel-2"
    search_url = f"{ogc_api_url.rstrip('/')}/collections/{collection_id}/items"
    params = {
        "datetime": datetime_range,
        "bbox": ",".join(map(str, bbox)),
        "limit": 100,
    }
    response = requests.get(search_url, params=params, timeout=60)
    response.raise_for_status()
    return response

# ---------------------------------------------
# Function to check any ogc_api_url if it has collections
# ---------------------------------------------
def open_ogc_url(ogc_api_url):
    # Construct the collections endpoint
    collections_url = f"{ogc_api_url}/collections"
    # Send a GET request to the collections endpoint
    response = requests.get(collections_url)
    if response.status_code == 200:
        collections = response.json() 
        print("Collections available in the OGC API:")
        num_collections = len(collections.get("collections", []))
        print(f"OGC API Url is working. Number of collections: {num_collections}")
        return collections_url
    else:  
        print(f"OGC API Url is not working. Failed to retrieve collections. Status code: {response.status_code}")
        return None

def load_or_download_scenes(cache_path, stac_url, bbox, datetime_range, bands,
                            projectName, max_cloud=60, force_refresh=False):
    cache_path = Path(cache_path)
    settings = {
        "version": 1,
        "stac_url": stac_url,
        "bbox": list(bbox),
        "datetime_range": datetime_range,
        "bands": list(bands),
        "project": projectName,
        "max_cloud": max_cloud,
    }
    if cache_path.is_file() and not force_refresh:
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if cached["settings"] == settings:
                scenes = cached["scenes"]
                for scene in scenes:
                    scene["date"] = date.fromisoformat(scene["date"])
                    for name in ("sza", "saa", "vza", "vaa"):
                        scene[name] = float(scene[name])
                if scenes and all(
                    Path(scene["cogs"].get(band, "")).is_file()
                    for scene in scenes for band in bands
                ):
                    print(f"Loaded {len(scenes)} scenes from {cache_path}")
                    return scenes
                print("Cached COG files are missing; downloading scenes again.")
            else:
                print("Scene cache settings changed; downloading scenes again.")
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(
                f"Invalid scene cache {cache_path}. Set FORCE_REFRESH_SCENES = True "
                "to rebuild it."
            ) from error

    response = stac_search(stac_url, bbox, datetime_range)
    scenes = download_safe_make_cog(response, bands, projectName, max_cloud=max_cloud)
    saved_scenes = []
    for scene in scenes:
        saved = dict(scene)
        saved["date"] = scene["date"].isoformat()
        saved["safe_path"] = str(Path(scene["safe_path"]).resolve())
        saved["cogs"] = {
            band: str(Path(path).resolve()) for band, path in scene["cogs"].items()
        }
        for name in ("sza", "saa", "vza", "vaa"):
            saved[name] = float(scene[name])
        saved_scenes.append(saved)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps({"settings": settings, "scenes": saved_scenes}, indent=2),
        encoding="utf-8",
    )
    print(f"Saved {len(scenes)} scenes to {cache_path}")
    return scenes


def download_safe_make_cog(response, bands, projectName, max_cloud=60):
    features = response.json().get("features", [])
    print(f"Found {len(features)} Sentinel-2 features.")
    scenes = []

    for feature in features:
        properties = feature.get("properties", {})
        product_link = feature.get("assets", {}).get("product", {}).get("href")
        if not product_link or "MSIL2A" not in product_link:
            continue

        acquisition_start = properties.get("datetime") or properties.get("acquisition_start")
        if not acquisition_start:
            print(f"Skipping feature without an acquisition date: {product_link}")
            continue

        safe_path, cloud_percent, crs, sza, saa, vza, vaa, scale, offset = process_product_link(product_link, projectName)
        print(f"{acquisition_start}: {cloud_percent}% cloud, {crs}, {safe_path}")
        if cloud_percent > max_cloud:
            print(f"Skipping scene above the {max_cloud}% cloud threshold.")
            continue

        cog_paths = get_bands_as_cogs(bands, safe_path, scale, offset, projectName)
        scenes.append({
            "safe_path": safe_path,
            "date": datetime.fromisoformat(acquisition_start.replace("Z", "+00:00")).date(),
            "crs": crs,
            "cogs": cog_paths,
            "sza": sza,
            "saa": saa,
            "vza": vza,
            "vaa": vaa,
  
        })

    if not scenes:
        raise ValueError("No Sentinel-2 Level-2A scenes passed the cloud and metadata filters.")
    return scenes
    
# ---------------------------------------------
# Function to find cloud percentage and CRS
# ---------------------------------------------
def find_metadata_values(start_directory):
    
    xml_file = None

    for root, dirs, files in os.walk(start_directory):
        for file in files:
            if file in ("MTD_MSIL2A.xml", "MTD_MSIL1C.xml"):
                xml_file = os.path.join(root, file)
                break
        if xml_file: #you get inspire.xml in this not useful - check above logic
            break
    #"MTD_MSIL2A.xml"
    #--- 1. Find product XML (cloud info) ---
    print(f"-------- Extracting cloud level info from {xml_file}")
    tree = ET.parse(xml_file)
    root = tree.getroot()
    cloud = float(root.find(".//Cloud_Coverage_Assessment").text)
    scale = None
    scale = float(root.find(".//BOA_QUANTIFICATION_VALUE").text)
    """
    # Get quantification value
    for elem in root.iter():
        if elem.tag.endswith("BOA_QUANTIFICATION_VALUE"):
            scale = float(elem.text.strip())
            break
    """
    if scale is None:
        raise ValueError("BOA_QUANTIFICATION_VALUE not found")
    else:
        print("scale =", scale)

    # Get Green band (B03) offset
    offset = None
    offset = float(root.find(".//BOA_ADD_OFFSET").text)

    # fallback if namespace differs
    if offset is None:
        raise ValueError("Green band offset not found")
    else:
        print("offset =", offset)
    # MTD_TL.xml
     #--- 2. Find product XML (CRS info) ---
    tile_xml = glob.glob(os.path.join(start_directory, "**", "MTD_TL.xml"), recursive=True)

    crs = None
    if tile_xml:
        tree = ET.parse(tile_xml[0])
        root = tree.getroot()
        #crs = root.find(".//HORIZONTAL_CS_CODE").text
        
        # handle namespace
        ns = {'n1': root.tag.split('}')[0].strip('{')}

        node = root.find(".//n1:HORIZONTAL_CS_CODE", ns)
        if node is None:  # fallback if namespace not required
            node = root.find(".//HORIZONTAL_CS_CODE")

        if node is not None:
            crs = node.text   # e.g. "EPSG:32632"
            
        sza_node = root.find(".//n1:Mean_Sun_Angle/n1:ZENITH_ANGLE", ns)
        if sza_node is None:  # fallback if namespace not required
            sza_node = root.find(".//Mean_Sun_Angle/ZENITH_ANGLE")

        if sza_node is not None:
            sza = float(sza_node.text.strip())   # e.g. "17.5"
        
        sun_elevation = 90 - sza
        
        saa_node = root.find(".//n1:Mean_Sun_Angle/n1:AZIMUTH_ANGLE", ns)
        if saa_node is None:  # fallback if namespace not required
            saa_node = root.find(".//Mean_Sun_Angle/AZIMUTH_ANGLE")

        if saa_node is not None:
            saa = float(saa_node.text.strip())   # e.g. "17.5"
            
        vza_list = []
        vaa_list = []

        for angle in root.findall(".//Mean_Viewing_Incidence_Angle"):
            zenith = angle.find("ZENITH_ANGLE")
            azimuth = angle.find("AZIMUTH_ANGLE")

            if zenith is not None:
                vza_list.append(float(zenith.text))

            if azimuth is not None:
                vaa_list.append(float(azimuth.text))

        vza = sum(vza_list) / len(vza_list)
        vaa = sum(vaa_list) / len(vaa_list)
        
    #print (f"-------- CRS of this image is: {crs}")
    if cloud < 30:
        print("-------- ✅ Keep this scene")
    else:
        print("-------- ❌ Too cloudy")
    return crs,cloud, sza, saa, vza, vaa, scale, offset
    
# ---------------------------------------------
# Function to download the s3 data locally to process and get cloud and crs from XML before July 20 2026 - after that STAC has it as attribute
# ---------------------------------------------
def process_product_link(product_link, projectName):
    zip_name = Path(os.path.basename(product_link.split("?", 1)[0])).stem
    extract_to = Path("input_images/sentinel_2_safe") / projectName / zip_name
    extract_to.mkdir(parents=True, exist_ok=True)
    response = requests.get(product_link, timeout=300)
    response.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(response.content)) as zip_ref:
        zip_ref.extractall(extract_to)

    safe_dirs = list(extract_to.rglob("*.SAFE"))
    if not safe_dirs:
        raise FileNotFoundError(f"The downloaded archive contains no .SAFE directory: {product_link}")
    safe_path = str(safe_dirs[0])
    print(f"-------- Files extracted to '{safe_path}' ")
    crs, cloud_level, sza, saa, vza, vaa, scale, offset = find_metadata_values(safe_path)
    return safe_path, cloud_level, crs, sza, saa, vza, vaa, scale, offset
        
# ---------------------------------------------
# Function to remove files that are read only
# ---------------------------------------------
def remove_readonly(func, path, exc_info):
    os.chmod(path, stat.S_IWRITE)
    func(path)
# download functions stop until there
    
# now process function starts
# ---------------------------------------------
# Function to find image directory location in .SAFE extracted folder
# ---------------------------------------------
def find_img_data_dir(start_path):
    for root, dirs, files in os.walk(start_path):
        if "IMG_DATA" in dirs:
            return os.path.join(root, "IMG_DATA")
    return None

# ---------------------------------------------
# Function to find band location, because some are at 10m, some at 20m, some at 60m
# ---------------------------------------------    
def find_file_by_band_name(search_dir, band_to_search):
    for root, dirs, files in os.walk(search_dir):
        for file in files:
            if band_to_search in file:
                #return os.path.join(root, file)
                return root, file
    return None, None

# ---------------------------------------------
# Function to find a band and make it into a COG file
# ---------------------------------------------
def find_band_jp2file_make_cog(directory_to_search, band_to_search, safeFileName, scale, offset, projectName):
    band_file_dir, found_file = find_file_by_band_name(directory_to_search, band_to_search)
    if not found_file:
        raise FileNotFoundError(f"Could not find {band_to_search} JP2 under {directory_to_search}")
    band_filename = os.path.splitext(os.path.basename(found_file))[0]
    input_jp2 = os.path.join(band_file_dir, found_file)

    # without using scale and offset - first method
    with rasterio.open(input_jp2) as src:
        jp2_crs = src.crs
        cog_profile = src.profile.copy()

    #print(f"JP2 CRS is {jp2_crs}")

    # Output COG file path
    #output_dir = os.path.join("../", "input_images", "Input_COG_Images", projectName, safeFileName)
    output_dir = os.path.join("input_images", "Input_COG_Images", projectName, safeFileName)
    
    # Create folders if they don't exist
    os.makedirs(output_dir, exist_ok=True)

    
    output_cog = os.path.join(
        output_dir,
        band_filename + "_cog.tif"
    )
    
    # Define COG profile
    cog_profile.update({
        'driver': 'COG',
        'compress': 'deflate',
        'blocksize': 512,
        'overview_resampling': Resampling.nearest
    })

    # Convert JP2 to COG
    rio_copy(input_jp2, output_cog,  **cog_profile)
    
    """
    # with offset included while creating COG
    with rasterio.open(input_jp2) as src:
        nodata = src.nodata
        data = src.read(1).astype(np.int32)
        if nodata is not None:
            mask = data == nodata
        # Apply Sentinel-2 BOA offset
        data = data + offset
        # Prevent negatives becoming nodata
        data[data < 0] = 1
        if nodata is not None:
            data[mask] = nodata
        cog_profile = src.profile.copy()

    # Output COG file path
    output_dir = os.path.join(".", "input_images", "Input_COG_Images", projectName, safeFileName)
    
    # Create folders if they don't exist
    os.makedirs(output_dir, exist_ok=True)

    output_cog = os.path.join(
        output_dir,
        band_filename + "_cog.tif"
    )
    
    cog_profile.update(
        driver="COG",
        dtype="uint16",
        compress="deflate",
        blocksize=512,
        overview_resampling=Resampling.nearest
    )

    # Convert JP2 to COG - cannot add the modified data directly, so we write it manually
    # rio_copy(input_jp2, output_cog,  **cog_profile)
    with rasterio.open(output_cog, "w", **cog_profile) as dst:

        dst.write(data.astype(np.uint16), 1)

        dst.scales = [1/scale]
        dst.offsets = [0.0]
    """
    print(f"Converted JP2 to Cloud Optimized GeoTIFF: {output_cog}")
    return output_cog

# ---------------------------------------------
# Function to convert each band into a COG
# ---------------------------------------------
def get_bands_as_cogs(bands, inputDataDir, scale, offset,projectName):
    img_data_path = find_img_data_dir(inputDataDir)
    safeFileName_withSAFE_Ext = os.path.basename(inputDataDir)
    safeFileName = os.path.splitext(safeFileName_withSAFE_Ext)[0]
    if not img_data_path:
        raise FileNotFoundError(f"Could not find IMG_DATA under {inputDataDir}")
    print(f"'img_data' directory found at: {img_data_path}")
    results = {}
    
    for band in bands:
        resolution = "R10m" if band == "B08" else "R20m"
        band_dir = os.path.join(img_data_path, resolution)
        if not os.path.isdir(band_dir):
            raise FileNotFoundError(f"Could not find {resolution} band directory: {band_dir}")
        results[band] = find_band_jp2file_make_cog(band_dir, band, safeFileName, scale, offset, projectName)
        
    return results

def make_ds_from_cogs(cog_paths, chunks=None):
    band_map = {
        "green": "B03",
        "red": "B04",
        "rededge1": "B05",
        "rededge2": "B06",
        "rededge3": "B07",
        "nir08": "B08",
        "swir16": "B11",
        "swir22": "B12",
        "scl": "SCL"
    }
    missing = [source_band for source_band in band_map.values() if source_band not in cog_paths]
    if missing:
        raise KeyError(f"Missing COG paths for bands: {', '.join(missing)}")

    template = rxr.open_rasterio(cog_paths["B05"], chunks=chunks).squeeze()
    bands = {}
    for output_band, source_band in band_map.items():
        band = rxr.open_rasterio(cog_paths[source_band], chunks=chunks).squeeze()
        
        #Dec 29 CRS error check
        """
        print("Output band:", output_band)
        print("Band CRS:", band.rio.crs)
        print("Template CRS:", template.rio.crs)
        
        print("Band attributes:", band.attrs)
        print("Band coordinates:", list(band.coords))
        
        print("Band shape:", band.shape)
        print("Template shape:", template.shape)
        
        #---------------------------
        print("Spatial reference attributes:")
        print(band.spatial_ref.attrs)

        print("\nTemplate spatial reference:")
        print(template.spatial_ref.attrs)
        """
        if (
            band.rio.crs != template.rio.crs
            or band.sizes["x"] != template.sizes["x"]
            or band.sizes["y"] != template.sizes["y"]
            or not np.array_equal(band.x.values, template.x.values)
            or not np.array_equal(band.y.values, template.y.values)
        ):
            resampling = Resampling.nearest if output_band == "scl" else Resampling.average
            band = band.rio.reproject_match(template, resampling=resampling)
        bands[output_band] = band

    ds = xr.Dataset(bands)
    if chunks is not None:
        ds = ds.chunk(chunks)
    print(ds)
    return ds


def make_ds(foldername, bandfn_prefix, bandfn_suffix):
    folder = Path(foldername)
    band_map = {
        "green": "B03_20m",
        "red": "B04_20m",
        "rededge1": "B05_20m",
        "rededge2": "B06_20m",
        "rededge3": "B07_20m",
        "nir08": "B08_10m",
        "swir16": "B11_20m",
        "swir22": "B12_20m",
        "scl": "SCL_20m"
    }
    cog_paths = {
        source_band.removesuffix("_20m"): folder / f"{bandfn_prefix}{source_band}{bandfn_suffix}"
        for source_band in band_map.values()
    }
    return make_ds_from_cogs(cog_paths, chunks={"x": 1024, "y": 1024})
    
def find_scale_offset(foldername, bandfn_prefix, bandfn_suffix):
    red_file = (
        Path(foldername)
        / f"{bandfn_prefix}B04_20m{bandfn_suffix}"
    )

    da = rxr.open_rasterio(red_file).squeeze()

    print(da.attrs)
    print(da.dtype)
    print(da.min().compute())
    print(da.max().compute())