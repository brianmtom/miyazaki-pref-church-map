import datetime
import json
import os
import urllib.parse
import urllib.request

OUTPUT_PATH = "data/population.json"
ESTAT_APP_ID = os.environ.get("ESTAT_APP_ID", "").strip()
STATS_DATA_ID = os.environ.get("ESTAT_STATS_DATA_ID", "").strip()

MIYAZAKI_CODES = {
    "45201": "宮崎市",
    "45202": "都城市",
    "45203": "延岡市",
    "45204": "日南市",
    "45205": "小林市",
    "45206": "日向市",
    "45207": "串間市",
    "45208": "西都市",
    "45209": "えびの市",
    "45341": "三股町",
    "45361": "高原町",
    "45382": "国富町",
    "45383": "綾町",
    "45401": "高鍋町",
    "45402": "新富町",
    "45403": "西米良村",
    "45404": "木城町",
    "45405": "川南町",
    "45406": "都農町",
    "45421": "門川町",
    "45429": "諸塚村",
    "45430": "椎葉村",
    "45431": "美郷町",
    "45441": "高千穂町",
    "45442": "日之影町",
    "45443": "五ヶ瀬町",
}


def api_get(endpoint, params):
    url = (
        f"https://api.e-stat.go.jp/rest/3.0/app/json/{endpoint}?"
        + urllib.parse.urlencode(params)
    )
    req = urllib.request.Request(
        url, headers={"User-Agent": "MiyazakiChurchMap/1.0"}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def find_candidate_ids():
    if STATS_DATA_ID:
        return [STATS_DATA_ID]

    candidates = []
    seen = set()
    for keyword in ("総人口 市区町村", "国勢調査 人口 総数 市区町村", "住民基本台帳 総人口"):
        try:
            data = api_get(
                "getStatsList",
                {
                    "appId": ESTAT_APP_ID,
                    "searchWord": keyword,
                    "lang": "J",
                    "limit": 10,
                },
            )
        except Exception as e:
            print(f"  Search '{keyword}' failed ({e}), continuing...")
            continue

        tables = (
            data.get("GET_STATS_LIST", {})
            .get("DATALIST_INF", {})
            .get("TABLE_INF", [])
        )
        if isinstance(tables, dict):
            tables = [tables]
        for t in tables:
            tid = str(t.get("@id", "")).strip()
            if tid and tid not in seen:
                seen.add(tid)
                candidates.append(tid)
    return candidates


def try_fetch_table(stats_id):
    data = api_get(
        "getStatsData",
        {
            "appId": ESTAT_APP_ID,
            "statsDataId": stats_id,
            "cdArea": ",".join(MIYAZAKI_CODES.keys()),
            "lang": "J",
            "metaGetFlg": "N",
            "cntGetFlg": "N",
        },
    )
    stats = data.get("GET_STATS_DATA", {})
    if stats.get("RESULT", {}).get("STATUS") != 0:
        return {}

    values = (
        stats.get("STATISTICAL_DATA", {})
        .get("DATA_INF", {})
        .get("VALUE", [])
    )
    if isinstance(values, dict):
        values = [values]

    # Store the largest value (Total Population) per municipality per time period
    by_code_time = {}
    for entry in values:
        area_code = str(entry.get("@area", "")).strip()
        time_code = str(entry.get("@time", "")).strip()
        raw_val = str(entry.get("$", "")).replace(",", "").strip()
        if area_code not in MIYAZAKI_CODES or not raw_val.isdigit():
            continue

        val = int(raw_val)
        by_code_time.setdefault(area_code, {})
        if val > by_code_time[area_code].get(time_code, 0):
            by_code_time[area_code][time_code] = val

    result = {}
    for area_code, time_map in by_code_time.items():
        sorted_times = sorted(time_map.keys())
        latest_t = sorted_times[-1]
        latest_pop = time_map[latest_t]

        prev_pop = time_map[sorted_times[-2]] if len(sorted_times) >= 2 else None
        trend = None
        if prev_pop is not None:
            if latest_pop > prev_pop:
                trend = "up"
            elif latest_pop < prev_pop:
                trend = "down"
            else:
                trend = "flat"

        result[area_code] = {
            "time": latest_t,
            "pop": latest_pop,
            "prev_pop": prev_pop,
            "trend": trend,
        }
    return result


def fetch_population():
    if not ESTAT_APP_ID:
        raise SystemExit(
            "Error: ESTAT_APP_ID environment variable is not set."
        )

    candidates = find_candidate_ids()
    print(f"Checking {len(candidates)} e-Stat candidate tables...")

    latest_by_code = {}
    chosen_id = None
    for tid in candidates:
        try:
            result = try_fetch_table(tid)
        except Exception as e:
            print(f"  Table {tid}: skipped due to error ({e})")
            continue

        miyazaki_pop = result.get("45201", {}).get("pop", 0)
        # Sanity check: Miyazaki City total population is ~390k-410k
        if len(result) >= 24 and 300000 <= miyazaki_pop <= 500000:
            latest_by_code = result
            chosen_id = tid
            break
        print(
            f"  Table {tid}: matched {len(result)} municipalities "
            f"(Miyazaki City={miyazaki_pop:,}), skipping..."
        )

    if not latest_by_code:
        raise RuntimeError(
            "No candidate e-Stat table returned valid total population figures for Miyazaki."
        )

    updated_date = datetime.date.today().strftime("%Y-%m")
    output = {
        kanji: {
            "pop": latest_by_code[code]["pop"],
            "prev_pop": latest_by_code[code]["prev_pop"],
            "trend": latest_by_code[code]["trend"],
            "code": code,
            "updated": updated_date,
        }
        for code, kanji in MIYAZAKI_CODES.items()
        if code in latest_by_code
    }

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(
        f"Success! Saved {len(output)} municipalities from table {chosen_id} "
        f"(Miyazaki City={output['宮崎市']['pop']:,})."
    )


if __name__ == "__main__":
    fetch_population()
