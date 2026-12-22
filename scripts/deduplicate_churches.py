import csv
import math
import re

CSV_PATH = "data/miyazaki_churches.csv"
LOCKED_SOURCES = {"manual", "manual (google)", "locked"}

def normalize_name(name):
    s = (name or "").lower()
    # Unify common Japanese church spelling variants
    s = s.replace("基督", "キリスト")
    s = s.replace("ヶ", "が").replace("ケ", "が")
    s = s.replace("・", "").replace(" ", "")
    # Remove punctuation/spaces, keep letters, digits, and Japanese characters
    return "".join(ch for ch in s if ch.isalnum() or "\u3040" <= ch <= "\u9fff")

def normalize_address(addr):
    s = (addr or "").lower().strip()
    if not s or s == "unknown":
        return ""
    # Strip postal codes and common suffixes
    s = re.sub(r"〒?\s*\d{3}-\d{4}", "", s)
    s = re.sub(r"(日本|japan|宮崎県|miyazaki prefecture|miyazaki)", "", s)
    # Normalize romanized town/cho endings
    s = s.replace("machi", "cho").replace("丁目", "-").replace("番地", "-").replace("号", "")
    return "".join(ch for ch in s if ch.isalnum() or "\u3040" <= ch <= "\u9fff")

def distance_meters(lat1, lng1, lat2, lng2):
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def parse_coords(row):
    try:
        return float(row.get("Latitude", "")), float(row.get("Longitude", ""))
    except (TypeError, ValueError):
        return None, None

def is_duplicate(a, b):
    # 1. Exact Place_ID match
    pid_a = (a.get("Place_ID") or "").strip()
    pid_b = (b.get("Place_ID") or "").strip()
    if pid_a and pid_b and pid_a == pid_b:
        return True

    # 2. Same city + same normalized name
    city_a = (a.get("City") or "").strip().lower()
    city_b = (b.get("City") or "").strip().lower()
    if city_a == city_b:
        name_a = normalize_name(a.get("Church Name"))
        name_b = normalize_name(b.get("Church Name"))
        if name_a and name_b and name_a == name_b:
            return True

        # 3. Same city + same normalized street address
        addr_a = normalize_address(a.get("Street Address"))
        addr_b = normalize_address(b.get("Street Address"))
        if addr_a and addr_b and len(addr_a) >= 6 and addr_a == addr_b:
            return True

    # 4. Coordinates within 40 meters (same building)
    lat_a, lng_a = parse_coords(a)
    lat_b, lng_b = parse_coords(b)
    if None not in (lat_a, lng_a, lat_b, lng_b):
        if distance_meters(lat_a, lng_a, lat_b, lng_b) < 40:
            return True

    return False

def score_row(row):
    """Higher score = better base row to keep."""
    score = 0
    src = (row.get("Coord_Source") or "").strip().lower()
    if src in LOCKED_SOURCES:
        score += 100
    elif src == "places api":
        score += 20
    if (row.get("Website URL") or "").strip() not in ("", "Unknown"):
        score += 10
    if (row.get("Denomination or Affiliation") or "").strip() not in ("", "Unknown", "Protestant / Independent (プロテスタント・要確認)"):
        score += 8
    if (row.get("Service Times") or "").strip() not in ("", "Unknown"):
        score += 5
    lat, lng = parse_coords(row)
    if lat is not None and lng is not None:
        score += 5
    if (row.get("Verification Status") or "").strip() == "Verified Active":
        score += 3
    return score

def merge_rows(keep, drop):
    """Fill blank/Unknown fields in `keep` from `drop`."""
    keep_src = (keep.get("Coord_Source") or "").strip().lower()
    drop_src = (drop.get("Coord_Source") or "").strip().lower()

    # Never overwrite a locked manual coordinate
    if keep_src not in LOCKED_SOURCES:
        k_lat, _ = parse_coords(keep)
        d_lat, _ = parse_coords(drop)
        if drop_src in LOCKED_SOURCES or (k_lat is None and d_lat is not None):
            keep["Latitude"] = drop.get("Latitude", "")
            keep["Longitude"] = drop.get("Longitude", "")
            keep["Coord_Source"] = drop.get("Coord_Source", "")

    for field in (
        "Denomination or Affiliation",
        "Street Address",
        "Postal Code",
        "Website URL",
        "Social Media URL",
        "Service Times",
        "Place_ID",
    ):
        k_val = (keep.get(field) or "").strip()
        d_val = (drop.get(field) or "").strip()
        if k_val in ("", "Unknown") and d_val not in ("", "Unknown"):
            keep[field] = d_val

    # Prefer Verified Active status if either row has it
    if (drop.get("Verification Status") or "").strip() == "Verified Active":
        keep["Verification Status"] = "Verified Active"

    return keep

def main():
    with open(CSV_PATH, mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        rows = list(reader)

    kept = []
    merged_count = 0

    for row in rows:
        match_idx = None
        for idx, existing in enumerate(kept):
            if is_duplicate(existing, row):
                match_idx = idx
                break

        if match_idx is None:
            kept.append(row)
        else:
            merged_count += 1
            existing = kept[match_idx]
            if score_row(row) > score_row(existing):
                kept[match_idx] = merge_rows(row, existing)
            else:
                kept[match_idx] = merge_rows(existing, row)
            print(f"  Merged duplicate: {row.get('Church Name')} ({row.get('City')})")

    kept.sort(key=lambda r: ((r.get("City") or "").lower(), (r.get("Church Name") or "").lower()))

    with open(CSV_PATH, mode="w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(kept)

    print(f"Done! Merged {merged_count} duplicate(s). {len(rows)} -> {len(kept)} rows.")

if __name__ == "__main__":
    main()
