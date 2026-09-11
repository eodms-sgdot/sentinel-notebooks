from pathlib import Path
from awsLambdaBased import save_activeFire_as_polygonsTools as firePolygonsTools
#import manualRun_forPolysTools as firePolygonsTools
import boto3
from urllib.parse import urlparse
from pathlib import PurePosixPath
 
count = 0
#if files are in s3 bucket
s3 = boto3.client("s3")

bucket = "s2-fire-ard"
prefix = "Result_Images/Input_COG_Images/2026/08/10"

paginator = s3.get_paginator("list_objects_v2")

folder_files = {}

for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
    for obj in page.get("Contents", []):
        key = obj["Key"]

        folder = str(PurePosixPath(key).parent)

        if folder not in folder_files:
            folder_files[folder] = {
                "b12": None,
                "scl": None
            }

        if key.endswith("B12_20m_cog.tif"):
            folder_files[folder]["b12"] = key

        elif key.endswith("SCL_20m_cog.tif"):
            folder_files[folder]["scl"] = key
count = 0
for folder, files in folder_files.items():
    count = count + 1
    b12_key = files["b12"]
    scl_key = files["scl"]

    if not b12_key or not scl_key:
        print(f"Skipping {folder} - missing B12 or SCL")
        continue

    b12_cog_file = PurePosixPath(
        urlparse(f"s3://{bucket}/{b12_key}").path
    )

    scl_cog_file = PurePosixPath(
        urlparse(f"s3://{bucket}/{scl_key}").path
    )

    safeFileName = b12_cog_file.parent.name
    fireProjectName = "Sep_9_FirePolygon_Test_withSCLMask"

    print(f"Processing folder {count}: {safeFileName}")
    print(f"B12: {b12_cog_file}")
    print(f"SCL: {scl_cog_file}")

    firePolygonsTools.convert_firePixels_as_polygons(
        b12_cog_file,
        scl_cog_file,
        fireProjectName,
        safeFileName
    )
    print("----------------------------------------------------------------------------")
