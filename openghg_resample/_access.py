"""
Surface observation resampling utilities.

Provides the ``resample_obs_surface`` function that resamples an
xarray Dataset of surface observation data to a coarser time
resolution, computes variability, and renames standard variables.

In the upstream OpenGHG project this lives in
``openghg.retrieve._access.get_obs_surface_local``.  The data
reaching this function has already been through the attribute
assignment pipeline (``get_attributes``), which sets ``long_name``
at the **variable** level only — *not* at the dataset level.
"""

from typing import Dict, List, Optional

import numpy as np
import xarray as xr
from pandas import Timedelta


def resample_obs_surface(
    data: xr.Dataset,
    species: str,
    average: Optional[str] = None,
    keep_missing: bool = False,
) -> xr.Dataset:
    """Resample surface observation data to a coarser time resolution.

    Parameters
    ----------
    data
        Dataset with at least one variable named *species* and a ``time``
        coordinate.  The species variable is expected to carry
        ``long_name`` and ``units`` in its ``.attrs`` (set by the
        attribute assignment pipeline in ``_attributes.get_attributes``).
    species
        Name of the target species variable (e.g. ``"ch4"``).
    average
        Averaging period, e.g. ``"4H"`` or ``"30min"``.  When *None* the
        data is returned without resampling (only renaming is applied).
    keep_missing
        If *False* (default), NaN rows introduced by resampling are
        dropped.

    Returns
    -------
    xr.Dataset
        The (optionally resampled and) renamed dataset.
    """
    if average is not None:
        # First do a mean resample on all variables
        ds_resampled = data.resample(time=average).mean(skipna=False, keep_attrs=True)
        # keep_attrs doesn't seem to work for some reason, so manually copy
        ds_resampled.attrs = data.attrs.copy()

        average_in_seconds = Timedelta(average).total_seconds()
        ds_resampled.attrs["averaged_period"] = average_in_seconds
        ds_resampled.attrs["averaged_period_str"] = average

        # For some variables, need a different type of resampling
        data_variables: List[str] = [str(v) for v in data.variables]

        for var in data_variables:
            if "repeatability" in var:
                ds_resampled[var] = (
                    np.sqrt((data[var] ** 2).resample(time=average).sum())
                    / data[var].resample(time=average).count()
                )

            # Copy over some attributes
            if "long_name" in data[var].attrs:
                ds_resampled[var].attrs["long_name"] = data[var].attrs["long_name"]

            if "units" in data[var].attrs:
                ds_resampled[var].attrs["units"] = data[var].attrs["units"]

        # Create a new variability variable, containing the standard deviation within the resampling period
        ds_resampled[f"{species}_variability"] = (
            data[species].resample(time=average).std(skipna=False, keep_attrs=True)
        )

        # If there are any periods where only one measurement was resampled, just use the median variability
        ds_resampled[f"{species}_variability"][ds_resampled[f"{species}_variability"] == 0.0] = ds_resampled[
            f"{species}_variability"
        ].median()

        # Create attributes for variability variable
        # Use the species variable's attributes (variable-level) when present.
        # Do not assume dataset-level attributes exist.
        sp_long = data[species].attrs.get("long_name") if species in data else None
        if sp_long is not None:
            ds_resampled[f"{species}_variability"].attrs["long_name"] = f"{sp_long}_variability"

        sp_units = data[species].attrs.get("units") if species in data else None
        if sp_units is not None:
            ds_resampled[f"{species}_variability"].attrs["units"] = sp_units

        # Resampling may introduce NaNs, so remove, if not keep_missing
        if keep_missing is False:
            ds_resampled = ds_resampled.dropna(dim="time")

        data = ds_resampled

    # Rename variables
    rename: Dict[str, str] = {}

    data_variables = [str(v) for v in data.variables]
    for var in data_variables:
        if var.lower() == species.lower():
            rename[var] = "mf"
        if "repeatability" in var:
            rename[var] = "mf_repeatability"
        if "variability" in var:
            rename[var] = "mf_variability"
        if "number_of_observations" in var:
            rename[var] = "mf_number_of_observations"
        if "status_flag" in var:
            rename[var] = "status_flag"
        if "integration_flag" in var:
            rename[var] = "integration_flag"

    data = data.rename_vars(rename)  # type: ignore

    data.attrs["species"] = species

    return data
