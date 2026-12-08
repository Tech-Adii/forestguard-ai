"""Named regions of interest and documented case studies for user-selected analysis."""

from datetime import date

from .schemas import Area, CaseStudy


def rectangle(west, south, east, north):
    return {"type": "Polygon", "coordinates": [[
        [west, south], [east, south], [east, north], [west, north], [west, south],
    ]]}


AREAS = [
    Area(id="sirsi", name="Sirsi Forest", region="Uttara Kannada", geometry=rectangle(74.82, 14.57, 74.96, 14.7),
         description="User-selectable analysis extent near Sirsi in the central Western Ghats."),
    Area(id="sharavathi", name="Sharavathi Valley", region="Shivamogga", geometry=rectangle(74.96, 14.04, 75.10, 14.15),
         description="User-selectable analysis extent near the Sharavathi Valley wildlife sanctuary."),
    Area(id="brahmagiri", name="Brahmagiri Hills", region="Kodagu", geometry=rectangle(75.77, 12.02, 75.88, 12.12),
         description="User-selectable analysis extent in the southern Karnataka Western Ghats."),
    Area(id="yellapur", name="Yellapur Forest", region="Uttara Kannada", geometry=rectangle(74.66, 14.92, 74.76, 15.01),
         description="User-selectable analysis extent near Yellapur."),
    Area(id="bandipur", name="Bandipur Tiger Reserve", region="Chamarajanagar", geometry=rectangle(76.44, 11.63, 76.68, 11.78),
         description="Dry deciduous tiger reserve and fire-sensitive corridor in southern Karnataka."),
    Area(id="nagarhole", name="Nagarhole National Park", region="Kodagu & Mysuru", geometry=rectangle(76.05, 11.93, 76.22, 12.10),
         description="Biodiversity hotspot in the Nilgiri Biosphere Reserve linking Kodagu and Wayanad."),
    Area(id="kudremukh", name="Kudremukh National Park", region="Chikkamagaluru", geometry=rectangle(75.18, 13.12, 75.34, 13.28),
         description="High-rainfall shola-grassland and evergreen watershed headwater zone."),
    Area(id="kali", name="Kali Tiger Reserve", region="Uttara Kannada", geometry=rectangle(74.40, 15.05, 74.60, 15.22),
         description="Dandeli-Anshi forest corridor protecting riverine evergreen and moist deciduous habitats."),
]

MAUI = Area(id="lahaina-2023", name="Lahaina wildfire · August 2023", region="Maui, Hawaiʻi",
            geometry=rectangle(-156.69, 20.86, -156.64, 20.912),
            description="A study extent in western Maui. NASA Acres documented Sentinel-2 views before and after the August 2023 wildfires.")

GUACAMAYO = CaseStudy(
    area=Area(id="guacamayo-2021-2024", name="Guacamayo forest change", region="Madre de Dios, Peru",
              geometry=rectangle(-70.08, -12.935, -69.947, -12.806),
              description="Compare two July acquisitions near a documented deforestation front in the Peruvian Amazon."),
    baseline_date=date(2021, 7, 23),
    comparison_date=date(2024, 7, 22),
    reference_url="https://www.maaproject.org/tag/maap-208/",
    archived_report_id="guacamayo-2021-2024",
)

CASE_STUDIES = [
    GUACAMAYO,
    CaseStudy(area=MAUI, baseline_date=date(2023, 8, 3), comparison_date=date(2023, 8, 13),
              reference_url="https://nasaacres.github.io/maui-wildfires"),
    CaseStudy(area=Area(id="bandipur-2019", name="Bandipur fire season · Feb–Mar 2019", region="Chamarajanagar",
                        geometry=rectangle(76.49, 11.65, 76.62, 11.76),
                        description="Documented dry-season wildfire episode along the Bandipur Tiger Reserve slope."),
              baseline_date=date(2019, 2, 10), comparison_date=date(2019, 3, 10),
              reference_url="https://earthobservatory.nasa.gov/images/144616/fires-in-bandipur-national-park"),
    CaseStudy(area=Area(id="sirsi-recovery-2023", name="Sirsi seasonal greening · Mar–Nov 2023", region="Uttara Kannada",
                        geometry=rectangle(74.84, 14.59, 74.93, 14.68),
                        description="Dry-season to post-monsoon vegetation moisture and canopy recovery check."),
              baseline_date=date(2023, 3, 15), comparison_date=date(2023, 11, 20),
              reference_url="https://dataspace.copernicus.eu/explore-data/data-collections/sentinel-data/sentinel-2"),
]

