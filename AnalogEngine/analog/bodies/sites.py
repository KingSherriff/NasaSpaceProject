"""Named places on each body, from a curated CSV file (the engine's data/sites.csv), one site per row: which places a body has and which of its cells they fall in. Add a site by adding a row, remove it by deleting the row, hide it by setting shown to no.

Columns:
    body     body id
    name     unique within its body
    lat      degrees north
    lon      degrees east; 0 to 360 is fine
    uses     what the site is for, separated by ";": screening (checks the filters), an application id such as cave (checks that application), reference (a place on another body to find matches for on Earth)
    shown    yes or no; hidden sites are left out unless asked for
    source   where the position comes from
    note     anything else
"""
import pandas as pd
from . import BODIES


COLUMNS = ["body", "name", "lat", "lon", "uses", "shown", "source", "note"]


def load(path, body_id, hidden=False):
    """The sites of a body in the file at path, with their cell_id on the body's grid and uses as a list. Hidden sites only if hidden is set."""
    sites = pd.read_csv(path, dtype=str, keep_default_na=False)
    if missing := [column for column in COLUMNS if column not in sites]:
        raise ValueError(f"{path.name} has no column {', '.join(missing)}")
    if unknown := sorted(set(sites.body) - set(BODIES)):
        raise ValueError(f"{path.name} has sites on unknown bodies {', '.join(unknown)}")
    body, sites = BODIES[body_id], sites[sites.body == body_id].copy()
    if repeated := sorted(set(sites.name[sites.name.duplicated()])):
        raise ValueError(f"{path.name} has more than one {body.name} site called {', '.join(repeated)}")
    sites["lat"], sites["lon"] = pd.to_numeric(sites.lat, errors="coerce"), pd.to_numeric(sites.lon, errors="coerce")
    if wrong := list(sites.name[sites.lat.isna() | sites.lon.isna() | (sites.lat.abs() > 90)]):
        raise ValueError(f"{path.name} has no valid position for {', '.join(wrong)}")
    sites["lon"] = body.coordinates.east_lon(sites.lon)
    sites["uses"] = [[use.strip() for use in uses.split(";") if use.strip()] for uses in sites.uses]
    sites["shown"] = sites.shown.str.strip().str.lower() != "no"
    sites["cell_id"] = body.grid.cell_id(sites.lat, sites.lon)
    return (sites if hidden else sites[sites.shown]).reset_index(drop=True)


def used_for(path, body_id, use):
    """The shown sites of a body in the file at path that are used for use."""
    sites = load(path, body_id)
    return sites[[use in uses for uses in sites.uses]].reset_index(drop=True)
