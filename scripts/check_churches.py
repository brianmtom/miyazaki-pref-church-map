import csv
import datetime
import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

CSV_PATH = "data/miyazaki_churches.csv"
REPORT_PATH = "data/monthly_diff_report.md"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ChurchMapAuditor/1.0)"}

# Set GOOGLE_PLACES_API_KEY as a GitHub Actions Secret to enable Google Maps discovery
GOOGLE_PLACES_API_KEY = os.environ.get("GOOGLE_PLACES_API_KEY", "").strip()

# All 26 municipalities in Miyazaki Prefecture (Kanji -> English)
MIYAZAKI_MUNICIPALITIES = {
    "宮崎市": "Miyazaki",
    "都城市": "Miyakonojo",
    "延岡市": "Nobeoka",
    "日南市": "Nichinan",
    "小林市": "Kobayashi",
    "日向市": "Hyuga",
    "串間市": "Kushima",
    "西都市": "Saito",
    "えびの市": "Ebino",
    "三股町": "Mimata",
    "高原町": "Takaharu",
    "国富町": "Kunitomi",
    "綾町": "Aya",
    "高鍋町": "Takanabe",
    "新富町": "Shintomi",
    "西米良村": "Nishimera",
    "木城町": "Kijo",
    "川南町": "Kawaminami",
    "都農町": "Tsuno",
    "門川町": "Kadogawa",
    "諸塚村": "Morotsuka",
    "椎葉村": "Shiiba",
    "美郷町": "Misato",
    "高千穂町": "Takachiho",
    "日之影町": "Hinokage",
    "五ヶ瀬町": "Gokase",
}

# Keywords used to filter out non-Protestant / non-target listings
EXCLUDE_KEYWORDS = [
    "カトリック", "catholic",
    "エホバ", "jehovah",
    "末日聖徒", "モルモン", "latter-day", "lds",
    "統一教会", "世界平和統一", "unification",
    "天理教", "創価学会", "立正佼成会", "金光教", "大本",
    "神社", "寺", "shrine", "temple",
]

SEARCH_TERMS_JA = ["キリスト教会", "チャペル", "フェローシップ", "ハウスチャーチ"]


def check_url(url):
    if not url or url.strip().lower() in ("unknown", "n/a", ""):
        return "SKIP", "No URL"
    try:
        req = urllib.request.Request(url.strip(), headers=HEADERS, method="HEAD")
        with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
            final_url = resp.geturl()
            if resp.status >= 400:
                return "BROKEN", f"HTTP {resp.status}"
            if final_url.rstrip("/") != url.strip().rstrip("/"):
                return "REDIRECT", f"→ {final_url}"
            return "OK", f"HTTP {resp.status}"
    except urllib.error.HTTPError as e:
        if e.code == 405:  # Server blocks HEAD, try GET
            try:
                req = urllib.request.Request(url.strip(), headers=HEADERS, method="GET")
                with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
                    return "OK", f"HTTP {resp.status}"
            except Exception as e2:
                return "BROKEN", str(e2)
        return "BROKEN", f"HTTP {e.code}"
    except Exception as e:
        return "ERROR", str(e)


def fetch_osm_churches():
    """Query free OpenStreetMap Overpass API for Christian places of worship in Miyazaki Prefecture."""
    query = """
    [out:json][timeout:25];
    area["ISO3166-2"="JP-45"]->.searchArea;
    (
      node["amenity"="place_of_worship"]["religion"="christian"](area.searchArea);
      way["amenity"="place_of_worship"]["religion"="christian"](area.searchArea);
      relation["amenity"="place_of_worship"]["religion"="christian"](area.searchArea);
    );
    out center tags;
    """
    url = "https://overpass-api.de/api/interpreter"
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=data, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            return payload.get("elements", [])
    except Exception as e:
        print(f"Warning: Overpass API query failed: {e}")
        return []


def fetch_google_places_for_town(ja_name, en_name, api_key):
    """Query Google Places API (New) Text Search for churches in a specific municipality."""
    url = "https://places.googleapis.com/v1/places:searchText"
    payload = {
        "textQuery": f"宮崎県{ja_name} キリスト教会",
        "languageCode": "ja",
        "maxResultCount": 20,
    }
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.location,places.websiteUri,places.businessStatus",
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("places", [])
    except Exception as e:
        print(f"Warning: Google Places query failed for {ja_name} ({en_name}): {e}")
        return []


def is_excluded(name, denomination=""):
    combined = f"{name} {denomination}".lower()
    return any(kw.lower() in combined for kw in EXCLUDE_KEYWORDS)


def normalize_name(name):
    return "".join(ch for ch in name.lower() if ch.isalnum() or "\u3040" <= ch <= "\u9fff")


# 1. Load existing CSV & run URL audit
issues = []
checked_count = 0
existing_names = set()
cities_with_churches = set()

with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    for row in reader:
        name = row.get("Church Name", "Unknown").strip()
        city = row.get("City", "Unknown").strip()
        existing_names.add(normalize_name(name))
        if city:
            cities_with_churches.add(city.lower())

        for col in ("Website URL", "Social Media URL"):
            url = row.get(col, "")
            status, detail = check_url(url)
            if status != "SKIP":
                checked_count += 1
            if status in ("BROKEN", "ERROR", "REDIRECT"):
                issues.append((city, name, col, url, status, detail))

# 2. Identify empty municipalities (0 churches in CSV)
empty_municipalities = []
for ja_name, en_name in MIYAZAKI_MUNICIPALITIES.items():
    en_lower = en_name.lower()
    has_church = any(en_lower in c or c in en_lower for c in cities_with_churches)
    if not has_church:
        empty_municipalities.append((ja_name, en_name))

# 3. Query OpenStreetMap for candidate churches missing from CSV
osm_elements = fetch_osm_churches()
candidates = []
seen_candidates = set()

for el in osm_elements:
    tags = el.get("tags", {})
    name = tags.get("name") or tags.get("name:ja") or tags.get("name:en") or ""
    if not name:
        continue
    denom = tags.get("denomination", "")
    if is_excluded(name, denom):
        continue

    norm = normalize_name(name)
    if norm in existing_names or norm in seen_candidates:
        continue
    seen_candidates.add(norm)

    lat = el.get("lat") or el.get("center", {}).get("lat", "")
    lon = el.get("lon") or el.get("center", {}).get("lon", "")
    city_tag = tags.get("addr:city") or tags.get("addr:town") or "Unknown"
    website = tags.get("website") or tags.get("contact:website") or "—"
    candidates.append(("OSM", name, city_tag, denom or "—", f"{lat}, {lon}" if lat and lon else "—", website))

# 4. Query Google Places API (New) across all 26 municipalities (if API key is configured)
google_candidates = []
if GOOGLE_PLACES_API_KEY:
    print(f"GOOGLE_PLACES_API_KEY detected. Sweeping {len(MIYAZAKI_MUNICIPALITIES)} municipalities...")
    for ja_name, en_name in MIYAZAKI_MUNICIPALITIES.items():
        places = fetch_google_places_for_town(ja_name, en_name, GOOGLE_PLACES_API_KEY)
        for p in places:
            if p.get("businessStatus") == "CLOSED_PERMANENTLY":
                continue
            name = (p.get("displayName") or {}).get("text", "").strip()
            if not name or is_excluded(name):
                continue

            norm = normalize_name(name)
            if norm in existing_names or norm in seen_candidates:
                continue
            seen_candidates.add(norm)

            loc = p.get("location") or {}
            lat = loc.get("latitude", "")
            lon = loc.get("longitude", "")
            address = p.get("formattedAddress", "—")
            website = p.get("websiteUri", "—")
            google_candidates.append(("Google Maps", name, en_name, address, f"{lat}, {lon}" if lat and lon else "—", website))
        time.sleep(0.15)  # Polite pacing between municipality queries
else:
    print("GOOGLE_PLACES_API_KEY not set — skipping Google Places API sweep (running OSM + URL check only).")

# 5. Write Monthly Diff Report
today = datetime.date.today().isoformat()
google_status_note = (
    f"{len(google_candidates)} new candidates"
    if GOOGLE_PLACES_API_KEY
    else "Skipped (`GOOGLE_PLACES_API_KEY` secret not configured)"
)

lines = [
    f"# Monthly Church Directory Audit ({today})",
    "",
    f"- **Total URLs checked:** {checked_count}",
    f"- **URL issues flagged for review:** {len(issues)}",
    f"- **Empty municipalities (0 churches in CSV):** {len(empty_municipalities)} / {len(MIYAZAKI_MUNICIPALITIES)}",
    f"- **New candidate churches found via OpenStreetMap:** {len(candidates)}",
    f"- **New candidate churches found via Google Maps:** {google_status_note}",
    "",
    "## 1. URL Health Check",
    "",
    "| City | Church | Field | Status | Details | URL |",
    "| :--- | :--- | :--- | :--- | :--- | :--- |",
]

for city, name, col, url, status, detail in issues:
    lines.append(f"| {city} | {name} | {col} | **{status}** | {detail} | {url} |")

if not issues:
    lines.append("| — | All checked links returned OK! | — | OK | — | — |")

lines.extend([
    "",
    "## 2. Candidate Churches Found (Google Maps Places API)",
    "",
    "| Source | Name | Municipality | Address | Coordinates | Website |",
    "| :--- | :--- | :--- | :--- | :--- | :--- |",
])

for source, name, en_name, address, coords, website in google_candidates:
    lines.append(f"| {source} | {name} | {en_name} | {address} | `{coords}` | {website} |")

if not google_candidates:
    msg = (
        "No new unlisted Google Maps candidates found this run."
        if GOOGLE_PLACES_API_KEY
        else "Set the `GOOGLE_PLACES_API_KEY` secret in GitHub repo settings to enable automatic Google Maps discovery."
    )
    lines.append(f"| — | {msg} | — | — | — | — |")

lines.extend([
    "",
    "## 3. Candidate Churches Found (OpenStreetMap Overpass API)",
    "",
    "| Source | Name | Municipality Tag | Denomination | Coordinates | Website |",
    "| :--- | :--- | :--- | :--- | :--- | :--- |",
])

for source, name, city_tag, denom, coords, website in candidates:
    lines.append(f"| {source} | {name} | {city_tag} | {denom} | `{coords}` | {website} |")

if not candidates:
    lines.append("| — | No new unlisted OSM candidates found this run (or Overpass API was unreachable). | — | — | — | — |")

lines.extend([
    "",
    "## 4. Empty Municipality Research Checklist",
    "",
    "Any town or village with **0 churches** in your CSV is listed below with ready-to-click Google Maps searches using Japanese keywords:",
    "",
    "| Municipality | Search Links |",
    "| :--- | :--- |",
])

for ja_name, en_name in empty_municipalities:
    search_links = []
    for term in SEARCH_TERMS_JA:
        q = urllib.parse.quote(f"{ja_name} {term}")
        search_links.append(f"[{term}](https://www.google.com/maps/search/?api=1&query={q})")
    lines.append(f"| **{ja_name}** ({en_name}) | " + " · ".join(search_links) + " |")

if not empty_municipalities:
    lines.append("| — | All 26 municipalities have at least one church in the CSV! | — |")

os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
with open(REPORT_PATH, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

print(
    f"Audit complete. Checked {checked_count} URLs ({len(issues)} issues), "
    f"found {len(google_candidates)} Google Maps candidates, "
    f"{len(candidates)} OSM candidates, "
    f"flagged {len(empty_municipalities)} empty municipalities."
)
