"""Compute SL2P products separately for each Sentinel-2 STAC item."""
from datetime import datetime
from pathlib import Path
import re
import sys

import numpy as np
import odc.stac
import pystac_client
import rioxarray  # noqa: F401
import xarray as xr


SOURCE_DIR = Path(__file__).resolve().parent
ROOT = SOURCE_DIR.parent
sys.path.insert(0, str(SOURCE_DIR))

import SL2P_NetsTools as NT
import SL2P_V1


MGRS_TILE = '18TVR'
START, END = '2026-09-24', '2026-09-30'
RESOLUTION = 20
MAX_CLOUD = 60
PRODUCTS = ['LAI', 'FAPAR', 'FCOVER', 'ALBEDO']
ROWS_PER_BLOCK = 1024
STAC_URL = 'https://earth-search.aws.element84.com/v1'
OUT_DIR = ROOT / 'Results' / 'Elem84_S2' / 'PerScene'
NETWORK_DIR = ROOT / 'sl2p_nets'
BANDS = ['green', 'red', 'rededge1', 'rededge2', 'rededge3', 'nir08', 'swir16', 'swir22']
SSR = {'NAME': 'S2_SR', 'LEAF_BANDS': BANDS}
SCL_VALID = [4, 5, 7]


def search_items():
    catalog = pystac_client.Client.open(STAC_URL)
    search = catalog.search(
        collections=['sentinel-2-l2a'],
        datetime=f'{START}/{END}',
        query={
            'grid:code': {'eq': f'MGRS-{MGRS_TILE}'},
            'eo:cloud_cover': {'lt': MAX_CLOUD},
        },
    )
    items = list(search.items())
    if not items:
        raise SystemExit('No Sentinel-2 scenes found for the given tile and dates.')
    return items


def scene_angles(item):
    properties = item.properties
    sza = 90.0 - float(properties['view:sun_elevation'])
    saa = float(properties['view:sun_azimuth'])
    vza = float(properties.get('view:incidence_angle', 0.0))
    vaa = float(properties.get('view:azimuth', saa))
    return tuple(
        np.cos(np.deg2rad(angle))
        for angle in (vza, sza, saa - vaa)
    )


def scene_output_tag(item, index):
    properties = item.properties
    acquisition = properties.get('datetime')
    if acquisition:
        acquisition = datetime.fromisoformat(str(acquisition).replace('Z', '+00:00'))
        date_tag = acquisition.strftime('%Y%m%dT%H%M%S')
    else:
        date_tag = f'scene{index:03d}'

    scene_id = re.sub(r'[^A-Za-z0-9_.-]+', '_', item.id)
    return f'{date_tag}_{scene_id}'


def load_scene(item, epsg):
    dataset = odc.stac.load(
        [item],
        bands=BANDS + ['scl'],
        crs=f'EPSG:{epsg}',
        resolution=RESOLUTION,
        bbox=item.bbox,
        groupby='id',
        chunks={'x': 1024, 'y': 1024},
    )

    band_meta = item.assets[BANDS[0]].extra_fields['raster:bands'][0]
    scale = band_meta.get('scale', 0.0001)
    offset = band_meta.get('offset', -0.1)
    raw = dataset[BANDS].to_dataarray('band').transpose('time', 'band', 'y', 'x')
    reflectance = (raw.astype('float32') * scale + offset).where(raw > 0)
    clear = dataset['scl'].isin(SCL_VALID)
    return reflectance, clear


def process_scene(item, index, nets, vps):
    properties = item.properties
    if 'proj:epsg' in properties:
        epsg = int(properties['proj:epsg'])
    else:
        epsg = int(str(properties['proj:code']).split(':')[1])

    print(f'Processing scene {index}: {item.id} (EPSG:{epsg})')
    reflectance, clear = load_scene(item, epsg)
    ny, nx = reflectance.sizes['y'], reflectance.sizes['x']
    maps = {product: np.full((ny, nx), np.nan, dtype='float32') for product in PRODUCTS}
    cos_angles = scene_angles(item)

    for y0 in range(0, ny, ROWS_PER_BLOCK):
        rows = slice(y0, min(y0 + ROWS_PER_BLOCK, ny))
        comp = reflectance.isel(time=0, y=rows).where(
            clear.isel(time=0, y=rows)
        ).compute()
        height, width = comp.sizes['y'], comp.sizes['x']

        angles = np.stack([
            np.full((height, width), value, dtype='float32')
            for value in cos_angles
        ])
        stacked = xr.DataArray(
            np.concatenate([angles, comp.values]),
            coords={'y': comp['y'].values, 'x': comp['x'].values},
            dims=['band', 'y', 'x'],
        )

        no_data = np.isnan(comp.values).any(axis=0)
        for product, vp in vps.items():
            estimate = NT.one_vege_param_map(nets, vp, stacked, None).values
            maps[product][rows] = np.where(
                no_data,
                np.nan,
                np.clip(estimate, vp['outmin'], vp['outmax']),
            ).astype('float32')

        print(f'  Processed rows {rows.start}-{rows.stop} of {ny}')

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    output_tag = scene_output_tag(item, index)
    for product, values in maps.items():
        output = xr.DataArray(
            values,
            coords={'y': reflectance['y'].values, 'x': reflectance['x'].values},
            dims=['y', 'x'],
            name=product,
        )
        output = output.rio.write_crs(f'EPSG:{epsg}')
        output.rio.write_nodata(np.nan, inplace=True)
        output_path = OUT_DIR / f'{product}_S2_{MGRS_TILE}_{output_tag}.tif'
        output.rio.to_raster(output_path, compress='deflate')
        print(f'  Saved {output_path}')


def main():
    if not NETWORK_DIR.is_dir():
        raise FileNotFoundError(f'SL2P network directory not found: {NETWORK_DIR}')

    ds_options = SL2P_V1.make_DS_options(str(NETWORK_DIR), SSR)
    nets, _ = NT.makeModels(ds_options)
    vps = {product: SL2P_V1.make_VP_options(product) for product in PRODUCTS}

    items = search_items()
    print(f'Found {len(items)} STAC items for MGRS tile {MGRS_TILE}')
    for index, item in enumerate(items, start=1):
        process_scene(item, index, nets, vps)


if __name__ == '__main__':
    main()