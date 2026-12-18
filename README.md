# Scope 3 emissions from cattle supply zones

Code for the paper "Calculating Supply Chain Deforestation Emissions for Brazil's Meatpacking Sector: A New Corporate Accounting Methodology".

| File | Purpose |
|---|---|
| `scope3_inventory.py` | Applies the linear discounting and the market share to yearly gross emissions (Steps 4 and 5) |
| `zone_checks.py` | Supplier coverage of the zones, forest loss by driver, soil carbon of cleared areas |
| `test_scope3_inventory.py` | Tests of the discounting and allocation rules |

## Input

1. `emissions.csv`: one row per zone, columns `emit_MgCO2e_<year>` with the gross emissions of each year of clearing. For zones built from supplier records of several years, add `year_lastA`, the most recent year of supplier activity.
2. `shares.csv`: columns `year` and `share`, the head slaughtered in the plants under study divided by the head slaughtered in all plants. Years before the first record use the first share.

Gross emissions per zone and year were calculated in Google Earth Engine from public maps: deforestation (PRODES or Global Forest Watch) multiplied by emission factors based on Harris et al. (2021). Any tool that produces the table above can replace that step. The Earth Engine script is not in this repository.

## Run

```
pip install -r requirements.txt
python scope3_inventory.py emissions.csv shares.csv --report-year 2023
python scope3_inventory.py emissions.csv shares.csv --report-year 2023 --by-activity
python scope3_inventory.py emissions.csv --report-year 2023
python zone_checks.py paths.json coverage
pytest
```

The first line uses the zones as they are, the second counts each zone only until its last year of supplier activity, and the third applies no market share. Copy `paths_example.json` to `paths.json` and edit it before `zone_checks.py`.

`zone_checks.py` expects supplier properties as polygons with the fields `PropertyId` and `heads`, and zones with the field `year_lastA`. `loss_year_offset` is 0 when the raster stores 4 for 2004 and 100 when it stores 104.

## Data

Animal transit records and supplier locations are confidential and are not included. Public sources: [PRODES](https://terrabrasilis.dpi.inpe.br), [Global Forest Change](https://glad.earthengine.app/view/global-forest-change), [forest loss drivers](https://doi.org/10.5281/zenodo.19485190), [SoilGrids](https://soilgrids.org).
