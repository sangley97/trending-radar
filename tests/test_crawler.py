import datetime as dt, json, pathlib, sys, tempfile, types, unittest, unittest.mock
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import crawler

# HTML mẫu dựng theo cấu trúc trang Trending, không phải bản chụp thật.
ROW = """<article class="Box-row"><h2><a href="/{n}">{n}</a></h2><p>{d}</p>
<span itemprop="programmingLanguage">Python</span><a href="/{n}/stargazers">12,345</a>
<a href="/{n}/forks">67</a><span class="d-inline-block float-sm-right">890 stars today</span></article>"""

# Mô tả lấy từ các repo trending thật (12/2026).
CASES = [
    ("BaaRai/ARTEX", "ARTEX: AI autonomous penetration testing system. Self-hosted, model-agnostic.", "security"),
    ("VoltAgent/awesome-design-md", "A collection of DESIGN.md files analysis by popular brand design systems. "
     "Drop one into your project and let coding agents generate a matching UI.", "design"),
    ("stablyai/orca", "Orca lets you run a fleet of bots with your own subscription (e.g. Claude Code, Codex).", "orchestration"),
    ("mksglu/context-mode", "Free, local plugin that keeps tool output out of your coding agent's context window.", "memory"),
    ("anthropics/skills", "Public repository for Agent Skills", "skills"),
    ("cursor/plugins", "Cursor plugin specification and official plugins", "skills"),
    ("NVIDIA/NOCA", "NVIDIA Open Computer Agent (NOCA): a computer-use agent and CLI for desktop, browser.", "tools"),
    ("pingdotgg/t3code", "The best way to control Claude Code, Codex and more from any computer or phone", "coding"),
    ("p-e-w/heretic", "Training-free language model modification: Remove censorship, suppress slop.", "models"),
    ("HKUDS/Vibe-Trading", "Vibe-Trading: Your Personal Trading Agent", "trading"),
    ("commaai/openpilot", "openpilot is an operating system for robotics. Currently, it upgrades the driver assistance system.", "robotics"),
    ("fastrepl/anarlog", "Open-source, local-first AI notepad for private meetings.", "productivity"),
    ("shanraisshan/claude-code-best-practice", "from vibe coding to agentic engineering - practice makes claude perfect", "learning"),
    ("vitejs/vite", "Next generation frontend tooling. It's fast!", "web"),
    ("horizon-rust/horizon", "Minecraft 26.3 rewritten in Rust.", "game"),
    ("Ray-lea/Argus", "A modern task manager for Windows, built with Rust and GPUI Kit.", "desktop"),
    ("someone/adult-app", "Cross-platform adult content client for images, videos and game resources", "other"),
    ("someone/thing", "Something new and shiny.", "other"),
]

class CrawlerTest(unittest.TestCase):
    def test_parse(self):
        repo = crawler.parse(ROW.format(n="demo/agent", d="A coding agent"))[0]
        self.assertEqual((repo["rank"], repo["name"], repo["stars"], repo["forks"], repo["gained"]),
                         (1, "demo/agent", 12345, 67, 890))

    def test_parse_skips_bad_links(self):
        html = ROW.format(n="demo/ok", d="") + ROW.format(n="login?return_to=x", d="")
        self.assertEqual([r["name"] for r in crawler.parse(html)], ["demo/ok"])

    def test_classify_real_repos(self):
        for name, desc, group in CASES:
            with self.subTest(name=name):
                self.assertEqual(crawler.classify(name, desc), group)

    def test_classify_uses_topics(self):
        self.assertEqual(crawler.classify("demo/x", "A tool", ["mcp-server", "llm"]), "tools")

    def test_every_group_has_a_unique_id(self):
        ids = [g["id"] for g in crawler.GROUPS + crawler.OTHER_GROUPS] + [crawler.AI_OTHER["id"], crawler.OTHER["id"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_enrich_prefers_api_numbers_and_keeps_gained(self):
        results = {p: [{"rank": 1, "name": "demo/agent", "description": "", "language": "",
                        "stars": 1, "forks": 1, "gained": 50}] for p in crawler.PERIODS}
        info = {"description": "An MCP server for agents", "language": "Go", "stargazers_count": 999,
                "forks_count": 9, "topics": ["mcp"], "license": {"spdx_id": "MIT"}, "archived": False,
                "owner": {"avatar_url": "https://avatars.githubusercontent.com/u/1?v=4"}}
        calls = []
        failed = crawler.enrich(results, fetch=lambda name, token: calls.append(name) or info)
        repo = results["daily"][0]
        self.assertEqual((failed, len(calls)), (0, 1))  # mỗi repo chỉ gọi API một lần
        self.assertEqual((repo["stars"], repo["gained"], repo["license"], repo["group"]), (999, 50, "MIT", "tools"))

    def test_enrich_keeps_page_data_when_api_fails(self):
        results = {"daily": [{"rank": 1, "name": "demo/x", "description": "A coding agent", "language": "Go",
                              "stars": 5, "forks": 1, "gained": 2}]}
        def boom(name, token):
            raise OSError("rate limited")
        self.assertEqual(crawler.enrich(results, fetch=boom), 1)
        self.assertEqual((results["daily"][0]["stars"], results["daily"][0]["group"]), (5, "coding"))

    def test_rejects_unexpected_avatar_host(self):
        repo = crawler.merge_api({"description": "", "language": "", "stars": 0, "forks": 0},
                                 {"owner": {"avatar_url": "https://evil.example/a.png"}})
        self.assertEqual(repo["avatar"], "")

    def test_save_and_reclassify(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp)
            old = [{"rank": 1, "name": "anthropics/skills", "description": "Public repository for Agent Skills",
                    "group": "Skill & cấu hình"}]
            crawler.save({p: old for p in crawler.PERIODS}, dt.datetime(2026, 1, 2, tzinfo=crawler.VN), data)
            crawler.reclassify_history(data)
            day = json.loads((data / "history" / "daily" / "2026-01-02.json").read_text(encoding="utf-8"))
            self.assertEqual(day["repos"][0]["group"], "skills")
            self.assertEqual(json.loads((data / "index.json").read_text())["daily"], ["2026-01-02"])
            groups = json.loads((data / "groups.json").read_text(encoding="utf-8"))
            self.assertEqual(groups[-1]["id"], "other")
            kinds = {g["id"]: g["kind"] for g in groups}
            self.assertEqual((kinds["skills"], kinds["ai-other"], kinds["web"]), ("ai", "ai", "other"))

    def test_explain_new_only_asks_for_missing_repos(self):
        results = {"daily": [{"name": "a/known", "description": "x"}, {"name": "b/new", "description": "An agent"}],
                   "weekly": [{"name": "b/new", "description": "An agent"}]}
        vi = {"a/known": {"summary": "cũ", "use": "", "who": ""}}
        reply = {"items": [{"name": "b/new", "summary": " Một agent. ", "use": "Làm việc.", "who": "Mọi người."},
                           {"name": "c/invented", "summary": "?", "use": "?", "who": "?"}]}
        client = FakeClient(json.dumps(reply, ensure_ascii=False))
        self.assertEqual(crawler.explain_new(results, vi, client), 1)
        sent = json.loads(client.calls[0]["messages"][0]["content"])
        self.assertEqual([r["name"] for r in sent], ["b/new"])  # mỗi repo hỏi một lần, bỏ repo đã có
        self.assertEqual(vi["b/new"]["summary"], "Một agent.")
        self.assertNotIn("c/invented", vi)  # không nhận repo không được hỏi
        self.assertEqual(vi["a/known"]["summary"], "cũ")

    def test_explain_new_survives_errors_and_refusals(self):
        results = {"daily": [{"name": "b/new", "description": ""}]}
        self.assertEqual(crawler.explain_new(results, {}, FakeClient(error=OSError("down"))), 0)
        self.assertEqual(crawler.explain_new(results, {}, FakeClient("{}", stop="refusal")), 0)

    def test_explain_new_skips_without_key(self):
        results = {"daily": [{"name": "b/new", "description": ""}]}
        with unittest.mock.patch.dict("os.environ", {}, clear=True):
            self.assertEqual(crawler.explain_new(results, {}), 0)

class FakeClient:
    """Giả lập anthropic.Anthropic() đủ cho explain_new."""
    def __init__(self, text="", stop="end_turn", error=None):
        self.calls, outer = [], self
        class Messages:
            def create(self, **kw):
                outer.calls.append(kw)
                if error:
                    raise error
                block = types.SimpleNamespace(type="text", text=text)
                return types.SimpleNamespace(stop_reason=stop, content=[block])
        self.beta = types.SimpleNamespace(messages=Messages())

if __name__ == "__main__":
    unittest.main()
