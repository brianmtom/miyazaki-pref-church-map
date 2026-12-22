import csv
import json
import math
import os
import re
import urllib.request

CSV_PATH = "data/miyazaki_churches.csv"
GOOGLE_API_KEY = (
    os.environ.get("GOOGLE_MAPS_API_KEY")
    or os.environ.get("GOOGLE_PLACES_API_KEY")
    or ""
).strip()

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

EXCLUDE_KEYWORDS = [
    "カトリック", "catholic",
    "エホバ", "jehovah", "王国会館", "kingdom hall",
    "末日聖徒", "モルモン", "latter-day", "lds",
    "イエス之御霊", "spirit of jesus",
    "セブンスデー", "seventh-day", "アドベンチスト",
    "統一教会", "世界平和統一", "unification",
    "天理教", "創価学会", "立正佼成会", "金光教", "大本", "真光",
    "pl教団", "神社", "寺", "shrine", "temple",
    "キャンプ", "ゲストハウス", "学教", "協会"
]

FIELD_MASK = ",".join([
    "places.id",
    "places.displayName",
    "places.formattedAddress",
    "places.location",
    "places.websiteUri",
    "places.businessStatus",
])


def normalize_name(name):
    return "".join(ch for ch in name.lower() if ch.isalnum() or "\u3040" <= ch <= "\u9fff")


def is_excluded(name):
    low = name.lower()
    return any(kw.lower() in low for kw in EXCLUDE_KEYWORDS)


def extract_postal(address):
    m = re.search(r"〒?\s*(\d{3}-\d{4})", address or "")
    return m.group(1) if m else "Unknown"


def is_near(lat1, lng1, lat2, lng2, threshold_m=60):
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return (2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))) < threshold_m


def search_municipality(ja_name):
    url = "https://places.googleapis.com/v1/places:searchText"
    body = json.dumps({
        "textQuery": f"宮崎県{ja_name} キリスト教会",
        "languageCode": "ja",
        "maxResultCount": 20,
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
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8")).get("places", [])


def main():
    if not GOOGLE_API_KEY:
        raise SystemExit(
            "Error: Set GOOGLE_MAPS_API_KEY (or GOOGLE_PLACES_API_KEY) "
            "in GitHub Settings -> Secrets and variables -> Actions."
        )

    with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        rows = list(reader)

    for col in ("Latitude", "Longitude", "Place_ID", "Coord_Source"):
        if col not in fieldnames:
            fieldnames.append(col)

    existing_place_ids = {(r.get("Place_ID") or "").strip() for r in rows if (r.get("Place_ID") or "").strip()}
    existing_names = {normalize_name(r.get("Church Name", "")) for r in rows}
    existing_coords = []
    for r in rows:
        try:
            existing_coords.append((float(r["Latitude"]), float(r["Longitude"])))
        except (KeyError, TypeError, ValueError):
            pass

    added = 0
    for ja_name, en_name in MIYAZAKI_MUNICIPALITIES.items():
        try:
            places = search_municipality(ja_name)
        except Exception as e:
            print(f"Warning: search failed for {ja_name}: {e}")
            continue

        for p in places:
            if p.get("businessStatus") == "CLOSED_PERMANENTLY":
                continue

            place_id = (p.get("id") or "").strip()
            if place_id and place_id in existing_place_ids:
                continue

            name = (p.get("displayName") or {}).get("text", "").strip()
            if not name or is_excluded(name):
                continue

            addr = p.get("formattedAddress", "").strip()
            if ja_name not in addr and en_name.lower() not in addr.lower():
                continue

            loc = p.get("location") or {}
            lat, lng = loc.get("latitude"), loc.get("longitude")
            if lat is None or lng is None:
                continue

            norm = normalize_name(name)
            if norm in existing_names:
                continue
            if any(is_near(lat, lng, elat, elng) for elat, elng in existing_coords):
                continue

            website = p.get("websiteUri") or "Unknown"
            status = "Verified Active" if website != "Unknown" else "Likely Active"

            new_row = {col: "Unknown" for col in fieldnames}
            new_row.update({
                "City": en_name,
                "Church Name": name,
                "Denomination or Affiliation": "Protestant / Independent (プロテスタント・要確認)",
                "Street Address": addr,
                "State/Region": "Miyazaki",
                "Postal Code": extract_postal(addr),
                "Website URL": website,
                "Social Media URL": "Unknown",
                "Service Times": "Unknown",
                "Verification Status": status,
                "Notes": f"Auto-discovered via Google Places API ({ja_name})",
                "Latitude": f"{lat:.6f}",
                "Longitude": f"{lng:.6f}",
                "Place_ID": place_id,
                "Coord_Source": "Places API",
            })
            rows.append(new_row)
            if place_id:
                existing_place_ids.add(place_id)
            existing_names.add(norm)
            existing_coords.append((lat, lng))
            added += 1
            print(f"  + Added [{en_name}] {name}")

    if added == 0:
        print("No new churches found across all 26 municipalities.")
        return

    rows.sort(key=lambda r: (r.get("City", "").lower(), r.get("Church Name", "").lower()))

    with open(CSV_PATH, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Done! Added {added} new church(es) to {CSV_PATH}.")


if __name__ == "__main__":
    main()
