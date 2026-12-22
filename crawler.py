#!/usr/bin/env python3
"""Cào github.com/trending (ngày, tuần, tháng) và lưu thành JSON."""
import datetime as dt, json, pathlib, re, sys, time, urllib.request
from bs4 import BeautifulSoup

PERIODS = ("daily", "weekly", "monthly")
DATA = pathlib.Path(__file__).parent / "data"
VN = dt.timezone(dt.timedelta(hours=7))

# Phân nhóm theo từ khoá (tên + mô tả). Nhóm khớp đầu tiên được chọn.
GROUPS = [
    ("Bộ nhớ & ngữ cảnh", r"\bmemory\b.*\bagent|\bagent.*\bmemory\b|context engineering|knowledge graph|\brag\b"),
    ("Điều phối nhiều agent", r"multi[- ]?agents?|orchestrat|swarm|fleet of"),
    ("Skill & cấu hình", r"\bskills?\b|subagents?|claude\.md|agents\.md|prompts?\b"),
    ("Coding agent", r"coding agent|code agent|claude code|\bcodex\b|opencode|\bharness"),
    ("Công cụ, web & MCP", r"\bmcp\b|model context protocol|browser.*agent|agent.*browser"),
    ("Framework tự xây", r"agent (framework|sdk|toolkit)|(framework|sdk|toolkit) (for|to) .*agents?"),
    ("Agent khác", r"\bagents?\b|agentic|\bllms?\b"),
]

def classify(name, desc):
    text = f"{name} {desc}".lower()
    return next((g for g, pattern in GROUPS if re.search(pattern, text)), "Ngoài chủ đề agent")

def number(text):
    m = re.search(r"[\d,]+", text or "")
    return int(m.group().replace(",", "")) if m else 0

def parse(html):
    repos = []
    for box in BeautifulSoup(html, "html.parser").select("article.Box-row"):
        link = box.select_one("h2 a[href]")
        if not link:
            continue
        name = link["href"].strip("/")
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", name):
            continue
        def text(selector):
            el = box.select_one(selector)
            return el.get_text(" ", strip=True) if el else ""
        desc = text("p")
        repos.append({
            "rank": len(repos) + 1, "name": name, "description": desc,
            "language": text("[itemprop=programmingLanguage]"),
            "stars": number(text("a[href$='/stargazers']")),
            "forks": number(text("a[href$='/forks']")),
            "gained": number(text("span.float-sm-right")),
            "group": classify(name, desc),
        })
    return repos

def fetch(period, tries=3):
    req = urllib.request.Request(f"https://github.com/trending?since={period}",
                                 headers={"User-Agent": "trending-radar (+github actions)"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.read().decode("utf-8")
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(10 * (attempt + 1))

def save(results, now, data=DATA):
    day = now.date().isoformat()
    for period, repos in results.items():
        folder = data / "history" / period
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{day}.json").write_text(json.dumps(
            {"date": day, "updated_at": now.isoformat(timespec="seconds"), "repos": repos},
            ensure_ascii=False, indent=1), encoding="utf-8")
    index = {p: sorted((f.stem for f in (data / "history" / p).glob("*.json")), reverse=True) for p in PERIODS}
    (data / "index.json").write_text(json.dumps(index), encoding="utf-8")

def main():
    results = {}
    for period in PERIODS:
        results[period] = parse(fetch(period))
        if not results[period]:
            # Không ghi đè dữ liệu cũ bằng danh sách rỗng khi GitHub đổi giao diện.
            sys.exit(f"Không đọc được repo nào ở trang {period}; kiểm tra lại bộ parse.")
        print(period, len(results[period]))
        time.sleep(3)
    save(results, dt.datetime.now(VN))

if __name__ == "__main__":
    main()
