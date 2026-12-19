import csv
import json
import re
import time
import urllib.parse
import urllib.request

CSV_PATH = "data/miyazaki_churches.csv"
HEADERS = {"User-Agent": "MiyazakiChurchMap/1.0 (github-actions-geocoder)"}


def clean_address(addr):
    # Remove apartment/floor/room suffixes like "2F", "#101", "Rm 202", etc.
    addr = re.sub(r"\s*(#\d+|\d+F|Rm\s*\d+).*", "", addr, flags=re.IGNORECASE)
    return addr.strip()


def geocode(query):
    url = (
        "https://nominatim.openstreetmap.org/search"
        f"?format=json&limit=1&q={urllib.parse.quote(query)}"
    )
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data:
                return data[0]["lat"], data[0]["lon"]
    except Exception as e:
        print(f"  Error querying '{query}': {e}")
    return "", ""


with open(CSV_PATH, mode="r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    fieldnames = list(reader.fieldnames)
    rows = list(reader)

for col in ("Latitude", "Longitude"):
    if col not in fieldnames:
        fieldnames.append(col)

for i, row in enumerate(rows, start=1):
    if row.get("Latitude", "").strip() and row.get("Longitude", "").strip():
        continue  # Skip already-geocoded rows

    name = row.get("Church Name", "").strip()
    address = row.get("Street Address", "").strip()
    city = row.get("City", "").strip()
    print(f"[{i}/{len(rows)}] Geocoding: {name} ({city})...")

    queries = [
        f"{clean_address(address)}, {city}, Miyazaki, Japan",
        f"{name}, {city}, Miyazaki, Japan",
    ]

    lat, lon = "", ""
    for q in queries:
        if not q.strip(", "):
            continue
        lat, lon = geocode(q)
        if lat and lon:
            print(f"  -> Found ({q}): {lat}, {lon}")
            break
        time.sleep(1.1)  # Respect Nominatim's 1 request/sec rate limit

    row["Latitude"] = lat
    row["Longitude"] = lon
    if not lat:
        print("  -> Not found (left blank for manual entry)")

    time.sleep(1.1)

with open(CSV_PATH, mode="w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print("Done! Updated data/miyazaki_churches.csv")
