"""Tests for openghg_resample ICOS station metadata population."""

import json
import os
import tempfile

import pytest

from openghg_resample import populate_station_metadata
from openghg_resample._util import load_json, format_inlet


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_station_data(label="WAO", alt=20.0):
    """Create a minimal station_data dict mimicking ICOS ``acq["station"]``."""
    return {
        "id": "WAO",
        "location": {
            "lat": 52.95,
            "lon": 1.12,
            "alt": alt,
            "label": label,
        },
    }


def _make_site_info(site_code="WAO", long_name="Weybourne Observatory, UK"):
    """Create a minimal site-info dict keyed by upper-case site code."""
    return {
        site_code: {
            "ICOS": {
                "long_name": long_name,
            }
        }
    }


# ---------------------------------------------------------------------------
# Tests — populate_station_metadata
# ---------------------------------------------------------------------------

class TestPopulateStationMetadata:
    """Tests for populate_station_metadata."""

    def test_basic_geographic_fields(self):
        """Latitude, longitude, altitude are always populated."""
        metadata: dict = {}
        station_data = _make_station_data()
        populate_station_metadata(metadata, station_data, site="WAO")

        assert metadata["station_latitude"] == "52.95"
        assert metadata["station_longitude"] == "1.12"
        # altitude is normalised via format_inlet with key_name="station_altitude".
        # Since "altitude" is not in the unit_options list ("m", "magl", "masl"),
        # the unit suffix "m" is included in the output.
        assert metadata["station_altitude"] == "20m"

    def test_station_long_name_from_site_info(self):
        """When site_info is provided and contains the site, use its long_name."""
        metadata: dict = {}
        station_data = _make_station_data(label="wao")
        site_info = _make_site_info("WAO", "Weybourne Observatory, UK")

        populate_station_metadata(metadata, station_data, site="WAO",
                                  site_info=site_info)

        assert metadata["station_long_name"] == "Weybourne Observatory, UK"

    def test_station_long_name_fallback_to_label(self):
        """When site_info does NOT contain the site, fall back to loc_data label."""
        metadata: dict = {}
        station_data = _make_station_data(label="wao")

        # site_info has no entry for WAO
        site_info = _make_site_info("MHD", "Mace Head, Ireland")
        populate_station_metadata(metadata, station_data, site="WAO",
                                  site_info=site_info)

        assert metadata["station_long_name"] == "wao"

    def test_station_long_name_no_site_info(self):
        """When no site_info is given at all, station_long_name should be populated."""
        metadata: dict = {}
        station_data = _make_station_data(label="wao")

        populate_station_metadata(metadata, station_data, site="WAO",
                                  site_info=None)

        assert metadata["station_long_name"] == "wao"


# ---------------------------------------------------------------------------
# Tests — load_json and integration
# ---------------------------------------------------------------------------

class TestLoadJsonAndPopulate:
    """Integration test: load site info from a JSON file, then populate."""

    def test_load_and_lookup(self):
        site_info_data = _make_site_info("MHD", "Mace Head, Ireland")
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(site_info_data, f)
            tmp_path = f.name

        try:
            loaded = load_json(tmp_path)

            metadata: dict = {}
            station_data = _make_station_data(label="mhd_label")
            populate_station_metadata(metadata, station_data, site="MHD",
                                      site_info=loaded)

            assert metadata["station_long_name"] == "Mace Head, Ireland"
        finally:
            os.unlink(tmp_path)

    def test_load_bundled_site_info(self):
        """Load the bundled data/site_info.json and check a known entry."""
        site_info_path = os.path.join(
            os.path.dirname(__file__), "..", "data", "site_info.json"
        )
        loaded = load_json(site_info_path)

        assert "WAO" in loaded
        assert loaded["WAO"]["ICOS"]["long_name"] == "Weybourne Observatory, UK"

        metadata: dict = {}
        station_data = _make_station_data(label="wao")
        populate_station_metadata(metadata, station_data, site="WAO",
                                  site_info=loaded)

        assert metadata["station_long_name"] == "Weybourne Observatory, UK"


# ---------------------------------------------------------------------------
# Tests — format_inlet (reference utility)
# ---------------------------------------------------------------------------

class TestFormatInlet:
    """Tests for format_inlet, the inlet-normalisation utility from _util.

    This utility is used by populate_station_metadata to normalise the
    station_altitude value, mirroring openghg.util.format_inlet.
    """

    def test_numeric_string_adds_unit(self):
        assert format_inlet("10") == "10m"

    def test_float_string_rounds(self):
        assert format_inlet("10.111") == "10.1m"

    def test_integer_float_no_decimals(self):
        assert format_inlet("20.0") == "20m"

    def test_existing_unit_kept(self):
        assert format_inlet("10m") == "10m"

    def test_magl_normalised(self):
        assert format_inlet("10magl") == "10m"

    def test_key_name_strips_unit(self):
        # When key_name ends with a unit derivative (e.g. "inlet_magl"),
        # the unit suffix is omitted from the output value.
        assert format_inlet("10m", key_name="inlet_m") == "10"

    def test_key_name_masl_strips_unit(self):
        assert format_inlet("20m", key_name="station_height_masl") == "20"

    def test_none_returns_none(self):
        assert format_inlet(None) is None

    def test_special_keyword_multiple(self):
        assert format_inlet("multiple") == "multiple"

    def test_numeric_float_input(self):
        """format_inlet should handle numeric (non-string) inputs."""
        assert format_inlet(20.0) == "20m"

    def test_numeric_int_input(self):
        assert format_inlet(10) == "10m"
