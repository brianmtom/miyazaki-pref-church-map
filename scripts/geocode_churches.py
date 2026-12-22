import csv
import json
import os
import time
import urllib.request

CSV_PATH = "data/miyazaki_churches.csv"
GOOGLE_API_KEY = (
    os.environ.get("GOOGLE_MAPS_API_KEY")
    or os.environ.get("GOOGLE_PLACES_API_KEY")
    or ""
).strip()

# Minimal Pro-tier field mask (5,000 free requests/month)
FIELD_MASK = ",".join([
    "places.id",
    "places.displayName",
    "places.formattedAddress",
    "places.location",
])

LOCKED_SOURCES = {"manual", "manual (google)", "locked"}


def geocode_with_google_places(name, city, address=""):
    query = f"{name} 宮崎県 {city}".strip()
    if address and address != "Unknown":
        query = f"{name} {address} 宮崎県 {city}".strip()

    url = "https://places.googleapis.com/v1/places:searchText"
    body = json.dumps({
        "textQuery": query,
        "languageCode": "ja",
        "maxResultCount": 1,
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": GOOGLE_API_KEY,
            "X-Goog-FieldMask": FIELD_MASK,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        places = json.loads(resp.read().decode("utf-8")).get("places", [])
        if places:
            p = places[0]
            loc = p.get("location", {})
            lat = loc.get("latitude", "")
            lng = loc.get("longitude", "")
            place_id = p.get("id", "")
            return lat, lng, place_id
    return "", "", ""


def main():
    if not GOOGLE_API_KEY:
        raise SystemExit(
            "Error: Set GOOGLE_MAPS_API_KEY (or GOOGLE_PLACES_API_KEY) "
            "in GitHub Settings -> Secrets and variables -> Actions."
        )

    with open(CSV_PATH, mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        rows = list(reader)

    for col in ("Latitude", "Longitude", "Place_ID", "Coord_Source"):
        if col not in fieldnames:
            fieldnames.append(col)

    updated = 0
    for i, row in enumerate(rows, start=1):
        source = (row.get("Coord_Source") or "").strip().lower()
        lat = (row.get("Latitude") or "").strip()
        lng = (row.get("Longitude") or "").strip()

        # Protect hand-verified coordinates forever
        if source in LOCKED_SOURCES:
            continue

        # Skip rows that already have both coordinates and a Place_ID
        if lat and lng and (row.get("Place_ID") or "").strip():
            continue

        name = (row.get("Church Name") or "").strip()
        city = (row.get("City") or "").strip()
        address = (row.get("Street Address") or "").strip()
        if not name:
            continue

        print(f"[{i}/{len(rows)}] Looking up: {name} ({city})...")
        try:
            new_lat, new_lng, place_id = geocode_with_google_places(name, city, address)
            if new_lat and new_lng:
                row["Latitude"] = f"{float(new_lat):.6f}"
                row["Longitude"] = f"{float(new_lng):.6f}"
                if place_id:
                    row["Place_ID"] = place_id
                row["Coord_Source"] = "Places API"
                updated += 1
                print(f"  -> {row['Latitude']}, {row['Longitude']} (id: {place_id})")
            else:
                print("  -> Not found (left blank for manual review)")
        except Exception as e:
            print(f"  -> Error: {e}")

        time.sleep(0.15)

    with open(CSV_PATH, mode="w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Done! Updated {updated} row(s) in {CSV_PATH}.")


if __name__ == "__main__":
    main()
