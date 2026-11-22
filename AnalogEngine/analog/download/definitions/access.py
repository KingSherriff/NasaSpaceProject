"""Access and people: how far a place is from cities, roads and airports, how many people live there, how dark it is at night, and whether it is protected. Earth only: what decides whether a field campaign can go somewhere."""
from datetime import date
from ..dataset import Dataset, File, Figshare, Earthdata

TRAVEL_TIME = "https://figshare.com/articles/dataset/Travel_time_to_cities_and_ports_in_the_year_2015/7638134"
NATURAL_EARTH = "https://naciscdn.org/naturalearth/10m/cultural/"
GPW = "https://www.earthdata.nasa.gov/data/catalog/sedac-ciesin-sedac-gpwv4-popdens-r11-4.11"
BLACK_MARBLE = "https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VNP46A4"
WDPA_MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][date.today().month - 1] + str(date.today().year)       # Protected Planet publishes one file a month and keeps only the current one


NAME = "Access and people"
DATASETS = [
    Dataset(id="travel_time", body="earth", name="Travel time to the nearest city of 50,000 people or more (1 km, 2015)", source="Nelson et al. 2019", page=TRAVEL_TIME, about="How long it takes to get there over land", mb=421, files=Figshare(7638134, r"travel_time_to_cities_11\.tif|README\.txt", count=2)),
    Dataset(id="travel_time_all", body="earth", name="Travel time to cities of twelve size classes and ports of five (1 km, 2015)", source="Nelson et al. 2019", page=TRAVEL_TIME, about="Travel time to small towns, big cities and ports, each as its own map", mb=7350, files=Figshare(7638134, r"travel_time_to_(cities|ports)_\d+\.tif|README\.txt", count=18), folder="travel_time"),
    Dataset(id="population", body="earth", name="GPWv4 population density, 2020 (2.5 arc-min, about 5 km)", source="NASA SEDAC", page=GPW, about="People per square km: how isolated a place is", mb=22, files=Earthdata("gpw-v4-population-density-rev11_2020_2pt5_min_tif.zip", [dict(concept_id="C3540910651-ESDIS", granule_name="gpw-v4-population-density-rev11_2020_2pt5_min_tif.zip")], unzip=True)),
    Dataset(id="population_1km", body="earth", name="GPWv4 population density, 2020 (30 arc-sec, about 1 km)", source="NASA SEDAC", page=GPW, about="People per square km, at the finest grid published", mb=347, files=Earthdata("gpw-v4-population-density-rev11_2020_30_sec_tif.zip", [dict(concept_id="C3540910651-ESDIS", granule_name="gpw-v4-population-density-rev11_2020_30_sec_tif.zip")], unzip=True), folder="population"),
    Dataset(id="night_lights", body="earth", name="Black Marble night lights, 2022 (15 arc-sec, 540 tiles)", source="NASA LAADS DAAC", page=BLACK_MARBLE, about="Light at night: settlements, roads and industry, and how dark the sky is", mb=48305, files=Earthdata("VNP46A4.A2022001.*.h5", [dict(short_name="VNP46A4", version="2", granule_name="VNP46A4.A2022001.*")], count=540)),
    Dataset(id="roads", body="earth", name="Natural Earth roads (1:10 million)", source="Natural Earth", page="https://www.naturalearthdata.com/downloads/10m-cultural-vectors/roads/", about="Distance to the nearest major road", mb=9.1, files=File(NATURAL_EARTH + "ne_10m_roads.zip", unzip=True)),
    Dataset(id="airports", body="earth", name="Natural Earth airports (1:10 million)", source="Natural Earth", page="https://www.naturalearthdata.com/downloads/10m-cultural-vectors/airports/", about="Distance to the nearest airport", mb=0.3, files=File(NATURAL_EARTH + "ne_10m_airports.zip", unzip=True)),
    Dataset(id="protected_areas", body="earth", name="World Database on Protected Areas (this month's release)", source="UNEP-WCMC and IUCN", page="https://www.protectedplanet.net/en/thematic-areas/wdpa", about="Parks and reserves, where work needs a permit. Not for commercial use without permission; 2 GB, larger unzipped", mb=2002, files=File(f"https://d1gam3xoknrgr2.cloudfront.net/current/WDPA_{WDPA_MONTH}_Public.zip", name="WDPA_Public.zip", unzip=True)),
]
