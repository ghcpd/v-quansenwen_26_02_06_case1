"""Tests for openghg_resample surface observation resampling."""

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from openghg_resample import resample_obs_surface, get_attributes


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_hourly_dataset(species: str, n_hours: int = 24,
                         with_attributes: bool = False,
                         units: str = "ppb") -> xr.Dataset:
    """Create a simple hourly-resolution Dataset mirroring surface obs data.

    Parameters
    ----------
    species
        Name of the species variable (e.g. ``"ch4"``).
    n_hours
        Number of hourly data points.
    with_attributes
        If *True* the dataset is passed through ``get_attributes`` which
        sets ``long_name`` at the **variable** level (not dataset level),
        exactly as the upstream OpenGHG standardisation pipeline does.
    units
        Unit string for the species variable.
    """
    rng = np.random.default_rng(42)
    times = pd.date_range("2019-01-01", periods=n_hours, freq="h")
    values = rng.normal(loc=1900.0, scale=10.0, size=n_hours)

    ds = xr.Dataset(
        {species: ("time", values)},
        coords={"time": times},
    )

    if with_attributes:
        # Mirrors the upstream attribute assignment pipeline.
        # This sets long_name at the VARIABLE level only, not at the
        # dataset level — which is exactly the condition that exposed
        # the original issue.
        ds = get_attributes(ds, species=species, units=units)

    return ds


# ---------------------------------------------------------------------------
# Tests — with attributes (pipeline output)
# ---------------------------------------------------------------------------

class TestResampleWithAttributes:
    """Resampling when the dataset has been through get_attributes().

    ``get_attributes`` sets ``long_name`` and ``units`` on the species
    *variable* — never on the dataset itself.  The pre-fix code wrongly
    reads ``data.attrs['long_name']`` (dataset-level) instead of
    ``data[species].attrs['long_name']`` (variable-level).
    """

    def test_averaged_period_attrs(self):
        ds = _make_hourly_dataset("ch4", n_hours=24, with_attributes=True)
        result = resample_obs_surface(ds, species="ch4", average="4h")

        assert result.attrs["averaged_period"] == 14400.0
        assert result.attrs["averaged_period_str"] == "4h"

    def test_variability_variable_created(self):
        ds = _make_hourly_dataset("ch4", n_hours=24, with_attributes=True)
        result = resample_obs_surface(ds, species="ch4", average="4h")

        assert "mf_variability" in result.data_vars

    def test_variability_long_name(self):
        """The variability long_name should be derived from the species
        variable's long_name attribute (variable-level), not the dataset's."""
        ds = _make_hourly_dataset("ch4", n_hours=24, with_attributes=True)
        result = resample_obs_surface(ds, species="ch4", average="4h")

        expected = "mole_fraction_of_ch4_in_air_variability"
        assert result["mf_variability"].attrs["long_name"] == expected

    def test_variability_units(self):
        ds = _make_hourly_dataset("ch4", n_hours=24, with_attributes=True)
        result = resample_obs_surface(ds, species="ch4", average="4h")

        assert result["mf_variability"].attrs["units"] == "1e-9"

    def test_species_renamed_to_mf(self):
        ds = _make_hourly_dataset("ch4", n_hours=24, with_attributes=True)
        result = resample_obs_surface(ds, species="ch4", average="4h")

        assert "mf" in result.data_vars
        assert "ch4" not in result.data_vars


# ---------------------------------------------------------------------------
# Tests — without attributes (raw data, no pipeline)
# ---------------------------------------------------------------------------

class TestResampleWithoutAttributes:
    """Resampling when the species variable has NO long_name / units.

    This is the scenario that originally raised a ``KeyError``.
    """

    def test_average_without_long_name(self):
        """Resampling should succeed even when ``long_name`` is absent."""
        ds = _make_hourly_dataset("ch4", n_hours=24, with_attributes=False)
        result = resample_obs_surface(ds, species="ch4", average="4h")

        assert result.attrs["averaged_period"] == 14400.0
        assert result.attrs["averaged_period_str"] == "4h"

    def test_average_without_units(self):
        """Resampling should succeed even when ``units`` is absent."""
        ds = _make_hourly_dataset("ch4", n_hours=24, with_attributes=False)
        result = resample_obs_surface(ds, species="ch4", average="4h")

        assert result.attrs["averaged_period"] == 14400.0

    def test_average_without_long_name_and_units(self):
        """Resampling should succeed when both attrs are absent."""
        ds = _make_hourly_dataset("ch4", n_hours=24, with_attributes=False)
        result = resample_obs_surface(ds, species="ch4", average="4h")

        assert result.attrs["averaged_period_str"] == "4h"
        assert result.attrs["averaged_period"] == 14400.0

    def test_variability_no_long_name_attr(self):
        """When long_name is missing, variability should still not have it."""
        ds = _make_hourly_dataset("ch4", n_hours=24, with_attributes=False)
        result = resample_obs_surface(ds, species="ch4", average="4h")

        assert "long_name" not in result["mf_variability"].attrs

    def test_variability_no_units_attr(self):
        """When units is missing, variability should still not have it."""
        ds = _make_hourly_dataset("ch4", n_hours=24, with_attributes=False)
        result = resample_obs_surface(ds, species="ch4", average="4h")

        assert "units" not in result["mf_variability"].attrs


# ---------------------------------------------------------------------------
# Tests — no averaging
# ---------------------------------------------------------------------------

class TestNoAverage:
    """When *average* is None, only renaming should be applied."""

    def test_no_resample(self):
        ds = _make_hourly_dataset("ch4", n_hours=12)
        result = resample_obs_surface(ds, species="ch4", average=None)

        assert "mf" in result.data_vars
        assert len(result.time) == 12
        assert "averaged_period" not in result.attrs
