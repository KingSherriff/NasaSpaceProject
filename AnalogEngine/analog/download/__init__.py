"""Raw data downloads for every body. The datasets themselves are definitions (definitions/, one file per kind of data); the rest is how they are fetched:

    dataset.py       the standard every definition is written in (Dataset and the ways its files are fetched)
    queries.py       files built from web service queries
    downloads.py     running downloads, and the command line

The page for picking datasets is the app's Data page, which reaches downloads.py through the engine's server (analog.engine.serve).
"""
from .definitions import GROUPS, DATASETS
