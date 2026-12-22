import datetime as dt, json, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import crawler

# HTML mẫu dựng theo cấu trúc trang Trending, không phải bản chụp thật.
ROW = """<article class="Box-row"><h2><a href="/{n}">{n}</a></h2><p>{d}</p>
<span itemprop="programmingLanguage">Python</span><a href="/{n}/stargazers">12,345</a>
<a href="/{n}/forks">67</a><span class="d-inline-block float-sm-right">890 stars today</span></article>"""

class CrawlerTest(unittest.TestCase):
    def test_parse(self):
        repo = crawler.parse(ROW.format(n="demo/agent", d="A coding agent"))[0]
        self.assertEqual((repo["name"], repo["stars"], repo["forks"], repo["gained"], repo["group"]),
                         ("demo/agent", 12345, 67, 890, "Coding agent"))

    def test_classify_non_agent(self):
        self.assertEqual(crawler.classify("demo/calc", "A calculator"), "Ngoài chủ đề agent")

    def test_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp)
            crawler.save({p: [] for p in crawler.PERIODS}, dt.datetime(2026, 1, 2, tzinfo=crawler.VN), data)
            self.assertEqual(json.loads((data / "index.json").read_text())["daily"], ["2026-01-02"])

if __name__ == "__main__":
    unittest.main()
