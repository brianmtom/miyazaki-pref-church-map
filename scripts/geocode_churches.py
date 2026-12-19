import csv
import time
import urllib.parse
import urllib.request
import json

CSV_PATH = "data/miyazaki_churches.csv"
HEADERS = {"User-Agent": "MiyazakiChurchMap/1.0 (github-actions-geocoder)"}

def geocode(query):
    url = f"https://nominatim.openstreetmap.org/search?format=json&limit=1&q={urllib.parse.quote(query)}"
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
    if row.get("Latitude") and row.get("Longitude"):
        continue  # Skip already-geocoded rows

    name = row.get("Church Name", "")
    address = row.get("Street Address", "")
    city = row.get("City", "")
    print(f"[{i}/{len(rows)}] Geocoding: {name} ({city})...")

    lat, lon = geocode(f"{address}, {city}, Miyazaki, Japan")
    if not lat:
        lat, lon = geocode(f"{name}, {city}, Miyazaki, Japan")

    row["Latitude"] = lat
    row["Longitude"] = lon
    if lat:
        print(f"  -> Found: {lat}, {lon}")
    else:
        print("  -> Not found (will stay blank for manual entry)")

    time.sleep(1.1)  # Respect Nominatim's 1 request/sec rate limit

with open(CSV_PATH, mode="w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print("Done! Updated data/miyazaki_churches.csv")
