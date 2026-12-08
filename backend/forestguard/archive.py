"""A reproducible, public Sentinel-2 case that can be run offline."""

from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
from shapely.geometry import shape

from .analysis import build_result
from .earth_search import SOURCE
from .geometry import make_grid
from .raster import Frame
from .schemas import AnalysisRequest, AnalysisResult, Scene
from .study_areas import GUACAMAYO

ARCHIVE_FILE = Path(__file__).resolve().parent / "data" / "guacamayo.npz"


def case_request():
    case = GUACAMAYO
    return AnalysisRequest(title=case.area.name, region=case.area.region, geometry=case.area.geometry,
                           baseline_date=case.baseline_date, comparison_date=case.comparison_date)


@lru_cache(maxsize=1)
def guacamayo_report():
    request = case_request()
    grid = make_grid(shape(request.geometry.model_dump()), 10, 512)
    with np.load(ARCHIVE_FILE, allow_pickle=False) as data:
        frames = [
            Frame(data[f"{period}_ndvi"], data[f"{period}_valid"],
                  Scene.model_validate_json(data[f"{period}_scene"].item()),
                  nbr=data[f"{period}_nbr"], ndmi=data[f"{period}_ndmi"], scl=data[f"{period}_scl"],
                  rgb=data.get(f"{period}_rgb"))
            for period in ("before", "after")
        ]
        payload = build_result(
            request, grid, *frames, data["classes"], None, SOURCE,
            "Archived observations. ForestGuard reruns the detection from bundled Sentinel-2 spectral indices and ESA WorldCover pixels.",
            mode="archive",
        )
    return AnalysisResult.model_validate({
        **payload, "id": GUACAMAYO.archived_report_id, "case_reference_url": GUACAMAYO.reference_url,
        "created_at": datetime(2026, 12, 8, tzinfo=timezone.utc),
    })
