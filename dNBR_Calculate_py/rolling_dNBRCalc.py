import boto3
import rasterio
import numpy as np

from rasterio.io import MemoryFile
from collections import defaultdict
from datetime import datetime

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BUCKET = "s2-fire-ard"

INPUT_PREFIX = "Result_Images/NBR_Images/"
OUTPUT_PREFIX = "Result_Images/dNBR_Images/"

NODATA = -9999.0

s3 = boto3.client("s3")


# --------------------------------------------------
# DISCOVER NBR FILES
# --------------------------------------------------

def find_nbr_files():

    grid_files = defaultdict(lambda: defaultdict(list))

    paginator = s3.get_paginator("list_objects_v2")

    for page in paginator.paginate(
        Bucket=BUCKET,
        Prefix=INPUT_PREFIX
    ):

        for obj in page.get("Contents", []):

            key = obj["Key"]

            if not key.lower().endswith(".tif"):
                continue

            relative = key[len(INPUT_PREFIX):]
            parts = relative.split("/")

            if len(parts) != 3:
                continue

            grid, date, filename = parts

            try:
                datetime.strptime(date, "%Y%m%d")
            except ValueError:
                continue

            grid_files[grid][date].append(key)

    return grid_files


# --------------------------------------------------
# READ RASTER FROM S3
# --------------------------------------------------

def read_s3_raster(key):

    response = s3.get_object(
        Bucket=BUCKET,
        Key=key
    )

    raster_bytes = response["Body"].read()

    with MemoryFile(raster_bytes) as memfile:

        with memfile.open() as src:

            data = src.read(1, masked=True)

            profile = src.profile.copy()

            grid_info = (
                src.crs,
                src.transform,
                src.shape
            )

    return data, profile, grid_info


# --------------------------------------------------
# SAVE RASTER TO S3
# --------------------------------------------------

def save_s3_raster(data, profile, key):

    profile = profile.copy()

    profile.update(
        driver="GTiff",
        dtype="float32",
        count=1,
        nodata=NODATA,
        compress="lzw"
    )

    with MemoryFile() as memfile:

        with memfile.open(**profile) as dst:
            dst.write(data.astype(np.float32), 1)

        s3.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=memfile.read()
        )


# --------------------------------------------------
# PROCESS EACH GRID
# --------------------------------------------------

def process_nbr():

    grid_files = find_nbr_files()

    for grid in sorted(grid_files):

        print(f"\nProcessing grid: {grid}")

        dates = sorted(grid_files[grid])

        rolling_nbr = None
        rolling_dnbr = None
        maximum_dnbr = None

        reference_grid = None

        for date in dates:

            files = grid_files[grid][date]

            if len(files) != 1:

                print(
                    f"Skipping {grid}/{date}: "
                    f"expected 1 NBR file, found {len(files)}"
                )

                continue

            key = files[0]

            print(f"  Processing {grid}/{date}")

            current_nbr, profile, grid_info = read_s3_raster(key)

            current_data = current_nbr.data.astype(np.float32)

            current_valid = (
                ~np.ma.getmaskarray(current_nbr)
                & np.isfinite(current_data)
            )

            # ------------------------------------------
            # FIRST DATE: INITIALIZE COMPOSITES
            # ------------------------------------------

            if rolling_nbr is None:

                rolling_nbr = np.full(
                    current_data.shape,
                    NODATA,
                    dtype=np.float32
                )

                rolling_nbr[current_valid] = (
                    current_data[current_valid]
                )

                rolling_dnbr = np.full(
                    current_data.shape,
                    NODATA,
                    dtype=np.float32
                )

                maximum_dnbr = np.full(
                    current_data.shape,
                    NODATA,
                    dtype=np.float32
                )

                reference_grid = grid_info

                print("    Initialized all three composites")

            else:

                # --------------------------------------
                # VERIFY RASTER ALIGNMENT
                # --------------------------------------

                if grid_info != reference_grid:

                    print(
                        f"    ERROR: Raster mismatch "
                        f"for {grid}/{date}"
                    )

                    continue

                # --------------------------------------
                # CALCULATE DATE-SPECIFIC dNBR
                # --------------------------------------

                previous_valid = (
                    (rolling_nbr != NODATA)
                    & np.isfinite(rolling_nbr)
                )

                diff_valid = (
                    previous_valid & current_valid
                )

                dnbr = np.full(
                    current_data.shape,
                    NODATA,
                    dtype=np.float32
                )

                dnbr[diff_valid] = (
                    rolling_nbr[diff_valid]
                    - current_data[diff_valid]
                )

                # --------------------------------------
                # UPDATE ROLLING dNBR
                # --------------------------------------

                rolling_dnbr[diff_valid] = (
                    dnbr[diff_valid]
                )

                # --------------------------------------
                # UPDATE MAXIMUM POSITIVE dNBR
                # --------------------------------------

                positive_change = (
                    diff_valid & (dnbr > 0)
                )

                first_positive = (
                    positive_change
                    & (maximum_dnbr == NODATA)
                )

                maximum_dnbr[first_positive] = (
                    dnbr[first_positive]
                )

                existing_positive = (
                    positive_change
                    & (maximum_dnbr != NODATA)
                )

                maximum_dnbr[existing_positive] = np.maximum(
                    maximum_dnbr[existing_positive],
                    dnbr[existing_positive]
                )

                # --------------------------------------
                # SAVE DATE-SPECIFIC dNBR
                # --------------------------------------

                dnbr_key = (
                    f"{OUTPUT_PREFIX}"
                    f"{grid}/{date}/"
                    f"dNBR_{grid}_{date}.tif"
                )

                save_s3_raster(
                    dnbr,
                    profile,
                    dnbr_key
                )

                # --------------------------------------
                # UPDATE ROLLING NBR
                # --------------------------------------

                rolling_nbr[current_valid] = (
                    current_data[current_valid]
                )

            # ------------------------------------------
            # SAVE ALL THREE COMPOSITES
            # ------------------------------------------

            outputs = {
                f"NBR_rolling_{grid}_{date}.tif":
                    rolling_nbr,

                f"dNBR_rolling_{grid}_{date}.tif":
                    rolling_dnbr,

                f"dNBR_max_{grid}_{date}.tif":
                    maximum_dnbr
            }

            for filename, data in outputs.items():

                output_key = (
                    f"{OUTPUT_PREFIX}"
                    f"{grid}/{date}/{filename}"
                )

                save_s3_raster(
                    data,
                    profile,
                    output_key
                )

                print(f"    Saved: {filename}")

    print("\nAll grids processed successfully!")


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":
    process_nbr()
