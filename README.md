# ForestGuard AI

ForestGuard AI compares two Sentinel-2 observations of a study boundary, screens for possible tree-cover loss, and reports affected hectares. Reviewers can inspect before-and-after imagery, examine the largest patches, record evidence, and export polygons for GIS work. The project supports forest monitoring under SDG 15 (especially target 15.2) and provides forest-change evidence relevant to SDG 13. [UN Goal 15](https://sdgs.un.org/goals/goal15) · [UN Goal 13](https://sdgs.un.org/goals/goal13)

## Start on Windows

Install 64-bit Python 3.12 or 3.13 and Node.js 22.12 or newer. Run the launcher from the project root.

~~~powershell
.\Start-ForestGuard.cmd -Setup
~~~

After setup, double-click `Start-ForestGuard.cmd` or run it without `-Setup`. It prints and opens the local site URL. The standard ports are 5173 and 8000. If another copy occupies them, the launcher selects a free pair. Leave the terminal open while using the site. Press Enter to stop services started by that launcher. Logs are in `.local-logs`.

From separate terminals, run these commands when the standard ports are available.

~~~powershell
.\.venv312\Scripts\python.exe -m uvicorn forestguard.main:app --app-dir backend --port 8000
npm --prefix frontend run dev
~~~

On macOS or Linux, create a virtual environment, install `backend/requirements-live.txt`, run Uvicorn with `--app-dir backend --port 8000`, and run `npm --prefix frontend ci` followed by `npm --prefix frontend run dev` in a second terminal.

For an in-place upgrade, keep your `.env`, `.venv312`, and `backend/forestguard.sqlite3`. The backend creates the patch-review table on startup. Existing live reports continue to open and export.

## Evaluator walkthrough

1. Open **Guacamayo case study** from the home page. This public comparison runs from bundled satellite data and works without registration or live raster services. The basemap is optional for the image overlays.
2. Check the actual acquisition IDs and dates. The baseline is 23 July 2021 and the comparison is 22 July 2024, both during July in Madre de Dios, Peru.
3. Read the default result. **811.45 ha** met the possible tree-cover loss rules across **195 patches**, or **6.37%** of observable baseline canopy in the selected area. The clear overlap covers **87.30%** of the entire raster study footprint and **96.35%** of the reference tree cover.
4. Switch among **Loss highlight**, **Natural color**, and **NDVI greenness**. Use **Swipe slider** or **Side-by-side**. Choose patch 1 to inspect and zoom to the largest patch in both views.
5. Export **Patches GeoJSON** for the 25 largest patch polygons. Export **Boundary GeoJSON** for the study area, **CSV** for report metrics, **JSON** for structured results, or **Print / PDF** for a report with static map images. The reported total includes all qualifying patches.
6. Register to run a live comparison, add a watchlist boundary, and save private status and evidence notes against individual patches. **Run follow-up** reloads the same boundary and settings for another date. Related comparisons with the same actual baseline and settings appear in the report history.

The Guacamayo outline is a selected study window. MAAP independently documented clearing in the wider Guacamayo area over its own reporting period. The bundled result is a reproducibility check for this method and window. [MAAP regional study](https://www.maaproject.org/tag/maap-208/)

## Method and interpretation

| Question | What ForestGuard does |
| --- | --- |
| Which scenes are used? | The public catalog looks within ±10 days of each requested date. It selects an ordered pair with at most 35% catalog tile cloud cover and at least 98% coverage of the bounding box. Try a smaller boundary if no single tile covers it. The report stores the actual timestamps and catalog IDs. |
| How is NDVI calculated? | NDVI = (near-infrared − red) / (near-infrared + red). Sentinel-2 Level-2A reflectance is compared on the same raster grid. Only valid land pixels (scene classes 4 and 5) enter the paired analysis. Comparisons below 15% clear overlap are rejected. |
| What triggers a tree-cover loss flag? | The pixel lies in the ESA WorldCover 2021 tree-cover class (10), starts at NDVI ≥ 0.50, declines by at least 0.20, and ends below 0.50. Patches use four-neighbor connectivity and a default minimum of 0.5 ha. Users can adjust both NDVI settings and the minimum patch size. |
| How is area calculated? | ForestGuard includes cells with centers inside the boundary and sums their areas with latitude-adjusted weights using EPSG:6933. The grid targets 10 m with a 512-cell cap per axis, so large study areas use coarser cells. GIS patch edges follow analysis-cell boundaries. |
| What is the denominator? | The forest percentage uses the area of reference tree cover that was visible on both dates and met the baseline NDVI threshold. The fallback vegetation-decrease percentage uses all overlapping usable land. Clear overlap compares observed area with the raster study footprint. |
| What happens without WorldCover? | The report shows a labeled vegetation-decrease screen. This also applies when the actual baseline predates 2021. Triggered patches still have coordinates and affected areas. |
| How should analysts verify a flag? | Inspect natural-color imagery where available, compare a third same-season acquisition, and document high-resolution imagery or field evidence. Crops, plantations, harvest cycles, fire, drought, shadows and phenology can produce similar signals. The 2021 reference can miss later tree growth. Water, cloud, shadow and other excluded pixels can hide change. |
| Does a review change the estimated area? | Review status and notes describe analyst evidence. They travel with that patch in the owner's GIS export. The satellite estimate and acquisition records remain reproducible. |

Production accuracy would require independently labeled reference samples stratified by land cover, season and geography. The included verification covers algorithm rules, area accounting, access control, source provenance, GIS export and the case study.

## Data sources and setup

| Source | Requirements and use |
| --- | --- |
| [Copernicus Sentinel-2 L2A via Earth Search](https://github.com/Element84/earth-search) | Public catalog and windowed raster reads. The Windows launcher attempts to install Rasterio during setup. The public route adds natural color, NBR and NDMI when source bands are available. |
| [ESA WorldCover 2021 v200](https://esa-worldcover.org/en/data-access) | Public Cloud Optimized GeoTIFFs. Class 10 is the tree-cover reference. Live reference reads use Rasterio. |
| [Copernicus Sentinel Hub](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub.html) | Optional NDVI route. Add `CDSE_CLIENT_ID` and `CDSE_CLIENT_SECRET` to the root `.env`. Useful on machines where Rasterio is blocked. The 2021 reference requires Rasterio independently. |
| [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) | Optional thermal context for Karnataka and the Western Ghats. The public 24-hour feed works without a key. `NASA_FIRMS_MAP_KEY` is optional. The feed has its own freshness and availability status. |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | Map tiles and place search. Raster overlays and measurements can still be inspected if tiles are unavailable. |

Copy `.env.example` to `.env` to set provider credentials or configure the database. Keep credentials in this local file. Set a durable `AUTH_SECRET` to keep sessions across backend restarts. Accounts use Argon2 password hashes and owner-scoped stored reports, reviews and watchlists. For a manual server on a custom origin, configure `FRONTEND_ORIGIN` for the API and `FORESTGUARD_PROXY_TARGET` for Vite.

The bundled case at `backend/forestguard/data/guacamayo.npz` contains aligned index, color and classification arrays for catalog items `S2A_19LCF_20210723_0_L2A` and `S2B_19LCF_20240722_0_L2A`, plus the matching region from reference tile `S15W072`. The package contains modified Copernicus Sentinel data (2021, 2024) and ESA WorldCover pixels under CC BY 4.0. The API recomputes the report from these inputs and caches the result. To refresh the bundle from the pinned observations, run `..\.venv312\Scripts\python.exe -m forestguard.bundle_case` from `backend`.

## API and checks

| API | Purpose |
| --- | --- |
| `GET /api/health`, `GET /api/providers/status` | Readiness and provider configuration |
| `GET /api/areas`, `GET /api/case-studies` | Boundaries and case studies |
| `POST /api/analyses` and `GET /api/analyses/{id}` | Create and open satellite comparisons |
| `GET /api/analyses/{id}/history` | Related comparisons with the same scene and settings |
| `GET /api/analyses/{id}/reviews`, `PUT /api/analyses/{id}/reviews/{patch_id}` | Owner-scoped patch evidence |
| `GET /api/analyses/{id}/export?format=patches` | Patch FeatureCollection. Other formats are `geojson`, `csv` and `json`. |

~~~powershell
.\.venv312\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
Push-Location backend
..\.venv312\Scripts\python.exe -m pytest -q
Pop-Location
npm --prefix frontend test
npm --prefix frontend run build
.\Start-ForestGuard.cmd -CheckOnly
~~~

The landing photo is [Forests of the Western Ghats Karnataka](https://commons.wikimedia.org/wiki/File:Forests_of_the_Western_Ghats_Karnataka.jpg) by Naik2408, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
