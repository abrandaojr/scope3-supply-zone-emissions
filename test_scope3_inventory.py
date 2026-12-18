import pandas as pd
import pytest

from scope3_inventory import contributions, weights, yearly


def test_weights_sum_to_one():
    w = weights(2023)
    assert len(w) == 20 and w.sum() == pytest.approx(1)
    assert w[2023] == pytest.approx(0.0975) and w[2004] == pytest.approx(0.0025)


def test_constant_emissions_give_the_same_inventory():
    gross = pd.Series(100.0, index=weights(2023).index)
    assert contributions(gross, 2023).sum() == pytest.approx(100)


def test_first_share_fills_earlier_years():
    gross = pd.Series(100.0, index=weights(2023).index)
    shares = pd.Series(0.5, index=range(2013, 2024))
    assert contributions(gross, 2023, shares).sum() == pytest.approx(50)


def test_zone_counts_only_until_its_last_year_of_activity():
    t = pd.DataFrame({"year_lastA": [2013, 2023], "emit_MgCO2e_2013": [1e6, 2e6], "emit_MgCO2e_2014": [1e6, 2e6]})
    assert yearly(t, "emit_MgCO2e", [2013, 2014], by_activity=True).tolist() == [3, 2]
