# OpenGHG Resample

A lightweight library for resampling surface observation datasets to
coarser time resolutions and populating station metadata.

The package provides four modules:

- **`_access`** (`resample_obs_surface`) – Resamples an xarray `Dataset`
  of hourly (or other resolution) atmospheric species data to a coarser
  time resolution (e.g. `"4h"`), computing time-averaged values,
  variability (standard deviation), and repeatability (RMS).  Output
  variables are renamed to a standard convention (`mf`, `mf_variability`,
  etc.).

- **`_retrieve`** (`populate_station_metadata`) – Populates geographic
  and identification metadata for an observation station.  It resolves
  the station's `long_name` from a site-info dictionary, falling back to
  the station location label when the lookup is unavailable.

- **`_attributes`** (`get_attributes`) – Assigns CF-1.8 compliant
  attributes to an xarray Dataset.  Sets `long_name` and `units` at the
  **variable** level only (not at dataset level), mirroring the upstream
  OpenGHG standardisation pipeline.

- **`_util`** (`load_json`, `get_site_info`, `format_inlet`) – Shared
  utility helpers for JSON loading, site metadata lookup, and
  inlet/height string normalisation.


## Installation

```bash
pip install -e ".[test]"
```

## Usage

```python
import xarray as xr
from openghg_resample import (
    resample_obs_surface,
    populate_station_metadata,
    get_attributes,
    load_json,
)

# Assign attributes to raw observation data
ds = xr.open_dataset("my_observations.nc")
ds = get_attributes(ds, species="ch4", units="ppb")

# Resample observation data
result = resample_obs_surface(ds, species="ch4", average="4h")

# Populate station metadata
metadata = {}
station_data = {"id": "MHD", "location": {"lat": 53.33, "lon": -9.9, "alt": 8.0, "label": "mhd"}}
site_info = {"MHD": {"ICOS": {"long_name": "Mace Head, Ireland"}}}
populate_station_metadata(metadata, station_data, site="MHD", site_info=site_info)
```

## Running tests

```bash
pytest
```
