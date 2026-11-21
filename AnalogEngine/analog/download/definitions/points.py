"""Volcanoes, craters and caves: where these things are."""
from ..dataset import Dataset, File, Query
from ..queries import earth_craters, mars_craters, moon_pits, volcanoes
from .urls import USGS_CATALOG


NAME = "Volcanoes, craters and caves"
DATASETS = [
    Dataset(id="volcanoes", body="earth", name="Holocene volcanoes", source="Smithsonian Global Volcanism Program", page="https://volcano.si.edu/", about="Cave exploration: distance to basaltic volcanoes", mb=2, files=Query(volcanoes, "holocene_volcanoes.csv"), recommended=True, folder="gvp"),
    Dataset(id="earth_craters", body="earth", name="Impact structures on Earth", source="Wikidata", page="https://www.wikidata.org/wiki/Q55818", about="Craters: distance to impact structures", mb=0.1, files=Query(earth_craters, "wikidata_impact_craters.csv"), recommended=True, folder="craters"),
    Dataset(id="moon_craters", body="moon", name="Robbins 2018 lunar crater database (1 km and larger)", source="USGS Astrogeology", page=USGS_CATALOG + "moon_crater_database_v1_robbins", about="Crater positions and diameters", mb=96, files=File("https://astrogeology.usgs.gov/ckan/dataset/f89f5478-b69a-486c-b9b5-30d7b0c5ad2b/resource/c4f25cc2-4f8a-4207-a845-5e176da3ac5a/download/lunar_crater_database_robbins_2018", name="lunar_crater_database_robbins_2018.zip", unzip=True)),
    Dataset(id="moon_pits", body="moon", name="LROC Lunar Pit Atlas", source="LROC (ASU)", page="https://lroc.im-ldi.com/atlases/pits", about="Pits that may open into lava tubes, with positions and sizes", mb=0.1, files=Query(moon_pits, "lroc_pit_atlas.csv")),
    Dataset(id="mars_craters", body="mars", name="Robbins and Hynek 2012 Mars crater database (1 km and larger)", source="USGS Astrogeology", page="https://astrogeology.usgs.gov/pygeoapi/collections/mars/robbinsv1?f=html", about="Positions and diameters of 384,343 craters", mb=180, files=Query(mars_craters, "robbins_2012_mars_craters.csv")),
    Dataset(id="mars_caves", body="mars", name="Mars Global Cave Candidate Catalog", source="USGS Astrogeology", page=USGS_CATALOG + "mars_global_cave_candidate_catalog_v1_cushing", about="Over 1,000 possible cave entrances", mb=1.8, files=File("https://astrogeology.usgs.gov/ckan/dataset/c2960f77-ee20-4cc6-ac85-abbecc0fc7f6/resource/ccd54fb2-9a50-46bf-8971-80c241bb2f40/download/mars_cave_catalog.zip", unzip=True)),
]
