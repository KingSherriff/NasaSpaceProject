"""The datasets that can be downloaded, one file per group (kind of data), each a list of Dataset entries in the standard of dataset.py. The app's Data page shows the groups as sections, in the order of GROUPS. Recommended = what the engine uses today.

Where a dataset is large, the default entry is a sensible sample (one year, one Mars year, topsoil only, ...) and an entry next to it, usually ending in _all, downloads the whole thing into the same folder.

Adding a dataset: one Dataset(...) line in its group. A new kind of data gets a new group file, added to GROUPS.
"""
from . import elevation, imagery, climate, light, land_cover, surface, radar, composition, water, geology, interior, points, access


GROUPS = {group.NAME: group.DATASETS for group in [elevation, imagery, climate, light, land_cover, surface, radar, composition, water, geology, interior, points, access]}
DATASETS = {dataset.id: dataset for datasets in GROUPS.values() for dataset in datasets}
