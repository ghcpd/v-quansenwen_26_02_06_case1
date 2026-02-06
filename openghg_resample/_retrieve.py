"""
ICOS station metadata population utilities.

Provides ``populate_station_metadata`` which mirrors the metadata
population logic used by OpenGHG's ``_retrieve_remote`` function when
fetching data from the ICOS Carbon Portal.  It populates geographic
metadata and, critically, the ``station_long_name`` field by looking
it up in a site-info dictionary.

In the upstream project, ``_retrieve_remote`` (in
``openghg.retrieve.icos._retrieve``) loads the site-info JSON via
``openghg.util.load_json`` and the ``openghg_defs`` package's
``site_info_file`` path.  The ``format_inlet`` utility from
``openghg.util`` normalises altitude strings.
"""

from typing import Any, Dict, Optional
import logging

from openghg_resample._util import format_inlet

logger = logging.getLogger("openghg.retrieve")


def populate_station_metadata(
    metadata: Dict[str, Any],
    station_data: Dict[str, Any],
    site: str,
    site_info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Populate station geographic and identification metadata.

    This mirrors the metadata-population block inside OpenGHG's
    ``_retrieve_remote`` function for ICOS data.  It fills in
    ``station_latitude``, ``station_longitude``, ``station_altitude``
    and ``station_long_name``.

    In the upstream code, ``station_altitude`` is normalised via
    ``format_inlet(loc_data["alt"], key_name="station_altitude")``.

    Parameters
    ----------
    metadata
        Mutable dict that will be updated in-place *and* returned.
    station_data
        Station information dict (as returned by ICOS ``acq["station"]``).
        Must contain a ``"location"`` sub-dict with keys ``lat``, ``lon``,
        ``alt`` and ``label``.
    site
        Site code, e.g. ``"MHD"``.
    site_info
        Optional pre-loaded site-info dictionary keyed by upper-case
        site code.  When provided the function tries to read
        ``site_info[SITE]["ICOS"]["long_name"]``; on ``KeyError`` it
        falls back to ``station_data["location"]["label"]``.

    Returns
    -------
    dict
        The same *metadata* dict, updated with station fields.
    """
    loc_data = station_data["location"]

    metadata["station_latitude"] = str(loc_data["lat"])
    metadata["station_longitude"] = str(loc_data["lon"])
    metadata["station_altitude"] = format_inlet(loc_data["alt"], key_name="station_altitude")

    # Populate station_long_name from site_info or fall back to label
    if site_info is not None and site.upper() in site_info:
        try:
            metadata["station_long_name"] = site_info[site.upper()]["ICOS"]["long_name"]
        except (KeyError, TypeError):
            # Fall back to label if the expected path doesn't exist
            metadata["station_long_name"] = loc_data["label"]
    else:
        # Fall back to label if no site_info is provided or site not found
        metadata["station_long_name"] = loc_data["label"]

    return metadata
