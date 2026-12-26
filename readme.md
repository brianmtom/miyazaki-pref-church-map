# Miyazaki Prefecture Church Map (宮崎県教会マップ)

An interactive, dark-mode **Lite-Brite–style atlas** tracking churches across all **26 municipalities (市・町・村)** of Miyazaki Prefecture, Japan. The goal is to provide a tool that visualizes some of the most unreached areas of Miyazaki, allowing groups to focus prayer and church planting efforts toward those places.

**Live Map V1:** [https://brianmtom.github.io/miyazaki-pref-church-map/archive/index-v1.html](https://brianmtom.github.io/miyazaki-pref-church-map/archive/index-v1.html)

**Live Map V2:** [https://brianmtom.github.io/miyazaki-pref-church-map/archive/index-v2.html](https://brianmtom.github.io/miyazaki-pref-church-map/archive/index-v2.html)
updated map pins to be more accurate. added a terrain and streets layer.

**Live Map V3:** [https://brianmtom.github.io/miyazaki-pref-church-map/archive/index-v3.html](https://brianmtom.github.io/miyazaki-pref-church-map/archive/index-v3.html)
added population density layer.

**Live Map V4:** [https://brianmtom.github.io/miyazaki-pref-church-map/archive/index-v4.html](https://brianmtom.github.io/miyazaki-pref-church-map/archive/index-v4.html)
adjusted population density visual to dots. added population trend markers. added print function.

**Live Map V5:** [https://brianmtom.github.io/miyazaki-pref-church-map/archive/index-v5.html](https://brianmtom.github.io/miyazaki-pref-church-map/archive/index-v5.html)
changed pop density and peg colors. added top 10 "church desert" markers based off of population density and church proximity.

**Live Map V6:** [https://brianmtom.github.io/miyazaki-pref-church-map/](https://brianmtom.github.io/miyazaki-pref-church-map/)
updated info box data. made changes to what is visible when zooming out in prep for multiple prefectures.

---

## Features

* **Interactive Dark-Mode Atlas:** Built with **Leaflet** and a full-bleed slate/dark canvas featuring official Japanese administrative boundaries (MLIT GeoJSON) and subtle perforated Lite-Brite dot-grid styling.
* **Color-Coded Church Pegs:** Unsnapped, exact-coordinate glowing pins categorized by verification status:
  * **Verified Active** (Yellow)
  * **Recently Planted / Moved** (Pink)
  * **Likely Active** (Orange)
* **Municipality Insights & Unchurched Highlighting:** Displays bilingual city/town labels (Kanji + English) with auto-updated population counts. The **12 municipalities** with zero tracked churches are shaded in burnt amber (`#b8520a`) for at-a-glance prayer and outreach awareness.
* **Toggleable Map Layers:** Switch between **Terrain** (GSI hillshade, DEM & vegetation blend), **Labels**, **Population** (500m census mesh stipple layer + Top 10 high-need markers), and **Streets** (GSI Japan Standard Map overlay).
* **Live Search & Inspector:** Filter by church name, denomination, city, or status (`⌘K` / search bar). Clicking any peg opens the **Congregation Inspector** with address, denomination, website/social links, and a direct **Open in Google Maps** link.
* **Automated Monthly Maintenance:** Powered by **GitHub Actions** to discover new rural churches, deduplicate records, geocode missing coordinates, and refresh municipal population counts—all submitted safely via Pull Request before going live.

---

## Repository Structure

```text
miyazaki-pref-church-map/
├── index.html                        # Main live single-file web application
├── server.js                         # Optional Express static server with gzip + ETag caching
├── archive/
│   └── index-v1.html … index-v6.html # Archived earlier atlas versions
├── data/
│   ├── miyazaki_churches.csv         # Master database of churches (UTF-8 BOM)
│   ├── population.json               # Auto-updated municipality population counts
│   ├── kyushu_prefectures.geojson    # Kyushu prefecture outlines
│   ├── miyazaki_municipalities.geojson # Official Miyazaki 市・町・村 boundaries
│   ├── miyazaki_pop_points.geojson   # 500m mesh population data
│   ├── monthly_diff_report.md        # Latest automated audit summary
│   └── archive/                      # Full Japan GeoJSON archive
├── scripts/
│   ├── deduplicate_churches.py       # Removes duplicate church records by Place_ID, name, or address
│   ├── discover_churches.py          # Sweeps all 26 municipalities via Google Places API (New)
│   ├── geocode_churches.py           # Geocodes missing/unlocked rows via Places API (New)
│   └── update_population.py          # Fetches latest population data from e-Stat API
└── .github/
    └── workflows/
        └── monthly_atlas_update.yml  # Scheduled monthly automation & PR generator
```

---

## Automated Monthly Pipeline

Every month on the **1st at 09:00 JST** (or anytime via **Actions → Run workflow**), GitHub Actions runs the unified update pipeline on a staging branch (`automated/monthly-audit`) and opens a **Pull Request** for human review:

1. **Population Sync (`update_population.py`):** Pulls the latest municipal population figures from Japan's **e-Stat API**.
2. **Church Discovery (`discover_churches.py`):** Queries **Google Places API (New)** across all 26 municipalities in Miyazaki Prefecture to find newly listed churches while filtering out duplicates and non-Protestant institutions.
3. **Deduplication (`deduplicate_churches.py`):** Merges and cleans duplicate records across the CSV.
4. **Geocoding (`geocode_churches.py`):** Resolves missing `Latitude`, `Longitude`, and `Place_ID` values using Google Places API (New).

### Required GitHub Secrets

To run the automated workflows, configure these secrets under **Settings → Secrets and variables → Actions**:

| Secret Name | Purpose |
| :--- | :--- |
| `GOOGLE_MAPS_API_KEY` | Google Cloud API key with **Places API (New)** enabled (used for discovery & geocoding) |
| `ESTAT_APP_ID` | Free developer `appId` from [e-stat.go.jp](https://www.e-stat.go.jp/api/) |

> **Workflow Permissions:** Ensure **Settings → Actions → General → Workflow permissions** is set to **Read and write permissions** with **Allow GitHub Actions to create and approve pull requests** checked.

---

## Editing & Protecting Church Data

All church records live in `data/miyazaki_churches.csv` (saved in UTF-8 with BOM so Japanese characters display cleanly in Excel and Google Sheets).

### Protecting Manual Coordinates
When you manually verify a house church or exact building pin in Google Maps:
1. Paste the exact `Latitude` and `Longitude` into `data/miyazaki_churches.csv`.
2. Set the `Coord_Source` column to **`Manual (Google)`** or **`Locked`**.
3. Automated geocoding scripts will **never overwrite** rows marked as locked.

### Contributing Updates
* **Via Pull Request:** Edit `data/miyazaki_churches.csv` on a new branch, commit your changes, and open a PR for review.
* **Deploying Changes:** Merging any change to the `main` branch automatically updates the live **GitHub Pages** site within 1–2 minutes.
* **Hard Refresh:** If updates don't appear immediately in your browser, press `Cmd + Shift + R` (Mac) or `Ctrl + Shift + R` (Windows).

---

## Data Sources & Credits

* **Administrative Boundaries & Mesh Population:** [MLIT National Land Numerical Information (国土数値情報)](https://nlftp.mlit.go.jp/ksj/)
* **Municipal Population Statistics:** [e-Stat (Portal Site of Official Statistics of Japan)](https://www.e-stat.go.jp/)
* **Terrain Hillshade & Street Overlay:** [Geospatial Information Authority of Japan (国土地理院)](https://maps.gsi.go.jp/)
* **Church Discovery & Geocoding:** Google Places API (New)
* **Mapping Engine:** [Leaflet](https://leafletjs.com/) & [leaflet-heat](https://github.com/Leaflet/Leaflet.heat)
