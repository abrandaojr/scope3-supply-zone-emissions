"""Discounted Scope 3 land-use change inventory for a set of supply zones.

Input 1: one CSV per zone map, one row per zone, with the columns emit_MgCO2e_<year>
(gross emissions from deforestation in that year) and, for zones built from supplier
records of several years, year_lastA (most recent year of supplier activity).
Input 2: a CSV with the columns year and share (head slaughtered in the plants under
study divided by head slaughtered in all plants, same year).

Run: python scope3_inventory.py emissions.csv shares.csv --report-year 2023 [--by-activity]
"""
import argparse

import pandas as pd

WINDOW = 20


def weights(report_year, window=WINDOW):
    """Linear discounting: w(a) = (2(window - a) - 1) / window**2 for an event a years old."""
    return pd.Series({report_year - a: (2 * (window - a) - 1) / window**2 for a in range(window - 1, -1, -1)})


def yearly(table, field, years, by_activity=False):
    """Sum of field over all zones, per year, in millions.

    With by_activity, a zone counts in a year only while it still had supplier activity
    in that year or later (year <= year_lastA).
    """
    out = {}
    for y in years:
        rows = table[table.year_lastA >= y] if by_activity else table
        out[y] = rows[f"{field}_{y}"].sum() / 1e6
    return pd.Series(out)


def fill_shares(shares, years):
    """Years before the first record keep the first observed share."""
    return shares.sort_index().reindex(years).bfill()


def contributions(gross, report_year, shares=None):
    """Contribution of each year of clearing to the inventory of report_year."""
    c = gross * weights(report_year)
    return c if shares is None else c * fill_shares(shares, gross.index)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("emissions")
    p.add_argument("shares", nargs="?")
    p.add_argument("--report-year", type=int, required=True)
    p.add_argument("--by-activity", action="store_true")
    a = p.parse_args()
    w = weights(a.report_year)
    gross = yearly(pd.read_csv(a.emissions), "emit_MgCO2e", w.index, a.by_activity)
    shares = pd.read_csv(a.shares).set_index("year").share if a.shares else None
    c = contributions(gross, a.report_year, shares)
    print(pd.DataFrame({"gross_Mt": gross, "weight": w, "contribution_Mt": c}).round(4).to_string())
    print(f"Gross emissions: {gross.sum():.2f} Mt CO2e\nInventory {a.report_year}: {c.sum():.2f} Mt CO2e")


if __name__ == "__main__":
    main()
