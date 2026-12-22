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
# Mẫu được dò trên tên repo + mô tả trước, topic sau (chữ thường).
GROUPS = [
    {"id": "security", "name": "Bảo mật & pentest",
     "about": "Kiểm thử xâm nhập, săn lỗi, quét lỗ hổng, kể cả lỗ hổng của chính model AI.",
     "pattern": r"pentest|penetration test|red[- ]team|bug ?hunt|vulnerab|exploit|\bctf\b|security (audit|scan)|malware|cybersecurity"},
    {"id": "trading", "name": "Tài chính & giao dịch",
     "about": "Agent phân tích thị trường, backtest chiến lược, giao dịch chứng khoán và crypto.",
     "pattern": r"trading|fintech|backtest|stock market|\bquant|crypto|portfolio|hedge fund"},
    {"id": "design", "name": "Thiết kế & video",
     "about": "Giao diện, design system, ảnh, video, phim và chuyển động làm bằng AI hoặc agent.",
     "pattern": r"design\.md|design system|\bui\b.*\b(generat|design)|video|film|image generat|motion|\bdiagram|face swap|deepfake"},
    {"id": "robotics", "name": "Robot & thị giác máy",
     "about": "Xe tự lái, robot, nhận diện hình ảnh, mô hình người 3D.",
     "pattern": r"robot|self-driving|autonomous driving|driver assist|perception|digital human|human models?|computer vision|\bslam\b|3d (model|reconstruct)"},
    {"id": "orchestration", "name": "Điều phối nhiều agent",
     "about": "Chạy song song, chia việc, quản lý cả đội agent cùng lúc.",
     "pattern": r"multi[- ]?agents?|orchestrat|swarm|fleet of|agent teams?|run .* agents? in parallel"},
    {"id": "memory", "name": "Bộ nhớ & ngữ cảnh",
     "about": "Bộ nhớ lâu dài, tiết kiệm context window, RAG, đồ thị tri thức.",
     "pattern": r"\bmemory\b|context window|context engineering|knowledge graph|\brag\b|retrieval"},
    {"id": "skills", "name": "Skill & plugin",
     "about": "Skill, plugin, subagent, prompt cài thêm để agent có sẵn làm giỏi một việc cụ thể.",
     "pattern": r"\bskills?\b|\bplugins?\b|subagents?|claude\.md|agents\.md|system prompts?|slash commands?"},
    {"id": "productivity", "name": "Trợ lý & năng suất",
     "about": "Ghi chú, biên bản họp, tìm kiếm, trợ lý cá nhân chạy bằng AI.",
     "pattern": r"personal assistant|notepad|note[- ]?tak|meeting|second brain|\bnotes?\b|email|calendar|social search"},
    {"id": "tools", "name": "Công cụ & MCP",
     "about": "MCP server, trình duyệt cho agent, cào web, biến phần mềm thành CLI cho agent dùng.",
     "pattern": r"\bmcp\b|model context protocol|browser|scrap|crawl|agent-native|computer[- ]use|sandbox|reverse engineer"},
    {"id": "learning", "name": "Học & kinh nghiệm",
     "about": "Hướng dẫn, best practice, tuyển tập kinh nghiệm dùng AI và agent.",
     "pattern": r"best practices?|tutorial|course|roadmap|guide|cookbook|handbook|from vibe coding"},
    {"id": "coding", "name": "Agent lập trình",
     "about": "Agent viết code, review code và app điều khiển Claude Code, Codex, Cursor...",
     "pattern": r"coding agents?|code agents?|claude code|\bcodex\b|opencode|cursor|gemini cli|\bharness|pair program|code review|terminal"},
    {"id": "framework", "name": "Framework xây agent",
     "about": "Thư viện, SDK để tự lập trình agent và ứng dụng LLM.",
     "pattern": r"(agent|llm) (framework|sdk|toolkit|platform)|(framework|sdk|toolkit|library) (for|to) (build|building)"},
    {"id": "models", "name": "Model & hạ tầng AI",
     "about": "Model, tinh chỉnh, huấn luyện, chỉnh sửa model và hạ tầng để chạy AI.",
     "pattern": r"language models?|fine-?tun|\btraining\b|inference|quantiz|\bweights\b|\bdiffusion\b|\bgpus?\b|\bcuda\b|distributed file system"},
]
# Nhóm cho repo không liên quan AI. Cùng cách dò như trên.
OTHER_GROUPS = [
    {"id": "learning-other", "name": "Tài liệu & awesome list",
     "about": "Sách, khoá học, lộ trình học, tuyển tập link hay.",
     "pattern": r"awesome|tutorial|roadmap|interview|course|\bbooks?\b|cheat ?sheet|\blearn"},
    {"id": "game", "name": "Game",
     "about": "Game, engine làm game, giả lập.",
     "pattern": r"\bgames?\b|minecraft|voxel|game engine|emulator|gamedev"},
    {"id": "web", "name": "Web & frontend",
     "about": "Framework CSS/JS, công cụ build, mọi thứ để làm web.",
     "pattern": r"\bcss\b|\bhtml\b|frontend|front-end|web framework|build tool|dev server|\breact\b|\bvue\b|svelte|next\.?js|responsive|website"},
    {"id": "desktop", "name": "Ứng dụng & hệ thống",
     "about": "App desktop, app nhắn tin, công cụ quản lý máy tính.",
     "pattern": r"task manager|desktop|client|\bwindows\b|macos|system monitor|native app|launcher|\bapp\b"},
    {"id": "devtools", "name": "Công cụ lập trình",
     "about": "CLI, database, trình biên dịch, DevOps.",
     "pattern": r"\bcli\b|database|compiler|devops|kubernetes|docker|\bgit\b|editor|\bide\b|terminal|linter|package manager|runtime"},
]
# Repo phải có dấu hiệu liên quan AI thì mới vào GROUPS; không thì vào OTHER_GROUPS.
AI_CONTEXT = (r"\bagents?\b|agentic|autonomous|\bharness|\bllms?\b|language models?|\bai\b|\bgpt\b|chatgpt|claude|anthropic|gemini|openai|"
              r"deepseek|qwen|ollama|copilot|cursor|\bcodex\b|\bmcp\b|vibe coding|machine learning|deep learning|"
              r"neural|deepfake|face swap|computer vision|perception|robotics|self-driving|driver assist")
AI_OTHER = {"id": "ai-other", "name": "AI & agent khác", "about": "Dự án AI hoặc agent không thuộc các nhóm trên."}
OTHER = {"id": "other", "name": "Khác", "about": "Repo ngoài AI chưa thuộc nhóm nào ở trên."}
# Nội dung người lớn luôn vào "Khác", để không lẫn vào nhóm như "Game".
ADULT = r"\badult\b|nsfw|hentai|成人"

def _match(groups, own, tags):
    # Tên và mô tả do tác giả viết là tín hiệu mạnh nhất; topic chỉ dùng khi chúng không khớp nhóm nào.
    for text in (own, tags):
        group = next((g["id"] for g in groups if re.search(g["pattern"], text)), None)
        if group:
            return group
    return None

def classify(name, desc, topics=()):
    own = f"{name.replace('-', ' ').replace('_', ' ')} {desc or ''}".lower()
    tags = " ".join(t.replace("-", " ") for t in topics or ()).lower()
    if re.search(ADULT, own):
        return OTHER["id"]
    if not re.search(AI_CONTEXT, f"{own} {tags}"):
        return _match(OTHER_GROUPS, own, tags) or OTHER["id"]
    return _match(GROUPS, own, tags) or AI_OTHER["id"]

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
    pick = lambda g, kind: {"id": g["id"], "name": g["name"], "about": g["about"], "kind": kind}
    groups = [pick(g, "ai") for g in GROUPS + [AI_OTHER]] + [pick(g, "other") for g in OTHER_GROUPS + [OTHER]]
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

# Giải thích tiếng Việt cho từng repo, lưu ở data/vi.json theo tên repo.
# Repo đã có giải thích thì giữ nguyên; repo mới chỉ được viết khi có ANTHROPIC_API_KEY.
VI_MODEL = "claude-opus-5-5"
VI_LIMIT = 30  # tối đa số repo mới mỗi lần chạy
VI_SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {"name": {"type": "string"}, "summary": {"type": "string"},
                       "use": {"type": "string"}, "who": {"type": "string"}},
        "required": ["name", "summary", "use", "who"], "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False,
}
VI_PROMPT = """Bạn viết phần giải thích tiếng Việt cho một trang web liệt kê repo đang trending trên GitHub, dành cho người Việt.
Với mỗi repo, viết ba trường bằng tiếng Việt tự nhiên, câu ngắn, giải thích thuật ngữ khi cần:
- summary: một câu nói repo là gì.
- use: một đến hai câu nói dùng để làm gì, điểm đáng chú ý. Repo về tấn công, deepfake hay nội dung nhạy cảm thì nhắc dùng có trách nhiệm.
- who: phù hợp với ai, một cụm ngắn.
Chỉ dựa vào thông tin được cho, không bịa tính năng. Giữ nguyên tên riêng và tên sản phẩm."""

def load_vi(data=DATA):
    path = data / "vi.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

def explain_new(results, vi, client=None, limit=VI_LIMIT):
    """Viết giải thích tiếng Việt cho repo chưa có trong vi. Trả về số repo được thêm."""
    missing = {}
    for repos in results.values():
        for r in repos:
            if r["name"] not in vi and r["name"] not in missing:
                missing[r["name"]] = {"name": r["name"], "description": r.get("description", ""),
                                      "language": r.get("language", ""), "topics": r.get("topics", [])}
    todo = list(missing.values())[:limit]
    if not todo:
        return 0
    if client is None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print(f"Bỏ qua giải thích tiếng Việt cho {len(todo)} repo mới: chưa có ANTHROPIC_API_KEY.")
            return 0
        import anthropic
        client = anthropic.Anthropic()
    try:
        response = client.beta.messages.create(
            model=VI_MODEL, max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": VI_SCHEMA}},
            system=VI_PROMPT,
            messages=[{"role": "user", "content": json.dumps(todo, ensure_ascii=False)}],
        )
        if response.stop_reason != "end_turn":
            print(f"Không lấy được giải thích tiếng Việt (stop_reason={response.stop_reason}).", file=sys.stderr)
            return 0
        text = next(b.text for b in response.content if b.type == "text")
        items = json.loads(text)["items"]
    except Exception as e:  # Tính năng phụ: lỗi ở đây không được làm hỏng lần cào dữ liệu.
        print(f"Lỗi khi viết giải thích tiếng Việt: {e}", file=sys.stderr)
        return 0
    added = 0
    for item in items:
        if item["name"] in missing and item["name"] not in vi:
            vi[item["name"]] = {k: item[k].strip() for k in ("summary", "use", "who")}
            added += 1
    return added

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
    vi = load_vi()
    added = explain_new(results, vi)
    if added:
        write_json(DATA / "vi.json", dict(sorted(vi.items())))
    print("Giải thích tiếng Việt mới:", added)

if __name__ == "__main__":
    main()
