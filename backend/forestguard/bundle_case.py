"""Refresh the pinned Guacamayo teaching dataset from the upstream providers."""

import numpy as np
from shapely.geometry import shape

from .archive import ARCHIVE_FILE, case_request
from .earth_search import EarthSearch
from .geometry import make_grid
from .worldcover import read_classes


def main():
    request = case_request()
    grid = make_grid(shape(request.geometry.model_dump()), 10, 512)
    before, after = EarthSearch().pair(grid, request.baseline_date, request.comparison_date)
    expected_ids = ("S2A_19LCF_20210723_0_L2A", "S2B_19LCF_20240722_0_L2A")
    if (before.scene.id, after.scene.id) != expected_ids:
        raise RuntimeError("The catalog did not return the two pinned Sentinel-2 acquisitions.")

    data = {"classes": read_classes(grid)}
    for period, frame in (("before", before), ("after", after)):
        data[f"{period}_scene"] = frame.scene.model_dump_json()
        data[f"{period}_valid"] = frame.valid
        data[f"{period}_scl"] = np.nan_to_num(frame.scl).astype(np.uint8)
        data[f"{period}_ndvi"] = frame.ndvi
        for layer in ("nbr", "ndmi"):
            data[f"{period}_{layer}"] = getattr(frame, layer).astype(np.float32)
        if frame.rgb is None:
            raise RuntimeError(f"True-color bands are unavailable for {frame.scene.id}.")
        data[f"{period}_rgb"] = frame.rgb

    ARCHIVE_FILE.parent.mkdir(exist_ok=True)
    temporary = ARCHIVE_FILE.with_suffix(".tmp.npz")
    np.savez_compressed(temporary, **data)
    temporary.replace(ARCHIVE_FILE)
    print(f"Bundled {before.scene.id} and {after.scene.id} in {ARCHIVE_FILE.name}.")


if __name__ == "__main__":
    main()
