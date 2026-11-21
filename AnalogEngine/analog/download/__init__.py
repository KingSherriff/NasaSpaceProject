"""Raw data downloads for every body. The datasets themselves are definitions (definitions/, one file per kind of data); the rest is how they are fetched:

    dataset.py       the standard every definition is written in (Dataset and the ways its files are fetched)
    queries.py       files built from web service queries
    downloads.py     running downloads, and the command line
    download_ui.py   the download page
"""
from .definitions import GROUPS, DATASETS
