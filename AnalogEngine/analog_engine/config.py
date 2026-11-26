"""Paths and settings shared by every pipeline step.

Paths are absolute and built from this file's location, so they work from any working folder
(relative ../data paths broke once when a notebook's folder disappeared).

ANALOG_DATA (environment variable) moves the data folder, e.g. to share one data/raw between git
worktrees or keep the data on another disk.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT: Path = Path(__file__).resolve().parents[1]  # AnalogEngine/
DATA: Path = Path(os.environ.get("ANALOG_DATA") or ROOT / "data").resolve()
RAW: Path = DATA / "raw"
PROCESSED: Path = DATA / "processed"
CACHE: Path = PROCESSED / "cache"  # per-layer scratch folders for transform scripts
FRONT: Path = ROOT / "public" / "data"

RECIPES: Path = ROOT / "recipes"
DEFAULT_RECIPE: Path = RECIPES / "default.yaml"
TRANSFORMS: Path = ROOT / "transforms"  # user transform scripts a recipe can name

CELL_SIZE: float = 0.5  # Earth grid of the frontend export (phase 4: read from the run's metadata)
ETOPO_KIND: str = "surface"  # "surface" or "bed"; download and planets use this (Earth: the recipe)
POLAR_LAT: float = 75  # |lat| above this = wedge-shaped cells, lower confidence


def ensure_dirs() -> None:
    for d in (RAW, PROCESSED, FRONT):
        d.mkdir(parents=True, exist_ok=True)
