"""Runs monitor.py against a local mock of the okdata API with canned answers. No network, no real key."""
from __future__ import annotations

import csv
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timezone
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
os.environ["NO_PROXY"] = "*"

import monitor as tool  # noqa: E402
from mock_okdata import TEST_KEY, MockOkdata, error, ok  # noqa: E402

API = json.loads((FIXTURES / "api.json").read_text(encoding="utf-8"))
SUNDAY = datetime(2026, 11, 22, 0, 37, tzinfo=timezone.utc)  # 08:37 on Sunday 22 November in China
TUESDAY = datetime(2026, 11, 24, 0, 37, tzinfo=timezone.utc)
ARGS = ["--keyword", " 露营 ", "--keyword", "防晒", "--keyword", "CityWalk", "--keyword", "不存在的词", "--days", "21"]


class MonitorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.api = MockOkdata({"/v1/douyin/history/index_keyword": self.history,
                               "/v1/douyin/related/index_keywords": self.related,
                               "/v1/douyin/get/index_keyword_audience": self.audience})
        tool.API = self.api.url
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "data"

    def tearDown(self) -> None:
        self.api.close()
        self.tmp.cleanup()

    def history(self, query: dict) -> tuple:
        words = query["keywords"].split(",") if "keywords" in query else [query["keyword"]]
        found = {k.casefold(): k for k in API["history"]}
        items = [{"keyword": found[w.casefold()], "points": API["history"][found[w.casefold()]]}
                 for w in words if w.casefold() in found]
        return 200, ok(tool.HISTORY, items=items, amount="0.007")

    def related(self, query: dict) -> tuple:
        items = API["related"].get(f"{query['keyword'].casefold()}|{query['until']}")
        if items is None:
            return 404, error("not_found")
        return 200, ok(tool.RELATED, items=items, amount="0.0025")

    def audience(self, query: dict) -> tuple:
        item = API["audience"].get(f"{query['keyword'].casefold()}|{query['since']}|{query['until']}")
        if item is None:
            return 404, error("not_found")
        return 200, ok(tool.AUDIENCE, item=item, amount="0.0025")

    def run_tool(self, *argv: str, key: str = TEST_KEY, now: datetime = SUNDAY) -> tuple:
        os.environ["OKDATA_API_KEY"] = key
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = tool.main([*argv, "--out", str(self.out)], now=lambda: now)
        return code, out.getvalue(), err.getvalue()

    def csv_text(self, kind: str) -> str:
        return (self.out / tool.FILES[kind]).read_text(encoding="utf-8")

    def calls(self, path: str) -> list:
        return [r["query"] for r in self.api.paid() if r["path"].endswith(path)]

    def test_first_run_saves_the_index_and_two_weeks_of_related_words(self) -> None:
        code, out, log = self.run_tool(*ARGS)
        self.assertEqual(code, 4, log)  # one keyword is not in the index
        self.assertIn("not in the Douyin index: 不存在的词", log)
        self.assertEqual(out, (FIXTURES / "expected-report.txt").read_text(encoding="utf-8"))
        self.assertEqual(self.csv_text("index"), (FIXTURES / "expected-daily_index.csv").read_text(encoding="utf-8"))
        self.assertEqual(self.csv_text("related"),
                         (FIXTURES / "expected-related_words.csv").read_text(encoding="utf-8"))
        self.assertEqual(self.calls("/history/index_keyword"),
                         [{"keywords": "露营,防晒,CityWalk,不存在的词", "since": "2026-11-01", "until": "2026-11-21"}])
        related = [(q["keyword"], q["until"]) for q in self.calls("/related/index_keywords")]
        self.assertEqual(related, [(k, w) for k in ("露营", "防晒", "CityWalk") for w in ("2026-11-15", "2026-11-08")])
        self.assertIn("spent $0.022", log)  # 1 x $0.007 + 6 x $0.0025
        self.assertFalse((self.out / tool.FILES["audience"]).exists())

    def test_report_in_chinese_from_the_saved_files(self) -> None:
        self.run_tool(*ARGS)
        before = len(self.api.requests)
        code, out, log = self.run_tool("--report-only", "--lang", "zh", key="")
        self.assertEqual(code, 0, log)
        self.assertEqual(out, (FIXTURES / "expected-report-zh.txt").read_text(encoding="utf-8"))
        self.assertEqual(len(self.api.requests), before)  # nothing called, not even the catalog
        self.assertIn("https://okdata.online/zh/", tool.links("zh")[0])

    def test_a_second_run_in_the_same_week_only_reads_the_index(self) -> None:
        self.run_tool(*ARGS)
        index, related = self.csv_text("index"), self.csv_text("related")
        code, _, log = self.run_tool(*ARGS)
        self.assertEqual(code, 4, log)
        self.assertEqual(len(self.calls("/history/index_keyword")), 2)
        self.assertEqual(len(self.calls("/related/index_keywords")), 6)  # none new
        self.assertEqual((self.csv_text("index"), self.csv_text("related")), (index, related))
        self.assertIn("spent $0.007", log)

    def test_a_new_week_is_asked_for_once_and_waited_for_until_published(self) -> None:
        self.run_tool(*ARGS)
        code, out, log = self.run_tool(*ARGS, now=TUESDAY)
        self.assertEqual(code, 4, log)
        new_week = [(q["keyword"], q["until"]) for q in self.calls("/related/index_keywords")][6:]
        self.assertEqual(new_week, [("露营", "2026-11-22"), ("防晒", "2026-11-22"), ("CityWalk", "2026-11-22")])
        self.assertIn("none yet (a week is published early the next)", log)
        self.assertIn("· week of 2026-11-09 ·", out)  # the report keeps showing the last published week

    def test_audience(self) -> None:
        code, out, log = self.run_tool(*ARGS, "--audience")
        self.assertEqual(code, 4, log)
        self.assertEqual([q["keyword"] for q in self.calls("/get/index_keyword_audience")], ["露营", "防晒", "CityWalk"])
        self.assertIn("The Douyin index has no data for this keyword.", log)  # 防晒 has no audience in the mock
        self.assertIn("  露营 · week of 2026-11-09 · men 58% · age 31-40 35% · tier 3 cities 21% · interests fashion "
                      "180, cars 160, sports 158", out)
        self.assertIn("  CityWalk · week of 2026-11-09 · women 70%", out)
        rows = list(csv.DictReader(io.StringIO(self.csv_text("audience"))))
        self.assertEqual(rows[0], {"keyword": "CityWalk", "week_start": "2026-11-09", "week_end": "2026-11-15",
                                   "dimension": "gender", "segment": "女", "share": "0.7", "tgi": "130"})
        self.assertIn({"keyword": "露营", "week_start": "2026-11-09", "week_end": "2026-11-15",
                       "dimension": "city_tier", "segment": "港澳台城市", "share": "0.0001", "tgi": "55"}, rows)
        _, out, _ = self.run_tool("--report-only", "--keyword", "露营", "--lang", "zh", key="")
        self.assertIn("  露营 · 2026-11-09 这一周 · 男 58% · 31-40 岁 35% · 三线城市 21% · 兴趣 时尚 180、汽车 160、运动 158",
                      out)

    def test_csv_is_safe_for_spreadsheets(self) -> None:
        self.run_tool(*ARGS)
        rows = list(csv.DictReader(io.StringIO(self.csv_text("related"))))
        formula = next(r for r in rows if "SUM" in r["related_word"])
        self.assertEqual(formula["related_word"], "'=SUM(A1)")
        self.assertEqual(next(r for r in rows if r["related_word"] == "柴火炉")["relevance"], "0.000001")

    def test_dry_run_needs_no_key_and_calls_nothing_paid(self) -> None:
        code, out, log = self.run_tool(*ARGS, "--audience", "--dry-run", key="")
        self.assertEqual(code, 0, log)
        self.assertEqual(self.api.paid(), [])
        self.assertIn("plan: 13 call(s); at most $0.037", log)  # 1 index + 8 related + 4 audience
        self.assertFalse(self.out.exists())

    def test_live_catalog_prices_win(self) -> None:
        self.api.prices = {tool.HISTORY: "0.01", tool.RELATED: "0.002", tool.AUDIENCE: "0.002"}
        code, _, log = self.run_tool(*ARGS, "--dry-run", key="")
        self.assertEqual(code, 0)
        self.assertIn("at most $0.026", log)  # $0.01 + 8 x $0.002

    def test_a_price_listed_under_an_earlier_id_is_found(self) -> None:
        self.api.prices = {"douyin.renamed.index_keyword": "0.05"}
        self.api.previous = {"douyin.renamed.index_keyword": [tool.HISTORY]}
        caps = tool.Okdata(None).prices()
        self.assertEqual(caps[tool.HISTORY], Decimal("0.05"))
        self.assertEqual(caps[tool.RELATED], tool.PRICES[tool.RELATED])  # not in the catalog

    def test_over_budget_calls_nothing(self) -> None:
        code, _, log = self.run_tool(*ARGS, "--budget", "0.01")
        self.assertEqual(code, 3)
        self.assertIn("over the --budget of $0.01", log)
        self.assertEqual(self.api.paid(), [])

    def test_bad_key_stops_the_run(self) -> None:
        code, out, log = self.run_tool(*ARGS, key="okd_wrong")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("unauthorized", log)
        self.assertEqual(len(self.api.paid()), 1)  # stopped after the first call

    def test_missing_key(self) -> None:
        code, _, log = self.run_tool(*ARGS, key="")
        self.assertEqual(code, 2)
        self.assertIn("OKDATA_API_KEY is not set", log)

    def test_foreign_csv_is_refused_before_any_paid_call(self) -> None:
        self.out.mkdir(parents=True)
        (self.out / tool.FILES["index"]).write_text("a,b\n1,2\n", encoding="utf-8")
        code, _, log = self.run_tool(*ARGS)
        self.assertEqual(code, 1)
        self.assertIn("other columns", log)
        self.assertEqual(self.api.paid(), [])

    def test_retry_reuses_the_idempotency_key(self) -> None:
        answers = [(503, error("upstream_unavailable", retry="yes")), (200, ok(tool.HISTORY, items=[], amount="0.007"))]
        self.api.routes["/v1/douyin/history/index_keyword"] = lambda q: answers.pop(0)
        client = tool.Okdata(TEST_KEY, sleep=lambda s: None)
        client.call(tool.HISTORY, keyword="露营", since="2026-11-01", until="2026-11-21")
        keys = [r["headers"]["idempotency-key"] for r in self.api.paid()]
        self.assertEqual(len(keys), 2)
        self.assertEqual(keys[0], keys[1])
        self.assertEqual(client.spent, Decimal("0.007"))


class UnitTest(unittest.TestCase):
    def test_keywords(self) -> None:
        self.assertEqual(tool.keyword(" 防晒　霜 "), "防晒 霜")
        for bad in ("", "   ", "a,b", "露营，防晒", "长" * 51):
            with self.assertRaises(Exception):
                tool.keyword(bad)
        self.assertEqual(tool.unique(["CityWalk", "citywalk", "露营"]), ["CityWalk", "露营"])

    def test_needs_a_keyword_unless_report_only(self) -> None:
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            tool.parse_args([])
        self.assertEqual(tool.parse_args(["--report-only"]).keyword, [])

    def test_five_keywords_per_index_call(self) -> None:
        words = ["a", "b", "c", "d", "e", "f"]
        empty = {"index": [], "related": [], "audience": []}
        steps = [s for s in tool.plan_steps(words, 30, date(2026, 11, 22), empty, False) if s.kind == "index"]
        self.assertEqual([s.params.get("keywords") or s.params.get("keyword") for s in steps], ["a,b,c,d,e", "f"])
        self.assertEqual(steps[1].params, {"keyword": "f", "since": "2026-10-23", "until": "2026-11-21"})

    def test_weeks(self) -> None:
        self.assertEqual(tool.week_of(date(2026, 11, 22)), (date(2026, 11, 16), date(2026, 11, 22)))  # a Sunday
        self.assertEqual(tool.week_of(date(2026, 11, 23)), (date(2026, 11, 16), date(2026, 11, 22)))  # a Monday
        self.assertEqual(tool.week_of(date(2026, 11, 21)), (date(2026, 11, 9), date(2026, 11, 15)))

    def test_trailing_days_without_data_are_left_for_a_later_run(self) -> None:
        points = [{"date": "2026-11-19T00:00:00Z", "search_index": 0, "composite_index": 5},
                  {"date": "2026-11-20T00:00:00Z", "search_index": 0, "composite_index": 0},
                  {"date": "2026-11-21T00:00:00Z", "search_index": None}]
        rows, missing = tool.index_rows({"data": {"items": [{"keyword": "x", "points": points}]}}, ("X", "y"))
        self.assertEqual(rows, [{"keyword": "X", "date": "2026-11-19", "search_index": 0, "composite_index": 5}])
        self.assertEqual(missing, ["y"])

    def test_numbers(self) -> None:
        self.assertEqual([tool.percent(Fraction(x)) for x in ("1/5", "-1/3", "1/2000", "-1/20000")],
                         ["+20.0%", "-33.3%", "+0.1%", "0.0%"])
        self.assertEqual([tool.short(n, "en") for n in (999, 45678, 999999, 1234567)], ["1k", "45.7k", "1m", "1.2m"])
        self.assertEqual([tool.short(n, "zh") for n in (9000, 1234567, 312000000)], ["9000", "123.5万", "3.1亿"])


if __name__ == "__main__":
    unittest.main()
