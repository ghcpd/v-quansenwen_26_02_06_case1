"""
Attribute assignment for observation datasets.

Provides ``get_attributes`` which assigns CF-compliant attributes to
an xarray Dataset, including setting ``long_name`` and ``units`` on
individual **variables** (not at the dataset level).

This mirrors the attribute-assignment logic in the upstream OpenGHG
project (``openghg.standardise.meta._attributes.get_attributes``).
The key detail is that ``long_name`` is assigned at the *variable*
level (``ds[key].attrs["long_name"]``) and is **never** set as a
dataset-level attribute by this function.
"""

import logging
from typing import Any, Dict, List, Optional, cast

from xarray import Dataset

logger = logging.getLogger("openghg.standardise")

# Simplified unit interpretation tables (subset of the real ones)
_UNIT_INTERPRET = {
    "ppb": "1e-9",
    "ppm": "1e-6",
    "ppt": "1e-12",
    "else": "unknown",
}

_UNIT_MOL_FRACTION = {"ppb", "ppm", "ppt", "1e-9", "1e-6", "1e-12"}


def get_attributes(
    ds: Dataset,
    species: str,
    site: Optional[str] = None,
    network: Optional[str] = None,
    units: Optional[str] = None,
    scale: Optional[str] = None,
    global_attributes: Optional[Dict[str, str]] = None,
    sampling_period: Optional[str] = None,
    site_info: Optional[Dict[str, Any]] = None,
) -> Dataset:
    """Assign CF-1.8 compliant attributes to a surface-observation Dataset.

    This function is a simplified version of the upstream
    ``openghg.standardise.meta.get_attributes``.  It:

    1. Renames variables to lower-case with underscores.
    2. Sets ``long_name`` on each variable that matches the species
       label (e.g. ``mole_fraction_of_ch4_in_air``).
    3. Sets ``units`` on variables that need them.
    4. Writes site-level global attributes (latitude, longitude,
       ``station_long_name``) from *site_info* if available.

    **Important**: ``long_name`` is set at the *variable* level only.
    It is **not** set at the dataset level.

    Parameters
    ----------
    ds
        Dataset with at least one variable containing *species* in its
        name and a ``time`` coordinate.
    species
        Species name (e.g. ``"ch4"``).
    site
        Three-letter site code.
    network
        Network name.
    units
        Unit string for the species (e.g. ``"ppb"``).
    scale
        Calibration scale.
    global_attributes
        Additional global attributes to merge in.
    sampling_period
        Sampling period in seconds (as a string).
    site_info
        Site-info dictionary keyed by upper-case site code.

    Returns
    -------
    Dataset
        The input dataset with attributes assigned.
    """
    # ---- lowercase variable names (CF convention) ----------------------
    variable_names = cast(Dict[str, Any], ds.variables)
    to_underscores = {var: var.lower().replace(" ", "_") for var in variable_names}
    to_underscores.pop("time", None)
    ds = ds.rename(to_underscores)  # type: ignore

    species_lower = species.lower().replace(" ", "_")

    variable_names = cast(Dict[str, Any], ds.variables)
    matched_keys = [var for var in variable_names if species_lower in var]

    if not matched_keys:
        raise NameError(f"Cannot find species {species_lower} in Dataset variables")

    # ---- build the long-name prefix -----------------------------------
    if units is not None and units in _UNIT_MOL_FRACTION:
        sp_long = f"mole_fraction_of_{species_lower}_in_air"
    else:
        sp_long = species_lower

    # Words that trigger unit assignment
    match_words = ["variability", "repeatability", "stdev", "count"]

    for key in list(variable_names):
        key_lc = key.lower()
        if species_lower in key_lc:
            # ---- long_name (VARIABLE level, never dataset level) -------
            ds[key].attrs["long_name"] = key_lc.replace(species_lower, sp_long)

            # ---- units ------------------------------------------------
            if key_lc == species_lower or any(w in key_lc for w in match_words):
                if units is not None:
                    if units in _UNIT_INTERPRET:
                        ds[key].attrs["units"] = _UNIT_INTERPRET[units]
                    else:
                        ds[key].attrs["units"] = units
                else:
                    ds[key].attrs["units"] = _UNIT_INTERPRET["else"]

    # ---- global attributes --------------------------------------------
    default_globals: Dict[str, str] = {
        "Conventions": "CF-1.8",
        "species": species_lower,
    }

    if scale is not None:
        default_globals["calibration_scale"] = scale
    else:
        default_globals["calibration_scale"] = "unknown"

    if sampling_period is not None:
        default_globals["sampling_period"] = str(sampling_period)

    if global_attributes is not None:
        default_globals.update(global_attributes)

    ds.attrs.update(default_globals)

    # ---- site attributes (from site_info) -----------------------------
    if site is not None and site_info is not None:
        site_upper = site.upper()
        net = network.upper() if network else None

        if site_upper in site_info:
            site_entry = site_info[site_upper]
            if net is None:
                net = next(iter(site_entry), None)
            if net and net in site_entry:
                attr_map = {
                    "longitude": "station_longitude",
                    "latitude": "station_latitude",
                    "long_name": "station_long_name",
                    "height_station_masl": "station_height_masl",
                }
                for src, dst in attr_map.items():
                    if src in site_entry[net]:
                        ds.attrs[dst] = site_entry[net][src]

    return ds
