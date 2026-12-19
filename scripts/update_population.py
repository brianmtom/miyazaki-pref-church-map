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


def find_stats_data_id():
    """Ask e-Stat for the latest municipal population table if none is provided."""
    params = {
        "appId": ESTAT_APP_ID,
        "searchWord": "宮崎市 人口",
        "lang": "J",
        "limit": 10,
    }
    url = (
        "https://api.e-stat.go.jp/rest/3.0/app/json/getStatsList?"
        + urllib.parse.urlencode(params)
    )
    req = urllib.request.Request(url, headers={"User-Agent": "MiyazakiChurchMap/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    tables = (
        data.get("GET_STATS_LIST", {})
        .get("DATALIST_INF", {})
        .get("TABLE_INF", [])
    )
    if isinstance(tables, dict):
        tables = [tables]
    if not tables:
        raise RuntimeError("Could not find any Miyazaki population tables via getStatsList.")
    return tables[0]["@id"]


def fetch_population():
    if not ESTAT_APP_ID:
        raise SystemExit(
            "Error: ESTAT_APP_ID environment variable is not set."
        )

    stats_id = STATS_DATA_ID or find_stats_data_id()
    print(f"Using e-Stat statsDataId: {stats_id}")

    params = {
        "appId": ESTAT_APP_ID,
        "statsDataId": stats_id,
        "cdArea": ",".join(MIYAZAKI_CODES.keys()),
        "lang": "J",
        "metaGetFlg": "N",
        "cntGetFlg": "N",
    }
    url = (
        "https://api.e-stat.go.jp/rest/3.0/app/json/getStatsData?"
        + urllib.parse.urlencode(params)
    )

    req = urllib.request.Request(url, headers={"User-Agent": "MiyazakiChurchMap/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    stats = data.get("GET_STATS_DATA", {})
    status = stats.get("RESULT", {}).get("STATUS")
    if status != 0:
        msg = stats.get("RESULT", {}).get("ERROR_MSG", "Unknown e-Stat error")
        raise RuntimeError(f"e-Stat API error (status {status}): {msg}")

    values = (
        stats.get("STATISTICAL_DATA", {})
        .get("DATA_INF", {})
        .get("VALUE", [])
    )
    if isinstance(values, dict):
        values = [values]

    latest_by_code = {}
    for entry in values:
        area_code = str(entry.get("@area", "")).strip()
        time_code = str(entry.get("@time", "")).strip()
        raw_val = str(entry.get("$", "")).replace(",", "").strip()
        if area_code not in MIYAZAKI_CODES or not raw_val.isdigit():
            continue
        prev = latest_by_code.get(area_code)
        if prev is None or time_code >= prev["time"]:
            latest_by_code[area_code] = {"time": time_code, "pop": int(raw_val)}

    updated_date = datetime.date.today().strftime("%Y-%m")
    output = {
        kanji: {
            "pop": latest_by_code[code]["pop"],
            "code": code,
            "updated": updated_date,
        }
        for code, kanji in MIYAZAKI_CODES.items()
        if code in latest_by_code
    }

    if not output:
        raise RuntimeError("No matching Miyazaki population rows were returned.")

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"Saved population data for {len(output)} municipalities to {OUTPUT_PATH}.")


if __name__ == "__main__":
    fetch_population()
