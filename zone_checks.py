"""Checks of cattle supply zones against supplier records, forest loss drivers and soil carbon.

Run: python zone_checks.py paths.json <coverage | prodes_soil | drivers>
paths.json gives the input files; see paths_example.json and README.md.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.vrt import WarpedVRT
from rasterio.windows import Window

CONFIG = json.loads(Path(sys.argv[1]).read_text())
LOSS, DRIVERS, SOIL = CONFIG["loss_year"], CONFIG["drivers"], CONFIG["soil_carbon"]
OFFSET = CONFIG["loss_year_offset"]  # 100 if loss of 2004 is stored as 104
NAMES = {1: "permanent agriculture", 2: "hard commodities", 3: "shifting cultivation", 4: "logging",
         5: "wildfire", 6: "settlements and infrastructure", 7: "other natural disturbances", 0: "no driver"}
ZONES = ["scenario_1", "scenario_2a", "scenario_2b_all_years"]
STEP = 4096


def zone_shapes(crs):
    z = gpd.read_file(CONFIG["supplier_zones"])
    b = gpd.read_file(CONFIG["buffer_zones"]).to_crs(z.crs)
    parts = [b, z[z.year_lastA == 2023], z]
    return list(gpd.GeoSeries([p.geometry.unary_union for p in parts], crs=z.crs).to_crs(crs))


def block(args):
    col, row, shapes = args
    with rasterio.open(LOSS) as r:
        w = Window(col, row, min(STEP, r.width - col), min(STEP, r.height - row))
        loss = r.read(1, window=w)
        tr, shape, opt = r.window_transform(w), loss.shape, dict(crs=r.crs)
        ok = (loss >= OFFSET + 4) & (loss <= OFFSET + 23)
        loss = np.where(ok, loss.astype("int16") - OFFSET, 0)
        out = np.zeros((3, 24, 8)), np.zeros((3, 2))
        if not ok.any():
            return out
        opt.update(transform=tr, width=shape[1], height=shape[0])
        with rasterio.open(DRIVERS) as d, WarpedVRT(d, resampling=Resampling.nearest, **opt) as v:
            drv = v.read(1)
        with rasterio.open(SOIL) as s, WarpedVRT(s, resampling=Resampling.nearest, **opt) as v:
            soc = v.read(1)
    drv = np.where(drv > 7, 0, drv)
    for i, g in enumerate(shapes):
        m = ok & (rasterize([(g, 1)], out_shape=shape, transform=tr, dtype="uint8") == 1)
        np.add.at(out[0][i], (loss[m], drv[m]), 1)
        c = soc[m & (soc > 0)]
        out[1][i] += [c.sum(dtype="float64"), c.size]
    return out


def coverage():
    crs = gpd.read_file(CONFIG["supplier_zones"], rows=1).crs
    shapes, res = zone_shapes(crs), {}
    for name, f in CONFIG["supplier_properties"].items():
        g = gpd.read_file(f).to_crs(crs)
        heads = g.groupby("PropertyId").heads.sum()
        g = g.drop_duplicates("PropertyId").set_index("PropertyId")
        pt = g.geometry.representative_point()
        res[name] = {"properties": len(g), "heads": float(heads.sum())}
        for z, s in zip(ZONES, shapes):
            w = pt.within(s)
            res[name][z] = {"properties_share": round(float(w.mean()), 4),
                            "heads_share": round(float(heads[w[w].index].sum() / heads.sum()), 4)}
    return res


def prodes_soil():
    g = gpd.read_file(CONFIG["deforestation"], engine="fiona", where=CONFIG["deforestation_filter"])
    g = g[g.year.between(2004, 2023)]
    area = g.geometry.to_crs(rasterio.open(LOSS).crs).area.to_numpy() / 1e4
    p4 = g.geometry.representative_point().to_crs(4326)
    metric = rasterio.open(LOSS).crs
    pt, shapes = p4.to_crs(metric), zone_shapes(metric)
    with rasterio.open(SOIL) as s:
        soc = np.array([v[0] for v in s.sample(zip(p4.x, p4.y))], dtype=float)
    res = {}
    for z, s in zip(ZONES, shapes):
        m = pt.within(s).to_numpy() & (soc > 0)
        res[z] = {"area_ha": round(area[m].sum()), "mean_soc_tC_ha": round(float(np.average(soc[m], weights=area[m])), 2),
                  "area_ha_by_year": {int(y): round(area[m & (g.year == y).to_numpy()].sum()) for y in range(2008, 2024)}}
    return res


if __name__ == "__main__":
    part = sys.argv[2]
    if part == "coverage":
        out = coverage()
    elif part == "prodes_soil":
        out = prodes_soil()
    else:
        with rasterio.open(LOSS) as r:
            W, H, crs = r.width, r.height, r.crs
        shapes = zone_shapes(crs)
        jobs = [(c, r, shapes) for r in range(0, H, STEP) for c in range(0, W, STEP)]
        with ProcessPoolExecutor(10) as ex:
            parts = list(ex.map(block, jobs))
        n, soc = sum(p[0] for p in parts), sum(p[1] for p in parts)
        out = {z: {"loss_ha_2004_2023": round(n[i].sum() * 0.09),
                   "mean_soc_tC_ha": round(soc[i][0] / soc[i][1], 2),
                   "share": {NAMES[k]: round(n[i][:, k].sum() / n[i].sum(), 4) for k in range(8)},
                   "by_year": {2000 + y: {NAMES[k]: round(n[i][y, k] / n[i][y].sum(), 3) for k in range(8)}
                               for y in range(4, 24)}} for i, z in enumerate(ZONES)}
    Path(CONFIG["output_folder"], f"{part}.json").write_text(json.dumps(out, indent=1))
