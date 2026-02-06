"""Tests for openghg_resample attribute assignment and utility functions."""

import json
import os
import tempfile

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from openghg_resample import get_attributes, get_site_info, load_json
from openghg_resample._util import format_inlet


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_raw_dataset(species: str = "ch4", n_hours: int = 12) -> xr.Dataset:
    """Create a raw Dataset with no attributes assigned yet."""
    rng = np.random.default_rng(99)
    times = pd.date_range("2020-06-01", periods=n_hours, freq="h")
    values = rng.normal(loc=2000.0, scale=5.0, size=n_hours)
    return xr.Dataset({species: ("time", values)}, coords={"time": times})


# ---------------------------------------------------------------------------
# Tests — get_attributes: long_name placement
# ---------------------------------------------------------------------------

class TestGetAttributesLongName:
    """Verify that get_attributes sets long_name at the variable level only.

    This is the critical behaviour that links to the issue in _access.py:
    the resampling code must read long_name from the *variable*, not from
    the dataset, because get_attributes never puts it at dataset level.
    """

    def test_long_name_on_variable(self):
        """long_name should be set on the species variable's attrs."""
        ds = _make_raw_dataset("ch4")
        result = get_attributes(ds, species="ch4", units="ppb")

        assert "long_name" in result["ch4"].attrs
        assert result["ch4"].attrs["long_name"] == "mole_fraction_of_ch4_in_air"

    def test_long_name_not_on_dataset(self):
        """long_name must NOT be present in dataset-level attrs.

        This is the root cause of the original issue: the pre-fix code
        in _access.py reads ``data.attrs['long_name']`` which does not
        exist.
        """
        ds = _make_raw_dataset("ch4")
        result = get_attributes(ds, species="ch4", units="ppb")

        assert "long_name" not in result.attrs

    def test_long_name_without_mole_fraction(self):
        """When units are not mole-fraction units, long_name is just the species."""
        ds = _make_raw_dataset("co2")
        result = get_attributes(ds, species="co2", units="mg/m3")

        assert result["co2"].attrs["long_name"] == "co2"

    def test_long_name_ppm_units(self):
        """PPM units should give mole_fraction long_name."""
        ds = _make_raw_dataset("co2")
        result = get_attributes(ds, species="co2", units="ppm")

        assert result["co2"].attrs["long_name"] == "mole_fraction_of_co2_in_air"


# ---------------------------------------------------------------------------
# Tests — get_attributes: units assignment
# ---------------------------------------------------------------------------

class TestGetAttributesUnits:
    """Verify unit interpretation and assignment."""

    def test_ppb_interpreted(self):
        ds = _make_raw_dataset("ch4")
        result = get_attributes(ds, species="ch4", units="ppb")

        assert result["ch4"].attrs["units"] == "1e-9"

    def test_ppm_interpreted(self):
        ds = _make_raw_dataset("co2")
        result = get_attributes(ds, species="co2", units="ppm")

        assert result["co2"].attrs["units"] == "1e-6"

    def test_ppt_interpreted(self):
        ds = _make_raw_dataset("sf6")
        result = get_attributes(ds, species="sf6", units="ppt")

        assert result["sf6"].attrs["units"] == "1e-12"

    def test_unknown_units_passthrough(self):
        """Non-standard unit strings are stored as-is."""
        ds = _make_raw_dataset("o3")
        result = get_attributes(ds, species="o3", units="ug/m3")

        assert result["o3"].attrs["units"] == "ug/m3"

    def test_no_units_default(self):
        """When no units are given, 'unknown' is used."""
        ds = _make_raw_dataset("ch4")
        result = get_attributes(ds, species="ch4", units=None)

        assert result["ch4"].attrs["units"] == "unknown"


# ---------------------------------------------------------------------------
# Tests — get_attributes: global attributes
# ---------------------------------------------------------------------------

class TestGetAttributesGlobals:
    """Verify dataset-level (global) attributes."""

    def test_conventions_set(self):
        ds = _make_raw_dataset("ch4")
        result = get_attributes(ds, species="ch4")

        assert result.attrs["Conventions"] == "CF-1.8"

    def test_species_attr_set(self):
        ds = _make_raw_dataset("ch4")
        result = get_attributes(ds, species="ch4")

        assert result.attrs["species"] == "ch4"

    def test_calibration_scale(self):
        ds = _make_raw_dataset("ch4")
        result = get_attributes(ds, species="ch4", scale="WMO-X2004A")

        assert result.attrs["calibration_scale"] == "WMO-X2004A"

    def test_calibration_scale_default(self):
        ds = _make_raw_dataset("ch4")
        result = get_attributes(ds, species="ch4", scale=None)

        assert result.attrs["calibration_scale"] == "unknown"

    def test_sampling_period(self):
        ds = _make_raw_dataset("ch4")
        result = get_attributes(ds, species="ch4", sampling_period="60")

        assert result.attrs["sampling_period"] == "60"

    def test_custom_global_attributes(self):
        ds = _make_raw_dataset("ch4")
        result = get_attributes(
            ds, species="ch4", global_attributes={"source": "test"}
        )

        assert result.attrs["source"] == "test"


# ---------------------------------------------------------------------------
# Tests — get_attributes: site_info integration
# ---------------------------------------------------------------------------

class TestGetAttributesSiteInfo:
    """Verify that site_info populates station_long_name at dataset level."""

    def test_station_long_name_from_site_info(self):
        ds = _make_raw_dataset("ch4")
        site_info = {
            "MHD": {
                "ICOS": {
                    "long_name": "Mace Head, Ireland",
                    "latitude": 53.33,
                    "longitude": -9.9,
                }
            }
        }
        result = get_attributes(
            ds, species="ch4", site="MHD", network="ICOS", site_info=site_info
        )

        assert result.attrs["station_long_name"] == "Mace Head, Ireland"

    def test_no_site_info_no_station_attrs(self):
        ds = _make_raw_dataset("ch4")
        result = get_attributes(ds, species="ch4", site="MHD")

        assert "station_long_name" not in result.attrs

    def test_species_not_found_raises(self):
        ds = _make_raw_dataset("ch4")
        with pytest.raises(NameError, match="Cannot find species"):
            get_attributes(ds, species="n2o")


# ---------------------------------------------------------------------------
# Tests — get_attributes: variable renaming
# ---------------------------------------------------------------------------

class TestGetAttributesRenaming:
    """Verify that variable names are lowered and spaces replaced."""

    def test_uppercase_species_lowered(self):
        rng = np.random.default_rng(1)
        times = pd.date_range("2020-01-01", periods=6, freq="h")
        ds = xr.Dataset({"CH4": ("time", rng.normal(size=6))}, coords={"time": times})
        result = get_attributes(ds, species="ch4", units="ppb")

        assert "ch4" in result.data_vars

    def test_spaces_replaced_by_underscores(self):
        rng = np.random.default_rng(2)
        times = pd.date_range("2020-01-01", periods=6, freq="h")
        ds = xr.Dataset(
            {"ch4 variability": ("time", rng.normal(size=6))},
            coords={"time": times},
        )
        # Need ch4 as primary variable too for the species match
        ds["ch4"] = ("time", rng.normal(size=6))
        result = get_attributes(ds, species="ch4", units="ppb")

        assert "ch4_variability" in result.data_vars


# ---------------------------------------------------------------------------
# Tests — load_json
# ---------------------------------------------------------------------------

class TestLoadJson:
    """Tests for the load_json utility."""

    def test_loads_valid_json(self):
        payload = {"key": "value", "num": 42}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(payload, f)
            path = f.name

        try:
            result = load_json(path)
            assert result == payload
        finally:
            os.unlink(path)

    def test_loads_nested_json(self):
        payload = {"site": {"network": {"long_name": "Test Site"}}}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(payload, f)
            path = f.name

        try:
            result = load_json(path)
            assert result["site"]["network"]["long_name"] == "Test Site"
        finally:
            os.unlink(path)


# ---------------------------------------------------------------------------
# Tests — get_site_info
# ---------------------------------------------------------------------------

class TestGetSiteInfo:
    """Tests for the get_site_info utility."""

    def test_none_path_returns_empty(self):
        result = get_site_info(None)
        assert result == {}

    def test_loads_from_path(self):
        payload = {"WAO": {"ICOS": {"long_name": "Weybourne"}}}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(payload, f)
            path = f.name

        try:
            result = get_site_info(path)
            assert result["WAO"]["ICOS"]["long_name"] == "Weybourne"
        finally:
            os.unlink(path)

    def test_bundled_site_info(self):
        """Load the bundled data/site_info.json fixture."""
        site_info_path = os.path.join(
            os.path.dirname(__file__), "..", "data", "site_info.json"
        )
        result = get_site_info(site_info_path)

        assert "MHD" in result
        assert result["MHD"]["ICOS"]["long_name"] == "Mace Head, Ireland"
