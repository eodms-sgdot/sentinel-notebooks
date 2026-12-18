"""Single-tile Sentinel-2 LAI (SL2P) for a one-week window, e.g. Ottawa (MGRS 18TVR), last week of September.

Run from the repo root:  python LAI_S2_Tile.py
Needs: pystac_client, stackstac, rioxarray, xarray, dask, numpy, pandas and the sl2p_nets/ pickles.
"""
import os
import sys

import numpy as np
import xarray as xr
import pystac_client
import odc.stac
import rioxarray  # noqa: F401  (registers the .rio accessor)

# now we have this code inside source, so these two lines are replaced with following three lines
#ROOT = os.path.dirname(os.path.abspath(__file__))
#sys.path.insert(0, os.path.join(ROOT, 'source')) 
from pathlib import Path
SOURCE_DIR = Path(__file__).resolve().parent
ROOT = SOURCE_DIR.parent
sys.path.insert(0, str(SOURCE_DIR))

import SL2P_V1
import SL2P_NetsTools as NT
# ----------------------------------------------------------------------------------------------------------
# User settings
# ----------------------------------------------------------------------------------------------------------
MGRS_TILE  = '18TVR'                          # Sentinel-2 tile covering Ottawa
START, END = '2026-09-24', '2026-09-27'       # last week of September
RESOLUTION = 20                               # metres; the S2_SR networks are trained for 20 m
MAX_CLOUD  = 60                               # scene-level eo:cloud_cover limit (%)
PRODUCTS   = ['LAI', 'FAPAR', 'FCOVER', 'ALBEDO']
OUT_DIR    = ROOT / 'Results' / 'Elem84_S2' / 'PerTileAvg/'
ROWS_PER_BLOCK = 1024                          # limits memory use while applying the networks
STAC_URL   = 'https://earth-search.aws.element84.com/v1'

#from eoImage.py
# 'LEAF_BANDS':['green', 'red', 'rededge1', 'rededge2', 'rededge3', 'nir08', 'swir16', 'swir22'],
# 'CLOUD': 'CLOUDY_PIXEL_PERCENTAGE',
# 'SZA': 'view:sun_elevation',
# 'SAA': 'view:sun_azimuth', 
# 'VZA': 'view:sun_elevation',            
# 'VAA': 'view:sun_azimuth',
# SSR        = eoIM.SSR_META_DICT['S2_SR']
# BANDS      = SSR['LEAF_BANDS']  
BANDS      = ['green', 'red', 'rededge1', 'rededge2', 'rededge3', 'nir08', 'swir16', 'swir22']              # green, red, rededge1-3, nir08, swir16, swir22
SSR        = {'NAME': 'S2_SR', 'LEAF_BANDS': BANDS}   # the only two keys SL2P_V1.make_DS_options uses
SCL_VALID  = [4, 5, 7]                        # vegetation, bare soil, unclassified


def search_items():
    catalog = pystac_client.Client.open(STAC_URL)
    search = catalog.search(
        collections=['sentinel-2-l2a'],
        datetime=f'{START}/{END}',
        query={'grid:code': {'eq': f'MGRS-{MGRS_TILE}'}, 'eo:cloud_cover': {'lt': MAX_CLOUD}},
    )
    items = list(search.items())
    if not items:
        raise SystemExit('No Sentinel-2 scenes found for the given tile and dates.')
    print(f'STAC URL:', STAC_URL)
    print(f'Found {len(items)} scenes:', [i.id for i in items])
    return items


def mean_cos_angles(items):
    print(f"Calculating mean COS angles for {len(items)} scenes.")
    """Scene-level mean angles from STAC metadata -> (cosVZA, cosSZA, cosRAA)."""
    sza = np.mean([90.0 - i.properties['view:sun_elevation'] for i in items])
    saa = np.mean([i.properties['view:sun_azimuth'] for i in items])
    vza = np.mean([i.properties.get('view:incidence_angle', 0.0) for i in items])
    vaa = np.mean([i.properties.get('view:azimuth', saa) for i in items])
    print(f"Mean angles (deg): VZA={vza}, SZA={sza}, RAA={saa - vaa}")
    return (np.cos(np.deg2rad(vza)), np.cos(np.deg2rad(sza)), np.cos(np.deg2rad(saa - vaa)))


def main():
    items = search_items()
    props = items[0].properties
    # Earth Search v1 uses 'proj:code' ("EPSG:32618"); older STAC proj extension uses 'proj:epsg'
    epsg = int(props['proj:epsg']) if 'proj:epsg' in props else int(str(props['proj:code']).split(':')[1])
    print(f"Using EPSG:{epsg}")
    # Lazy load of raw DN; stackstac crashes with this pandas version, so odc-stac is used instead
    ds = odc.stac.load(items, bands=BANDS + ['scl'], crs=f'EPSG:{epsg}', resolution=RESOLUTION,
                       bbox=items[0].bbox, groupby='id', chunks={'x': 1024, 'y': 1024})
    
    band_meta = items[0].assets[BANDS[0]].extra_fields['raster:bands'][0]
    scale, offset = band_meta.get('scale', 0.0001), band_meta.get('offset', -0.1)

    raw  = ds[BANDS].to_dataarray('band').transpose('time', 'band', 'y', 'x')
    refl = (raw.astype('float32') * scale + offset).where(raw > 0)  # DN 0 is nodata
    print(f"Stacked reflectance shape: {refl.shape}")

    clear = ds['scl'].isin(SCL_VALID)
    cosVZA, cosSZA, cosRAA = mean_cos_angles(items)
    print("Mean COS Angles:", cosVZA, cosSZA, cosRAA)
    # SL2P networks (all land-cover networks are evaluated and the maximum is kept, as in the main pipeline)
    DS_Options = SL2P_V1.make_DS_options(os.path.join(ROOT, 'sl2p_nets'), SSR)
    nets, _    = NT.makeModels(DS_Options)
    VPs        = {p: SL2P_V1.make_VP_options(p) for p in PRODUCTS}

    ny, nx = refl.sizes['y'], refl.sizes['x']
    maps   = {p: np.full((ny, nx), np.nan, dtype='float32') for p in PRODUCTS}
    print(f"Processing image of size {ny}x{nx}")
    for y0 in range(0, ny, ROWS_PER_BLOCK):
        sl = slice(y0, min(y0 + ROWS_PER_BLOCK, ny))
        comp = refl.isel(y=sl).where(clear.isel(y=sl)).median('time', skipna=True).compute()  # (band, y, x)
        h, w = comp.sizes['y'], comp.sizes['x']

        angles  = np.stack([np.full((h, w), c, dtype='float32') for c in (cosVZA, cosSZA, cosRAA)])
        stacked = xr.DataArray(np.concatenate([angles, comp.values]),
                               coords={'y': comp['y'].values, 'x': comp['x'].values},
                               dims=['band', 'y', 'x'])

        no_data = np.isnan(comp.values).any(axis=0)
        for p, VP in VPs.items():
            est = NT.one_vege_param_map(nets, VP, stacked, None).values
            maps[p][sl] = np.where(no_data, np.nan, np.clip(est, VP['outmin'], VP['outmax'])).astype('float32')
        print(f'Processed rows {sl.start}-{sl.stop} of {ny}')

    os.makedirs(OUT_DIR, exist_ok=True)
    for p, arr in maps.items():
        out = xr.DataArray(arr, coords={'y': refl['y'].values, 'x': refl['x'].values}, dims=['y', 'x'], name=p)
        out = out.rio.write_crs(f'EPSG:{epsg}')
        out.rio.write_nodata(np.nan, inplace=True)
        out_tif = os.path.join(OUT_DIR, f'{p}_S2_{MGRS_TILE}_{START}_{END}.tif')
        out.rio.to_raster(out_tif, compress='deflate')
        print('Saved', out_tif)


if __name__ == '__main__':
    main()
