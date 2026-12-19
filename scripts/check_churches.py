import csv
import datetime
import urllib.request
import urllib.error
import ssl

CSV_PATH = "data/miyazaki_churches.csv"
REPORT_PATH = "data/monthly_diff_report.md"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ChurchMapAuditor/1.0)"}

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

issues = []
checked_count = 0

with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    for row in reader:
        name = row.get("Church Name", "Unknown")
        city = row.get("City", "Unknown")
        for col in ("Website URL", "Social Media URL"):
            url = row.get(col, "")
            status, detail = check_url(url)
            if status != "SKIP":
                checked_count += 1
            if status in ("BROKEN", "ERROR", "REDIRECT"):
                issues.append((city, name, col, url, status, detail))

today = datetime.date.today().isoformat()
lines = [
    f"# Monthly Church Directory Audit ({today})",
    "",
    f"- **Total URLs checked:** {checked_count}",
    f"- **Items flagged for review:** {len(issues)}",
    "",
    "| City | Church | Field | Status | Details | URL |",
    "| :--- | :--- | :--- | :--- | :--- | :--- |",
]

for city, name, col, url, status, detail in issues:
    lines.append(f"| {city} | {name} | {col} | **{status}** | {detail} | {url} |")

if not issues:
    lines.append("| — | All checked links returned OK! | — | OK | — | — |")

with open(REPORT_PATH, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

print(f"Audit complete. Checked {checked_count} URLs, flagged {len(issues)} issues.")
