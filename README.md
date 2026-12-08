# ForestGuard AI: Deforestation Detection

**ForestGuard AI: Deforestation Detection** is an open-access, web-based geospatial monitoring platform that analyzes multi-temporal **Copernicus Sentinel-2 L2A** satellite imagery and live **NASA FIRMS** thermal fire detections to identify forest cover changes, highlight possible deforestation and wildfire burn scars, track multi-year tree regrowth, and calculate exact affected land areas in **km²**, **hectares**, and **acres**—without requiring user login or complex desktop GIS software.

Designed around plain-English explanations, rich visualizations, and transparent AI diagnostics, ForestGuard supports **UN SDG 13 (Climate Action)** and **SDG 15 (Life on Land)**.

---

## Table of Contents

1. [Project Overview (Plain English)](#1-project-overview-plain-english)
2. [Literature Survey & Gap Analysis](#2-literature-survey--gap-analysis)
3. [Aims & Objectives](#3-aims--objectives)
4. [Tools, Technologies & Techniques](#4-tools-technologies--techniques)
5. [How Detection Works (Logic & Formulas)](#5-how-detection-works-logic--formulas)
6. [System Architecture & Full Implementation](#6-system-architecture--full-implementation)
7. [Application Pages & User Features](#7-application-pages--user-features)
8. [10 Real-World Use Cases](#8-10-real-world-use-cases)
9. [REST API Reference](#9-rest-api-reference)
10. [Setup, Configuration & Running Locally](#10-setup-configuration--running-locally)
11. [Automated Testing & Verified Results](#11-automated-testing--verified-results)
12. [Limitations, Future Scope & Credits](#12-limitations-future-scope--credits)

---

## 1. Project Overview (Plain English)

Think of **ForestGuard AI** as an automated health scanner for forests using real photos from space:
1. **Pick a Forest Area**: Select from **8 preset Karnataka reserves**, try **3 documented case studies**, search any place worldwide, upload a `.geojson` / `.json` boundary, or draw a box/polygon directly on a satellite map.
2. **Pick Dates**: Compare two dates (such as *Last year vs. This year* or *Last 6 months*) or choose a multi-year span like **`2022 to 2026`** with 1 click.
3. **Inspect Clear Results**:
   - **Area Breakdown**: Exact percentage of the selected area that **Contains Forest (%)**, is **Non-Forest Land (%)**, and shows **Fire Damage (%)**.
   - **Destroyed vs. Grown Back**: Side-by-side and swipeable satellite imagery showing lost trees in **orange**, regrowing trees in **bright green**, and fire burn scars in **red/crimson**.
   - **Year-by-Year History Graphs**: Smooth area, grouped bar, and health trend charts across the selected time span showing which years lost more trees and which years regrew.
   - **Deforestation vs. Reforestation Verdict**: Automatically marks areas with low loss and strong regrowth as **Good**, and areas with tree destruction and little/no regrowth as **More Deforestation / Alert**.
   - **AI Research Pipeline & Live Fire Cross-Check**: Shows the 4 analytical steps, additional scientific metrics, live NASA active fire proximity alerts, and a synthesized **Model Conclusion**.

---

## 2. Literature Survey & Gap Analysis

### Foundations in Satellite Remote Sensing
1. **Multispectral Optical Vegetation Indices (`NDVI` & `SAVI`)**:
   - Chlorophyll in healthy tree leaves absorbs visible **Red (`B04`)** light for photosynthesis and reflects **Near-Infrared (`NIR B08`)**. Normalized Difference Vegetation Index (`NDVI`) isolates dense forest canopy from bare soil and sparse scrub.
   - Soil-Adjusted Vegetation Index (`SAVI`, with soil correction constant $L = 0.5$) minimizes background soil reflectance noise when detecting young saplings or early-stage reforestation.
2. **Infrared Burn & Canopy Moisture Detection (`dNBR` & `NDMI`)**:
   - Short-Wave Infrared bands (**`SWIR-1 B11`**, **`SWIR-2 B12`**) reveal structural combustion and foliage water content invisible in RGB photos. Difference Normalized Burn Ratio (`dNBR`) separates wildfire burn scars from mechanical tree clearing, while Normalized Difference Moisture Index (`NDMI`) identifies drought-stressed foliage prior to fire season.
3. **Cloud Optimized GeoTIFF (`COG`) Streaming & Active Thermal Feeds**:
   - Copernicus **Sentinel-2 L2A** publishes calibrated surface reflectance bands alongside per-pixel Scene Classification (`SCL`) cloud/shadow masks as windowed HTTP-readable COGs.
   - **NASA FIRMS (VIIRS NOAA-20)** supplies rolling 24-hour thermal hotspots globally for near-real-time wildfire proximity monitoring.

### Gaps in Existing Tools vs. ForestGuard AI

| Existing Approach | Key Limitations | How ForestGuard AI Bridges the Gap |
| :--- | :--- | :--- |
| **Desktop GIS Suites (QGIS, ArcGIS)** | Require downloading huge ~800 MB satellite scenes manually, projecting coordinates, and writing raster calculators. | Streams only exact COG windows over HTTP, projects automatically to equal-area meters (`EPSG:6933`), and renders reports in a browser. |
| **Raw Alert Portals** | Display hundreds of isolated fire dots without checking forest loss inside a custom user boundary. | Clusters hotspots within **5 km** into incidents, scores reserve proximity risk, and launches 1-click burn analysis around any hotspot. |
| **Basic Two-Date NDVI Diffs** | Cannot separate fire vs. cutting vs. drought, lack multi-year context, and do not measure regrowth balance. | Computes `NDVI + SAVI + dNBR + NDMI + SCL`, scans multi-year snapshots (`2022–2026`), and reports an explicit **Good vs. More Deforestation** verdict. |

---

## 3. Aims & Objectives

### Aim
To build an accessible, transparent, end-to-end satellite deforestation monitoring platform that anyone can use to measure tree loss, fire damage, multi-year forest cover variation, and reforestation progress for any region on Earth.

### Core Objectives
1. **Remove Barriers to Entry**: Eliminate login gates and complex GIS terminology so students, communities, researchers, and officers can inspect any forest immediately.
2. **Multi-Sensor Fusion**: Combine Sentinel-2 L2A multispectral rasters with 24-hour NASA FIRMS thermal detections and Esri/OpenStreetMap basemaps.
3. **Polygon-Level Cloud Reliability**: Automatically verify overlapping clear-land pixels (`SCL`) inside the exact user boundary and fall back cleanly to clearer nearby passes when local clouds obscure a date.
4. **Time-Span Storytelling**: Track forest cover, yearly destruction, and yearly regrowth across multi-year spans (`2022–2026`) with interactive charts and clear Good/Alert verdicts.
5. **Auditability & Portability**: Expose a 4-stage AI diagnostic pipeline, synthesized Model Conclusion, saved Watchlist monitoring, and 1-click **PDF**, **CSV**, **JSON**, and **GeoJSON** exports.

---

## 4. Tools, Technologies & Techniques

### Backend Stack (`backend/`)
- **Runtime & API**: Python 3.12+ (`.venv312`), **FastAPI**, **Uvicorn**, **Pydantic v2**
- **Database**: **SQLAlchemy 2** + **SQLite** (`backend/forestguard.sqlite3`)
- **Geospatial & Raster Processing**: **Rasterio** (COG window streaming & local `reproject`), **NumPy**, **Shapely**, **PyProj** (`EPSG:6933` Cylindrical Equal-Area projection), **Pillow** (RGBA overlay generation)
- **Networking & Testing**: **HTTPX**, **pytest**, **python-dotenv**
- **External Services**:
  - **Element 84 Earth Search STAC API** (`sentinel-2-l2a` COGs on AWS S3)
  - **Copernicus Sentinel Hub OAuth** (optional alternative adapter when `CDSE_CLIENT_ID` & `CDSE_CLIENT_SECRET` are provided)
  - **NASA FIRMS VIIRS NOAA-20** 24h CSV feed (public by default; optional `NASA_FIRMS_MAP_KEY`)
  - **Google Gemini API (`gemini-2.5-flash`)** (optional `GEMINI_API_KEY` natural-language conclusion enrichment)

### Frontend Stack (`frontend/`)
- **Core UI**: **React 18**, **TypeScript 5.8**, **Vite 6**, **React Router DOM v6**, **Tailwind CSS**
- **Interactive Mapping**: **Leaflet** + **React-Leaflet v4** (Esri World Imagery + Reference Boundaries default Satellite basemap, plus OpenStreetMap Street switcher)
- **Data Visualization & Icons**: **Recharts v2** (`PieChart`, `BarChart`, `AreaChart`, `LineChart`), **Lucide React**
- **Testing & Build Checks**: **Vitest**, **React Testing Library**, **jsdom**, **`tsc --noEmit`**

---

## 5. How Detection Works (Logic & Formulas)

### Cloud Masking & Scene Selection (`earth_search.py`)
1. Every Sentinel-2 L2A pixel has a Scene Classification (`SCL`) label. ForestGuard accepts land classes **`4` (Vegetation)** and **`5` (Not Vegetated / Bare Soil)** while excluding clouds (`8`, `9`, `10`), cloud shadows (`3`), saturated pixels (`1`), and swath nodata (`0`).
2. Candidate scenes intersecting `>= 98%` of the bounding box are ranked by:
   $$\text{Score} = |\text{SceneDate} - \text{TargetDate}|_{\text{days}} + 0.5 \times \text{TileCloud\%}$$
3. `_select_clear_pair` reads a lightweight `<=64×64` `SCL` preview inside the polygon across progressive search stages (`±12d / 35%`, `±35d / 50%`, `±45d / 65%` whole-tile cloud thresholds) to guarantee `>= 15%` (targeting `>= 25%`) overlapping clear pixels inside the exact drawn boundary.

### Spectral Formulas & Rules (`raster.py`)

| Index / Rule | Formula & Thresholds | What It Determines |
| :--- | :--- | :--- |
| **NDVI** | $\frac{\text{NIR} - \text{Red}}{\text{NIR} + \text{Red}}$ | Land with $\text{NDVI} \ge 0.45$ counts as **Contains Forest** (`dense >= 0.65`, `moderate 0.45–0.65`); `< 0.45` counts as **Non-Forest**. |
| **Deforestation (`drop`)** | $\text{NDVI}_{\text{before}} \ge 0.50 \;\land\; (\text{NDVI}_{\text{before}} - \text{NDVI}_{\text{after}}) \ge 0.20$ | Significant canopy loss (**Mild** `<0.30`, **Moderate** `0.30–0.45`, **Severe** `>=0.45`), highlighted in **orange**. |
| **Regrowth (`gain`)** | $\text{NDVI}_{\text{before}} < 0.65 \;\land\; (\text{NDVI}_{\text{after}} - \text{NDVI}_{\text{before}}) \ge 0.20$ | Canopy recovery / newly grown greenery, highlighted in **bright green**. |
| **SAVI** | $\frac{1.5 \times (\text{NIR} - \text{Red})}{\text{NIR} + \text{Red} + 0.5}$ | Soil-Adjusted Vegetation Index separating bright ground noise from young regrowing trees. |
| **dNBR (Fire)** | $\text{NBR} = \frac{\text{NIR} - \text{SWIR2}}{\text{NIR} + \text{SWIR2}}$, $\;\text{dNBR} = \text{NBR}_1 - \text{NBR}_2 \ge 0.27$ | Burn scars & **Fire Damage (%)** (**Light** `0.10–0.27`, **Moderate** `0.27–0.44`, **Heavy** `0.44–0.66`, **Severe** `>=0.66`). |
| **NDMI (Moisture)** | $\frac{\text{NIR} - \text{SWIR1}}{\text{NIR} + \text{SWIR1}}$, $\;\Delta\text{NDMI} \ge 0.15$ | Leaf moisture stress & drought fire-risk areas. |
| **SCL Land Shift** | $\text{SCL}_1 == 4 \;\land\; \text{SCL}_2 == 5$ | Confirms vegetated canopy pixels directly converted to bare earth. |

### Change Driver Attribution (`_driver_assessment`)
- **Possible wildfire damage (`burn_scar`)**: `burn_km2 >= max(loss_km2 * 0.35, 0.01)` and `mean_dnbr >= 0.15`.
- **Possible tree clearing or deforestation (`canopy_clearing`)**: `loss_percent >= 3.0%` without a strong burn scar.
- **Dry trees / moisture stress (`moisture_stress`)**: moisture stress covers `>= 12%` of valid area.
- **Recovery / Stable**: `gain_percent > loss_percent` and `gain_percent >= 2.5%` -> `recovery`; otherwise `stable`.

### Reforestation vs. Deforestation Verdict (`classify_reforestation_balance`)
- **Good · Reforestation Active (`good_reforestation`)**: `loss_pct < 2.5` and `gain_pct >= 2.0`, OR `gain_ha > loss_ha * 1.25` while `loss_pct < 4.0`.
- **Good · Forest Preserved (`good_stable`)**: `loss_pct < 2.5` and `gain_pct < 2.0`.
- **More Deforestation · Low Regrowth (`more_deforestation`)**: `loss_pct >= 2.5` and `(gain_ha <= loss_ha * 0.30` or `gain_pct < 1.5)`.
- **Mixed · Loss With Partial Regrowth (`mixed_recovery`)**: Significant loss accompanied by partial regrowth.

### Screening Estimates & Clustering
- **Equal-Area Grid Weighting**: Projected to `EPSG:6933` (`grid.hectares`), clamping studies between `400 m²` and `2,500 km²` (`<= 3°` span).
- **Screening Impact Metrics**: Carbon loss estimate (`150–450 tCO₂e/ha`), estimated mature trees destroyed (`400–600 trees/ha`) and regrown (`350–550 trees/ha`), annual loss/gain rate (`%/yr`), connected disturbance patches (`patch_count`, `largest_patch_ha`, `fragmentation_index` patches/km²), and a `0–100` Forest Health Score.
- **5 km Fire Clustering (`build_fire_insights`)**: Aggregates individual 24h NASA FIRMS hotspots within `5.0 km`, ranks cluster severity (`high/medium/low`) and Fire Radiative Power (`frp_mw`), and classifies each reserve as `critical` (inside), `elevated` (<= 10 km), `watch` (<= 25 km), or `clear` (> 25 km).

---

## 6. System Architecture & Full Implementation

```text
forestguard-ai/
├── Start-ForestGuard.cmd          # Windows setup & one-click launcher
├── start_forestguard.py           # Cross-process health-checked launcher & setup helper
├── .env.example                   # Optional CDSE, NASA FIRMS, Gemini & DB config template
├── backend/
│   ├── requirements.txt           # Core FastAPI, SQLAlchemy, Pydantic, Shapely, PyProj, NumPy
│   ├── requirements-live.txt      # Adds rasterio>=1.4,<2 for public COG streaming
│   ├── forestguard/
│   │   ├── main.py                # FastAPI lifespan, CORS, error envelope & SQLite migration
│   │   ├── config.py              # Paths, spatial caps, FIRMS bbox, API keys
│   │   ├── db.py                  # SQLAlchemy models (Analysis, WatchlistArea, User)
│   │   ├── schemas.py             # GeoJSON polygon validation, bounds/date rules, result schemas
│   │   ├── geometry.py            # EPSG:6933 projections, distance_km, make_grid
│   │   ├── study_areas.py         # 8 Karnataka reserves + 3 documented case studies
│   │   ├── earth_search.py        # Element 84 STAC search, SCL verification, COG overview reader
│   │   ├── raster.py              # NDVI/SAVI/dNBR/NDMI compute, timeline metrics, conclusion
│   │   ├── providers.py           # Sentinel Hub OAuth adapter & cached NASA FIRMS 5km clustering
│   │   ├── analysis.py            # End-to-end orchestrator + 4-stage AI trace + Gemini helper
│   │   └── api.py                 # All REST routes + JSON/CSV/GeoJSON exports
│   └── tests/
│       ├── test_processing.py     # Unit tests for NDVI, SAVI, dNBR, NDMI, timeline, verdicts
│       ├── test_api.py            # API tests for open analyses, watchlist, insights, exports
│       └── test_providers.py      # STAC cloud prioritization, SCL fallback & FIRMS cache tests
└── frontend/
    ├── package.json               # React 18, TypeScript, Vite, Leaflet, Recharts, Vitest
    └── src/
        ├── App.tsx                # Router, navigation & footer (no login barriers)
        ├── api.ts                 # Fetch wrapper, polling hook & download helpers
        ├── types.ts               # Strict TypeScript interfaces for analyses, timeline & AI
        ├── utils.ts               # Box helper, self-crossing polygon untangler, formatters
        ├── styles.css             # Responsive forest UI, charts, print-PDF styles
        ├── components/
        │   ├── ui.tsx             # Panel, Heading, Badge, FilterBar, Pagination, State
        │   ├── maps.tsx           # Leaflet Esri Satellite/OSM map, Swipe Slider & overlays
        │   ├── result.tsx         # Complete visual report, verdict banner, charts & AI trace
        │   └── ui.test.tsx        # Vitest component tests
        └── pages/
            ├── info.tsx           # Landing Home & About pages
            ├── dashboard.tsx      # Monitoring dashboard & Watchlist reserve risk feed
            ├── analyze.tsx        # Area picker, draw box/polygon, dates & live submission
            ├── monitor.tsx        # Live Alerts (detections & 5km clusters) & Explore map
            ├── reports.tsx        # Saved reports list, detail view, PDF & file exports
            └── usecases.tsx       # Filterable gallery of 10 real-world use cases
```

---

## 7. Application Pages & User Features

| Route | Component | Highlights |
| :--- | :--- | :--- |
| `/` | `Home` | Project intro, 3-step guide, live source overview, UN SDGs 13 & 15 |
| `/dashboard` | `Dashboard` | 5 KPI cards, live satellite reserve map, fire-proximity table, 5 km fire clusters, regional loss trend |
| `/analyze` | `Analyze` + `Result` | Worldwide search, 8 preset reserves, 3 case studies, Watchlist picker, 2-click **Draw box**, self-crossing-safe **Draw polygon**, `.geojson` upload, **This year vs Last year** / **Last 6 months** / **Last 2 years** / **2022 to 2026** presets, **Save to Watchlist**, swipe maps, multi-year timeline charts, verdict banner, 8 extra parameters, 4-stage AI pipeline |
| `/alerts` | `Alerts` | Combined thermal + vegetation detections, **5 km Fire Clusters** tab, detail dialog with 1-click **Analyze burn** |
| `/map` | `Explore` | Multi-layer Satellite/Street explorer toggling study reserves, Watchlist polygons, saved analyses, fire clusters & spots |
| `/reports`, `/reports/:id` | `Reports` + `Report` | Searchable archive + full saved report with **CSV**, **JSON**, **GeoJSON**, and print-ready **PDF** |
| `/use-cases` | `UseCases` | 10 categorized real-world conservation, fire, water, carbon, and educational scenarios |
| `/about` | `About` | Plain-English explanation, live provider status checks, and interpretation disclaimers |

---

## 8. 10 Real-World Use Cases

Available interactively inside `/use-cases`:
1. **Spot Illegal Tree Clearing & Deforestation** — Detect unauthorized canopy drops and compute exact affected hectares.
2. **Measure Wildfire Damage to Forests** — Tier burn severity (`Light` to `Severe`) with swipe before/after imagery.
3. **Early Active Fire Alerts Around Protected Parks** — Monitor reserves for fires inside, within 10 km, or within 25 km.
4. **Group Nearby Fire Hotspots Into Clear Incidents** — Cluster noisy NASA detections into 5 km incidents ranked by intensity.
5. **Spot Dry Forests Before Fire Season Starts** — Track `NDMI` leaf moisture stress ahead of summer fire waves.
6. **Track Tree Planting & Forest Regrowth** — Document sapling recovery and evaluate reforestation balance over multi-year spans.
7. **Protect River Catchments & Water Sources** — Monitor headwater forests such as Sharavathi Valley, Kudremukh, and Brahmagiri.
8. **Estimate Carbon Loss for Climate Reporting** — Convert lost hectares into screening `tCO₂e` carbon bands.
9. **Watch Your Own Local Forest or Sacred Grove** — Search any town globally, draw a boundary, and save it to the Watchlist.
10. **Create Simple, Shareable Reports for Class & Teams** — Export clean PDF, CSV, JSON, and GeoJSON outputs without GIS expertise.

---

## 9. REST API Reference

Interactive Swagger docs run at `http://127.0.0.1:8000/docs`.

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/api/health` | `GET` | Service status check |
| `/api/providers/status` | `GET` | Satellite adapter (`EarthSearch` / `CDSE`) and NASA FIRMS status |
| `/api/areas` | `GET` | Paginated preset Karnataka reserves |
| `/api/case-studies`, `/api/case-studies/lahaina-2023` | `GET` | Documented real-world fire & recovery case studies |
| `/api/watchlist` | `GET`, `POST` | List or save custom forests to Watchlist |
| `/api/watchlist/{area_id}` | `DELETE` | Remove a custom Watchlist entry |
| `/api/analyses` | `POST`, `GET` | Run live satellite + timeline analysis & save report / list saved reports |
| `/api/analyses/preview` | `POST` | Run full live analysis without saving to SQLite |
| `/api/analyses/{analysis_id}` | `GET` | Retrieve full saved analysis report |
| `/api/analyses/{analysis_id}/export` | `GET` | Export report (`?format=json`, `csv`, or `geojson`) |
| `/api/fires` | `GET` | Filtered 24-hour NASA VIIRS thermal alerts |
| `/api/fires/insights` | `GET` | 5 km clustered fire incidents + per-reserve proximity risks |
| `/api/alerts` | `GET` | Unified thermal fire alerts and saved forest-loss alerts |
| `/api/dashboard/summary` | `GET` | Aggregate KPI counts, recent analyses, and historical area trend |

---

## 10. Setup, Configuration & Running Locally

### One-Command Launch (Windows)
Requires **Python 3.12+ (64-bit)** and **Node.js 20.19+**:
```powershell
.\Start-ForestGuard.cmd -Setup
```
On subsequent launches, run `.\Start-ForestGuard.cmd` directly.

### Manual Development Servers (Windows PowerShell)
```powershell
# 1. Install backend & live raster dependencies
.\.venv312\Scripts\python.exe -m pip install -r backend\requirements-live.txt -r backend\requirements-dev.txt

# 2. Start FastAPI backend (Terminal 1)
.\.venv312\Scripts\python.exe -B -m uvicorn forestguard.main:app --app-dir backend --host 127.0.0.1 --port 8000

# 3. Install frontend dependencies & start Vite dev server (Terminal 2)
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run dev
```
Open `http://localhost:5173/dashboard` (or `http://localhost:5173/analyze`) in your browser.

*(Optional)* Copy `.env.example` to `.env` to configure `NASA_FIRMS_MAP_KEY`, `GEMINI_API_KEY`, or Copernicus `CDSE_CLIENT_ID` / `CDSE_CLIENT_SECRET`.

### Quick Presentation Demo Flow
1. Open **Detect loss (`/analyze`)**, click **`Lahaina wildfire · August 2023`** (`2023-08-03` $\rightarrow$ `2023-08-13`), click **Compare & Detect Forest Loss**, and showcase the burn-scar overlays, swipe comparison slider, fire percentage charts, and Model Conclusion.
2. Select **`Sirsi Forest`**, click **`2022 to 2026 (Multi-year)`**, and present the 5-year timeline variation graphs (`AreaChart`, grouped `BarChart`, `LineChart`), **Good · Reforestation Active** verdict banner, environmental parameters, and 4-stage AI Research Pipeline.
3. Open **Dashboard (`/dashboard`)**, **Alerts (`/alerts` -> Fire clusters)**, and **10 Use Cases (`/use-cases`)**.

---

## 11. Automated Testing & Verified Results

Run all automated suites from the project root:
```powershell
Push-Location backend
..\.venv312\Scripts\python.exe -m pytest -q
Pop-Location
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

### Observed Verification Results
- **Backend Automated Tests (`pytest -q`)**: **17 passed** across [test_processing.py](backend/tests/test_processing.py), [test_api.py](backend/tests/test_api.py), and [test_providers.py](backend/tests/test_providers.py) (1 Starlette deprecation warning).
- **Frontend Tests & Build (`vitest run`, `tsc --noEmit && vite build`)**: **10 passed** across 2 test files ([utils.test.ts](frontend/src/utils.test.ts), [ui.test.tsx](frontend/src/components/ui.test.tsx)); production build succeeded with exit code **0**.
- **Verified Live Satellite Runs (`POST /api/analyses/preview`)**:
  - **Sirsi 2022–2026 Multi-Year (`2022-03-15` $\rightarrow$ `2026-11-23`)**: `HTTP 200` (`51.69s`) · **`99.75%`** overlapping clear pixels · **`99.51%`** forest cover · Timeline points `['2022', '2023', '2024', '2025', '2026']` · Verdict: **`Good · Reforestation Active`**.
  - **Sirsi 1-Year (`2025-11-23` $\rightarrow$ `2026-11-23`)**: `HTTP 200` (`57.62s`) · **`99.69%`** clear pixels · **`99.24%`** forest cover.
  - **Lahaina Wildfire (`2023-08-03` $\rightarrow$ `2023-08-13`)**: `HTTP 200` (`34.39s`) · **`76.41%`** clear pixels · **`53.58%`** forest cover · `4.210586 km²` flagged vegetation loss.

---

## 12. Limitations, Future Scope & Credits

### Important Limitations
- **Cloud & Weather Occlusion**: Optical Sentinel-2 sensors cannot see through thick monsoon cloud decks (`< 15%` clear overlap raises a helpful warning prompting dry-season dates).
- **Seasonal & Crop Shifts**: Deciduous leaf shedding or agricultural harvesting can trigger NDVI declines that resemble canopy clearing without local context.
- **Screening Nature**: Tree-count bands, carbon estimates (`150–450 tCO₂e/ha`), and NASA thermal alerts are satellite screening aids and require ground verification prior to legal or forestry enforcement.

### Future Scope
- Automated background Watchlist scheduling with email/webhook alerts.
- Integration of **Sentinel-1 SAR** radar imagery to detect tree loss even through monsoon clouds.
- Semantic segmentation overlays distinguishing road expansion, mining, plantations, and selective logging.

### Data & Photo Credits
- **Copernicus Sentinel-2 L2A** via [Element 84 Earth Search](https://github.com/Element84/earth-search) & Copernicus Data Space.
- **NASA FIRMS VIIRS NOAA-20** active thermal detections.
- Basemaps by **Esri World Imagery / Maxar / Earthstar Geographics** and **OpenStreetMap contributors**.
- Hero image: [Forests of the Western Ghats Karnataka](https://commons.wikimedia.org/wiki/File:Forests_of_the_Western_Ghats_Karnataka.jpg) by Naik2408 (CC BY-SA 4.0).
