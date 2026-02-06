"""
Utility helpers shared across the package.

Provides ``format_inlet`` (inlet / height string normalisation),
``load_json`` (simple JSON-to-dict loader) and ``get_site_info``
(site metadata dictionary loader).

These mirror the corresponding utilities in the upstream OpenGHG
project (``openghg.util``).
"""

import json
from pathlib import Path
from typing import Any, Dict, Optional, Union


def load_json(path: Union[str, Path]) -> Dict:
    """Return a dictionary deserialised from a JSON file.

    Args:
        path: Path to the JSON file.
    Returns:
        dict
    """
    with open(path, "r") as f:
        data: Dict[str, Any] = json.load(f)
    return data


def get_site_info(site_filepath: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Extract data from a site-info JSON file as a dictionary.

    In the upstream OpenGHG project this loads the ``site_info.json``
    bundled with the ``openghg_defs`` package.  Here we accept an
    explicit file path.

    Args:
        site_filepath: Path to the site-info JSON file.
    Returns:
        dict: Data from the site-info JSON file, or an empty dict if
        no path is given.
    """
    if site_filepath is None:
        return {}
    return load_json(path=site_filepath)


def format_inlet(
    inlet: Optional[Union[str, float, int]],
    units: str = "m",
    key_name: Optional[str] = None,
    special_keywords: Optional[list] = None,
) -> Optional[str]:
    """Normalise an inlet / height value to a standard string form.

    Rules
    -----
    * ``None`` is returned unchanged.
    * Special keywords (default: ``"multiple"``, ``"column"``) are
      returned unchanged.
    * Pure numeric strings are formatted with the unit suffix
      (e.g. ``"10"`` → ``"10m"``).  Floats are rounded to one
      decimal place.
    * If *key_name* ends with the unit (e.g. ``"inlet_magl"``),
      the unit is *omitted* from the value.
    * Existing unit suffixes like ``"magl"`` or ``"masl"`` are
      normalised to the base unit (``"m"``).

    This mirrors ``openghg.util.format_inlet``.
    """
    if inlet is None:
        return None

    inlet = str(inlet)

    if special_keywords is None:
        special_keywords = ["multiple", "column"]

    if inlet in special_keywords:
        return inlet

    if units == "m":
        unit_options = ["m", "magl", "masl"]
    else:
        unit_options = [units]

    # Decide whether the unit suffix is needed in the output.
    unit_needed = True
    if key_name is not None:
        for value in unit_options:
            if key_name.split("_")[-1] == value:
                unit_needed = False

    # If the inlet string is purely numeric, format it.
    try:
        inlet_float = float(inlet)
    except ValueError:
        pass
    else:
        if inlet_float.is_integer():
            if unit_needed:
                inlet = f"{inlet_float:.0f}{units}"
            else:
                inlet = f"{inlet_float:.0f}"
        else:
            if unit_needed:
                inlet = f"{inlet_float:.1f}{units}"
            else:
                inlet = f"{inlet_float:.1f}"
        return str(inlet)

    # Non-numeric: strip known unit suffixes and re-add.
    for value in unit_options:
        if inlet.endswith(value):
            if unit_needed:
                inlet = inlet.replace(value, units)
            else:
                inlet = inlet.rstrip(value)
            break

    return str(inlet)
