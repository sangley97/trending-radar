#!/usr/bin/env python3
"""Cào github.com/trending (ngày, tuần, tháng), bổ sung số liệu từ GitHub API và lưu JSON.

- Danh sách và số sao tăng trong kỳ: lấy từ trang Trending (GitHub không có API cho trang này).
- Tổng sao, fork, ngôn ngữ, topic, license, ngày cập nhật: lấy từ API chính thức
  https://api.github.com/repos/{owner}/{repo}. Có biến GITHUB_TOKEN thì dùng để tăng giới hạn gọi API.
"""
import datetime as dt, json, os, pathlib, re, sys, time, urllib.error, urllib.request
from bs4 import BeautifulSoup

PERIODS = ("daily", "weekly", "monthly")
DATA = pathlib.Path(__file__).parent / "data"
VN = dt.timezone(dt.timedelta(hours=7))
USER_AGENT = "trending-radar (+github actions)"

# Bộ nhóm. Thứ tự là thứ tự ưu tiên: repo khớp nhóm nào trước thì vào nhóm đó.
# Mẫu được dò trên tên repo + mô tả + topic (chữ thường).
GROUPS = [
    {"id": "security", "name": "Bảo mật & pentest",
     "about": "Kiểm thử xâm nhập, săn lỗi, phân tích lỗ hổng bằng AI.",
     "pattern": r"pentest|penetration test|red[- ]team|bug ?hunt|vulnerab|exploit|\bctf\b|security (audit|scan)|malware"},
    {"id": "design", "name": "Thiết kế & media",
     "about": "Giao diện, design system, ảnh, video, phim làm bằng AI hoặc agent.",
     "pattern": r"design\.md|design system|\bui\b.*\b(generat|design)|video|film|image generat|motion graphic|\bdiagram"},
    {"id": "orchestration", "name": "Điều phối nhiều agent",
     "about": "Chạy song song, chia việc, quản lý cả đội agent.",
     "pattern": r"multi[- ]?agents?|orchestrat|swarm|fleet of|agent teams?|run .* agents? in parallel"},
    {"id": "memory", "name": "Bộ nhớ & ngữ cảnh",
     "about": "Bộ nhớ lâu dài, quản lý context window, RAG, đồ thị tri thức.",
     "pattern": r"\bmemory\b|context window|context engineering|knowledge graph|\brag\b|retrieval"},
    {"id": "skills", "name": "Skill & plugin",
     "about": "Skill, plugin, subagent, prompt cài thêm cho agent có sẵn.",
     "pattern": r"\bskills?\b|\bplugins?\b|subagents?|claude\.md|agents\.md|system prompts?|slash commands?"},
    {"id": "tools", "name": "Công cụ & MCP",
     "about": "MCP server, trình duyệt cho agent, cào web, CLI để agent dùng.",
     "pattern": r"\bmcp\b|model context protocol|browser|scrap|crawl|agent-native|computer[- ]use|sandbox"},
    {"id": "coding", "name": "Agent lập trình",
     "about": "Agent viết code, review code và công cụ điều khiển Claude Code, Codex, Cursor...",
     "pattern": r"coding agents?|code agents?|claude code|\bcodex\b|opencode|cursor|gemini cli|\bharness|pair program|code review|terminal"},
    {"id": "framework", "name": "Framework xây agent",
     "about": "Thư viện, SDK để tự lập trình agent và ứng dụng LLM.",
     "pattern": r"(agent|llm) (framework|sdk|toolkit|platform)|(framework|sdk|toolkit|library) (for|to) (build|building)"},
    {"id": "models", "name": "Model & hạ tầng AI",
     "about": "Model, tinh chỉnh, huấn luyện và hạ tầng để chạy AI.",
     "pattern": r"language models?|fine-?tun|\btraining\b|inference|quantiz|\bweights\b|\bdiffusion\b|\bgpus?\b|\bcuda\b|distributed file system"},
]
# Repo phải có dấu hiệu liên quan AI thì mới vào các nhóm trên; không thì là "Ngoài AI".
AI_CONTEXT = (r"\bagents?\b|agentic|autonomous|\bharness|\bllms?\b|language models?|\bai\b|\bgpt\b|chatgpt|claude|anthropic|gemini|openai|"
              r"deepseek|qwen|ollama|copilot|cursor|\bcodex\b|\bmcp\b|vibe coding|machine learning|deep learning|"
              r"neural|deepfake|face swap|computer vision|perception|robotics|self-driving|driver assist")
AI_OTHER = {"id": "ai-other", "name": "AI & agent khác", "about": "Dự án AI hoặc agent không thuộc các nhóm trên."}
OTHER = {"id": "other", "name": "Ngoài AI", "about": "Repo trending không liên quan đến AI."}

def classify(name, desc, topics=()):
    own = f"{name.replace('-', ' ').replace('_', ' ')} {desc or ''}".lower()
    tags = " ".join(t.replace("-", " ") for t in topics or ()).lower()
    if not re.search(AI_CONTEXT, f"{own} {tags}"):
        return OTHER["id"]
    # Tên và mô tả do tác giả viết là tín hiệu mạnh nhất; topic chỉ dùng khi chúng không khớp nhóm nào.
    for text in (own, tags):
        group = next((g["id"] for g in GROUPS if re.search(g["pattern"], text)), None)
        if group:
            return group
    return AI_OTHER["id"]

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
        repos.append({
            "rank": len(repos) + 1, "name": name, "description": text("p"),
            "language": text("[itemprop=programmingLanguage]"),
            "stars": number(text("a[href$='/stargazers']")),
            "forks": number(text("a[href$='/forks']")),
            "gained": number(text("span.float-sm-right")),
        })
    return repos

def get(url, headers=None, tries=3):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 422, 451) or attempt == tries - 1:
                raise
        except OSError:
            if attempt == tries - 1:
                raise
        time.sleep(10 * (attempt + 1))

def fetch_trending(period):
    return get(f"https://github.com/trending?since={period}")

def fetch_repo(name, token=None):
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return json.loads(get(f"https://api.github.com/repos/{name}", headers, tries=2))

def merge_api(repo, info):
    """Ghi đè số liệu trang Trending bằng số liệu API (chuẩn hơn), giữ nguyên số sao tăng trong kỳ."""
    owner = info.get("owner") or {}
    avatar = owner.get("avatar_url") or ""
    repo.update({
        "description": info.get("description") or repo["description"],
        "language": info.get("language") or repo["language"],
        "stars": info.get("stargazers_count", repo["stars"]),
        "forks": info.get("forks_count", repo["forks"]),
        "topics": info.get("topics") or [],
        "license": (info.get("license") or {}).get("spdx_id") or "",
        "homepage": info.get("homepage") or "",
        "created_at": info.get("created_at") or "",
        "pushed_at": info.get("pushed_at") or "",
        "archived": bool(info.get("archived")),
        "avatar": avatar if avatar.startswith("https://avatars.githubusercontent.com/") else "",
    })
    return repo

def enrich(results, token=None, fetch=fetch_repo):
    cache, failed = {}, 0
    for repos in results.values():
        for repo in repos:
            name = repo["name"]
            if name not in cache:
                try:
                    cache[name] = fetch(name, token)
                except (OSError, ValueError) as e:
                    cache[name] = None
                    failed += 1
                    print(f"API lỗi với {name}: {e}", file=sys.stderr)
            if cache[name]:
                merge_api(repo, cache[name])
            repo["group"] = classify(name, repo["description"], repo.get("topics"))
    return failed

def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

def save(results, now, data=DATA):
    day = now.date().isoformat()
    for period, repos in results.items():
        folder = data / "history" / period
        folder.mkdir(parents=True, exist_ok=True)
        write_json(folder / f"{day}.json", {"date": day, "updated_at": now.isoformat(timespec="seconds"), "repos": repos})
    write_index(data)

def write_index(data=DATA):
    index = {p: sorted((f.stem for f in (data / "history" / p).glob("*.json")), reverse=True) for p in PERIODS}
    (data / "index.json").write_text(json.dumps(index), encoding="utf-8")
    groups = [{k: g[k] for k in ("id", "name", "about")} for g in GROUPS] + [AI_OTHER, OTHER]
    write_json(data / "groups.json", groups)

def reclassify_history(data=DATA):
    """Phân nhóm lại toàn bộ dữ liệu cũ theo bộ nhóm hiện tại, để mọi ngày dùng cùng một bộ nhóm."""
    for path in sorted((data / "history").glob("*/*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for repo in payload.get("repos", []):
            group = classify(repo["name"], repo.get("description", ""), repo.get("topics"))
            if repo.get("group") != group:
                repo["group"], changed = group, True
        if changed:
            write_json(path, payload)

def main():
    results = {}
    for period in PERIODS:
        results[period] = parse(fetch_trending(period))
        if not results[period]:
            # Không ghi đè dữ liệu cũ bằng danh sách rỗng khi GitHub đổi giao diện.
            sys.exit(f"Không đọc được repo nào ở trang {period}; kiểm tra lại bộ parse.")
        print(period, len(results[period]))
        time.sleep(3)
    failed = enrich(results, os.environ.get("GITHUB_TOKEN"))
    print("API lỗi:", failed)
    save(results, dt.datetime.now(VN))
    reclassify_history()

if __name__ == "__main__":
    main()
