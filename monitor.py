#!/usr/bin/env python3
"""Track Douyin keywords in the Douyin index (巨量算数): daily search and composite index, related words, audience.

Each run keeps the daily index of your keywords in <out>/daily_index.csv (one row per keyword per day), saves their
related words once a week to related_words.csv (and with --audience who searches for them to audience.csv), then
reports which keywords rose or fell most over the last 7 days against the 7 before, and the new related words.

Data comes from the okdata API (https://okdata.online/?src=gh-douyin-keyword-trends): $0.007 per call for up to
five keywords, $0.0025 per keyword for related words or audience. Python 3.9+, standard library only. The key goes
in the OKDATA_API_KEY environment variable.

    python3 monitor.py --keyword 露营 --keyword 防晒 --keyword 瑞幸
    python3 monitor.py --keyword 露营 --audience --lang zh --dry-run
    python3 monitor.py --report-only --lang zh
"""
from __future__ import annotations

import argparse
import csv
import http.client
import json
import os
import re
import sys
import time
import unicodedata
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Set, Tuple
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

VERSION = "0.1.0"
SOURCE = "gh-douyin-keyword-trends"
API = os.environ.get("OKDATA_BASE_URL", "https://api.okdata.online").rstrip("/")
HISTORY = "douyin.history.index_keyword"
RELATED = "douyin.related.index_keywords"
AUDIENCE = "douyin.get.index_keyword_audience"
# Fallback prices (USD) if the free catalog cannot be read; the live catalog wins.
PRICES = {HISTORY: Decimal("0.007"), RELATED: Decimal("0.0025"), AUDIENCE: Decimal("0.0025")}
BATCH = 5  # keywords per index call
FIELDS = {
    "index": ["keyword", "date", "search_index", "composite_index"],
    "related": ["keyword", "week_start", "week_end", "relation", "rank", "related_word", "relevance", "search_index",
                "composite_index"],
    "audience": ["keyword", "week_start", "week_end", "dimension", "segment", "share", "tgi"],
}
FILES = {"index": "daily_index.csv", "related": "related_words.csv", "audience": "audience.csv"}
RELATIONS = {"query": "searched_together", "posts": "in_videos"}
DIMENSIONS = ("gender", "age", "city_tier", "province", "city", "interest")
CHINA = timezone(timedelta(hours=8))
WINDOW = 7  # days in each half of the report's comparison
MIN_DAYS = 4  # a 7-day window with fewer days of data is not compared
WEEK_LAG_DAYS = 2  # related words come by the week and are published early the next; ask from Tuesday
MIN_INTEREST_SHARE = 0.02  # interests smaller than this are not listed in the report
INTERESTS_SHOWN = 3
DEFAULT_DAYS, MIN_DAYS_BACK, MAX_DAYS_BACK = 90, 14, 365
KEYWORD_LIMIT = 50
WORD_LIMIT = 50
# Errors that every later call would hit too, so the run stops instead of trying the next call.
STOP_CODES = {"unauthorized", "insufficient_balance", "key_budget_exceeded", "cost_cap_exceeded", "key_scope_denied",
              "account_suspended", "budget_reached"}
RETRY_STATUSES = {429, 500, 502, 503, 504}
WHITESPACE = re.compile("[\t\n\v\f\r    　]+")
DAY = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}")
INTEGER = re.compile(r"-?[0-9]+")
AMOUNT = re.compile(r"[0-9]+(\.[0-9]+)?")

Rows = List[Dict[str, Any]]
Week = Tuple[date, date]

TEXT = {
    "en": {
        "title": "Douyin keyword trends (Douyin index, 巨量算数), data through {through} China time",
        "no_data": "No data yet. Run it with --keyword first.",
        "trend_head": "Last 7 days vs the 7 days before (daily averages):",
        "columns": ("keyword", "search index", "change", "composite index", "change"),
        "compared": "  compared: {a} to {b} vs {c} to {d}",
        "through": "(through {date})",
        "too_short": "not enough days yet",
        "missing": "no data (the Douyin index may not cover this word)",
        "related_head": "New related words in the latest published week (not related the week before), each with "
                        "its own search index:",
        "related_line": "  {keyword} · week of {week} · {new} new of {total}",
        "first_week": "  {keyword} · week of {week} · first week saved; new words show from next week",
        "no_new": "  {keyword} · week of {week} · no new words",
        "searched_together": "searched together",
        "in_videos": "in videos",
        "group": "    {label}: {words}",
        "more": " · and {n} more",
        "audience_head": "Who searches (share of the audience; interests by TGI, over 100 = more interested than "
                         "the average Douyin user):",
        "audience_line": "  {keyword} · week of {week} · {parts}",
        "interests": "interests {list}",
        "list_sep": ", ",
        "age": "age {label}",
    },
    "zh": {
        "title": "抖音关键词热度（巨量算数），数据截至 {through}（中国时间）",
        "no_data": "还没有数据，先带上 --keyword 跑一次。",
        "trend_head": "近 7 天对比前 7 天（日均）：",
        "columns": ("关键词", "搜索指数", "变化", "综合指数", "变化"),
        "compared": "  对比区间：{a} 至 {b}，对比 {c} 至 {d}",
        "through": "（数据到 {date}）",
        "too_short": "天数还不够",
        "missing": "没有数据（巨量算数可能没收录这个词）",
        "related_head": "最新一周新出现的相关词（前一周不在相关词里），词后是它自己的搜索指数：",
        "related_line": "  {keyword} · {week} 这一周 · 新出现 {new} 个，共 {total} 个",
        "first_week": "  {keyword} · {week} 这一周 · 第一周的数据已存下，下周起列出新出现的词",
        "no_new": "  {keyword} · {week} 这一周 · 没有新出现的词",
        "searched_together": "一起搜索",
        "in_videos": "视频同现",
        "group": "    {label}：{words}",
        "more": " · 另有 {n} 个",
        "audience_head": "搜索人群（占比；兴趣按 TGI 排，高于 100 表示比抖音平均用户更感兴趣）：",
        "audience_line": "  {keyword} · {week} 这一周 · {parts}",
        "interests": "兴趣 {list}",
        "list_sep": "、",
        "age": "{label} 岁",
    },
}
# English names for the audience segments the Douyin index labels in Chinese; anything else stays as it is.
SEGMENTS_EN = {
    "男": "men", "女": "women", "一线城市": "tier 1 cities", "新一线城市": "new tier 1 cities",
    "二线城市": "tier 2 cities", "三线城市": "tier 3 cities", "四线城市": "tier 4 cities", "五线城市": "tier 5 cities",
    "港澳台城市": "Hong Kong, Macau, Taiwan", "时尚": "fashion", "美食": "food", "旅行": "travel", "运动": "sports",
    "文化教育": "education", "创意": "creative", "拍摄": "photography", "动植物": "animals and plants",
    "演绎": "acting", "汽车": "cars", "生活": "lifestyle", "亲子": "parenting", "影视": "film and TV",
    "二次元": "anime", "舞蹈": "dance", "音乐": "music", "游戏": "games", "科技": "tech", "情感": "relationships",
    "新闻": "news", "农村": "rural life", "军政法警": "military and law", "医疗": "health", "金融": "finance",
    "其他": "other",
}


def links(lang: str) -> Tuple[str, str]:
    prefix = "/zh" if lang == "zh" else ""
    return (f"https://okdata.online{prefix}/signup/?src={SOURCE}", f"https://okdata.online{prefix}/console/?src={SOURCE}")


class ApiError(Exception):
    def __init__(self, code: str, message: str, *, charged: Optional[bool] = False, retry: str = "no",
                 retry_after: Optional[float] = None, amount: Any = None) -> None:
        super().__init__(f"{code}: {message}")
        self.code, self.charged, self.retry, self.retry_after = code, charged, retry, retry_after
        self.amount = amount


class OutputError(Exception):
    """A CSV cannot be used: other columns, or not a writable file."""


class Okdata:
    """The three okdata calls this script needs, with safe retries and a hard spending cap."""

    def __init__(self, key: Optional[str], budget: Optional[Decimal] = None,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.key = key
        self.budget = budget
        self.sleep = sleep
        self.spent = Decimal("0")
        self.caps = dict(PRICES)

    def _headers(self, idempotency_key: Optional[str]) -> Dict[str, str]:
        headers = {"Accept": "application/json", "User-Agent": f"{SOURCE}/{VERSION} (python)"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def prices(self) -> Dict[str, Decimal]:
        """Current prices from the free catalog (no key needed); the built-in table if it cannot be read."""
        try:
            data = request_json(f"{API}/v1/catalog", self._headers(None), self.sleep)["data"]
            live = {name: dollars(e.get("maxCharge")) for e in data["endpoints"]
                    for name in [e["id"], *(e.get("previousIds") or [])]}
            self.caps = {k: live.get(k) or v for k, v in PRICES.items()}
        except (ApiError, KeyError, TypeError, AttributeError):
            self.caps = dict(PRICES)
        return self.caps

    def call(self, endpoint: str, **params: Any) -> Dict[str, Any]:
        cap = self.caps.get(endpoint, Decimal("0"))
        if self.budget is not None and self.spent + cap > self.budget:
            raise ApiError("budget_reached", f"the next call could cost ${usd(cap)} and pass the --budget of "
                                             f"${usd(self.budget)}")
        query = urlencode({k: v for k, v in params.items() if v is not None})
        url = f"{API}/v1/{endpoint.replace('.', '/')}?{query}"
        try:
            body = request_json(url, self._headers(str(uuid.uuid4())), self.sleep)
        except ApiError as err:
            if err.charged is True:  # keep the spend in step with the amount the API reports
                self.spent += dollars(err.amount) or Decimal("0")
            raise
        self.spent += dollars(((body.get("meta") or {}).get("billing") or {}).get("amount")) or Decimal("0")
        return body


def _http_error(exc: HTTPError) -> ApiError:
    try:
        body = json.loads(exc.read().decode("utf-8"))
    except (ValueError, OSError, http.client.HTTPException):  # not JSON, or the body was cut off
        body = None
    if isinstance(body, dict) and "code" in body:
        return ApiError(str(body["code"]), str(body.get("message")), charged=body.get("charged", False),
                        retry=str(body.get("retry", "no")), retry_after=body.get("retry_after_seconds"),
                        amount=body.get("amount"))
    return ApiError(f"http_{exc.code}", str(exc.reason), charged=None,
                    retry="yes" if exc.code in RETRY_STATUSES else "no")


def request_json(url: str, headers: Dict[str, str], sleep: Callable[[float], None] = time.sleep) -> Dict[str, Any]:
    """GET with up to 2 retries that reuse the same Idempotency-Key, so a lost answer is replayed instead of run
    twice. After a lost answer the call may still be running on the server, so a rate_limited reply is waited out."""
    retries, waits, ambiguous = 0, 0, False
    while True:
        try:
            with urlopen(Request(url, headers=headers), timeout=90) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            if isinstance(body, dict) and body.get("code") == "ok":
                return body
            err = (ApiError(str(body.get("code")), str(body.get("message"))) if isinstance(body, dict)
                   else ApiError("bad_response", "unexpected answer", charged=None, retry="same_key"))
        except HTTPError as exc:
            err = _http_error(exc)
        except (OSError, ValueError, http.client.HTTPException) as exc:  # network, timeout, cut-off or non-JSON
            err = ApiError("connection_error", str(exc), charged=None, retry="same_key")
        ambiguous = ambiguous or err.charged is None
        if ambiguous and err.code == "rate_limited" and waits < 5:
            waits += 1
            sleep(_wait(err.retry_after, 1.0))
            continue
        if err.retry not in ("yes", "same_key") or retries == 2:
            if ambiguous and err.charged is False:
                err.charged = None  # an earlier attempt may still finish
            raise err
        sleep(_wait(err.retry_after, 2.0 ** retries))
        retries += 1


def _wait(value: Any, default: float) -> float:
    """Seconds to sleep: the server's hint if it is a sane number, capped at 30."""
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return default
    return min(max(seconds, 0.0), 30.0)


def use_utf8() -> None:
    """Chinese keywords in and out, also on Windows consoles and pipes."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace" if stream is sys.stderr else "strict")


def dollars(value: Any) -> Optional[Decimal]:
    """An amount from the API ("0.02", 0.02 or 1e-8) as a Decimal; None if it is not a sane amount."""
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return amount if amount.is_finite() and amount >= 0 else None


def usd(amount: Decimal) -> str:
    """0.020 -> "0.02", 1.50 -> "1.5"."""
    return format(amount.normalize(), "f")


def charged(err: ApiError) -> str:
    return {True: "yes", False: "no"}.get(err.charged, "unknown")  # type: ignore[arg-type]


def cell(value: Any) -> Any:
    """Text that starts like a spreadsheet formula gets a leading ' so Excel shows it instead of running it."""
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def clip(text: Any, limit: int) -> str:
    """One line, at most `limit` characters, with … where it was cut."""
    line = str(text or "").encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    line = WHITESPACE.sub(" ", line).strip(" ")
    return line if len(line) <= limit else line[: limit - 1].rstrip(" ") + "…"


def numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value  # not NaN


def whole(value: Any) -> Optional[int]:
    """An index value from the API as an int; None when there is none."""
    return int(round(value)) if numeric(value) else None


def decimals(value: Any, places: int) -> str:
    """0.0864929 -> "0.086493" at 6 places; never 1e-06 notation; empty when it is not a number."""
    if not numeric(value):
        return ""
    text = format(value, f".{places}f").rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def number(value: Any) -> Optional[int]:
    return int(value) if value is not None and INTEGER.fullmatch(str(value)) else None


def ratio(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def width(text: str) -> int:
    """Columns the text takes in a terminal: Chinese characters take two."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def week_of(day: date) -> Week:
    """The Monday-to-Sunday week that ends on the last Sunday on or before `day`."""
    end = day - timedelta(days=(day.weekday() + 1) % 7)
    return end - timedelta(days=6), end


# --- the plan ----------------------------------------------------------------------------------------------------

class Step(NamedTuple):
    kind: str  # index, related or audience
    endpoint: str
    params: Dict[str, str]
    keywords: Tuple[str, ...]
    span: Week  # the days asked for (index) or the week (related, audience)

    def label(self) -> str:
        return f"{self.kind} {', '.join(self.keywords)} · {self.span[0]} to {self.span[1]}"


def group(rows: Rows) -> Dict[str, Rows]:
    """keyword (case-folded) -> its rows."""
    found: Dict[str, Rows] = {}
    for r in rows:
        found.setdefault(str(r["keyword"]).casefold(), []).append(r)
    return found


def stored_weeks(rows: Rows) -> Dict[str, Set[str]]:
    return {k: {str(r["week_start"]) for r in rs} for k, rs in group(rows).items()}


def plan_steps(keywords: List[str], days: int, today: date, tables: Dict[str, Rows], audience: bool) -> List[Step]:
    """One index call per five keywords; related words once a week per keyword (and the week before, the first
    time, so new words show at once); the audience once a week per keyword when asked for."""
    until = today - timedelta(days=1)
    span = (until - timedelta(days=days - 1), until)
    steps = []
    for i in range(0, len(keywords), BATCH):
        batch = tuple(keywords[i:i + BATCH])
        params = {"keyword": batch[0]} if len(batch) == 1 else {"keywords": ",".join(batch)}
        params.update(since=span[0].isoformat(), until=span[1].isoformat())
        steps.append(Step("index", HISTORY, params, batch, span))
    week = week_of(today - timedelta(days=WEEK_LAG_DAYS))
    before = (week[0] - timedelta(days=7), week[1] - timedelta(days=7))
    related, seen = stored_weeks(tables["related"]), stored_weeks(tables["audience"])
    for k in keywords:
        have = related.get(k.casefold(), set())
        if week[0].isoformat() not in have:
            wanted = [week] + ([before] if before[0].isoformat() not in have else [])
            steps += [Step("related", RELATED, {"keyword": k, "until": w[1].isoformat()}, (k,), w) for w in wanted]
    for k in keywords if audience else []:
        if week[0].isoformat() not in seen.get(k.casefold(), set()):
            params = {"keyword": k, "since": week[0].isoformat(), "until": week[1].isoformat()}
            steps.append(Step("audience", AUDIENCE, params, (k,), week))
    return steps


# --- turning answers into rows -----------------------------------------------------------------------------------

def index_rows(body: Dict[str, Any], batch: Tuple[str, ...]) -> Tuple[Rows, List[str]]:
    """Rows for the keywords the index covers, and the keywords it left out. Trailing days without a value (the
    index publishes a day or two late) are dropped, so a later run fills them in."""
    wanted = {k.casefold(): k for k in batch}
    rows: Rows = []
    found: Set[str] = set()
    for item in (body.get("data") or {}).get("items") or []:
        name = wanted.get(str(item.get("keyword") or "").casefold())
        if name is None:
            continue
        points = [(str(p.get("date") or "")[:10], whole(p.get("search_index")), whole(p.get("composite_index")))
                  for p in item.get("points") or [] if DAY.match(str(p.get("date") or ""))]
        while points and not (points[-1][1] or points[-1][2]):
            points.pop()
        found.add(name)
        rows += [{"keyword": name, "date": d, "search_index": s, "composite_index": c} for d, s, c in points]
    return rows, [k for k in batch if k not in found]


def related_rows(body: Dict[str, Any], keyword: str, week: Week) -> Rows:
    return [{"keyword": keyword, "week_start": week[0].isoformat(), "week_end": week[1].isoformat(),
             "relation": RELATIONS.get(str(item.get("relation")), clip(item.get("relation"), WORD_LIMIT)),
             "rank": whole(item.get("rank")), "related_word": clip(item.get("keyword"), WORD_LIMIT),
             "relevance": decimals(item.get("relevance"), 6), "search_index": whole(item.get("search_index")),
             "composite_index": whole(item.get("composite_index"))}
            for item in (body.get("data") or {}).get("items") or []]


def audience_rows(body: Dict[str, Any], keyword: str, week: Week) -> Rows:
    item = (body.get("data") or {}).get("item") or {}
    return [{"keyword": keyword, "week_start": week[0].isoformat(), "week_end": week[1].isoformat(),
             "dimension": dimension, "segment": clip(seg.get("label"), WORD_LIMIT),
             "share": decimals(seg.get("share"), 4), "tgi": decimals(seg.get("tgi"), 1)}
            for dimension in DIMENSIONS for seg in item.get(dimension) or [] if isinstance(seg, dict)]


# --- the CSV files -----------------------------------------------------------------------------------------------

def read_table(path: Path, fields: List[str]) -> Rows:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:  # -sig: also reads a file a spreadsheet saved
        reader = csv.DictReader(f, restval="")
        if reader.fieldnames != fields:
            raise OutputError(f"{path} has other columns than this script writes; use another --out")
        return list(reader)


def check_writable(path: Path) -> None:
    """Fail before any paid call if a CSV could not be written afterwards."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not path.is_file():
        raise OutputError(f"{path} is not a file")
    if not os.access(path if path.exists() else path.parent, os.W_OK):
        raise OutputError(f"{path} is not writable")


def write_table(path: Path, fields: List[str], rows: Rows) -> None:
    """Write the whole file to a temporary file first, so an interrupted run never leaves half a CSV."""
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows({k: "" if row.get(k) is None else cell(row[k]) for k in fields} for row in rows)
    os.replace(temporary, path)


def merge(kind: str, old: Rows, new: Rows) -> Rows:
    """New rows replace old ones for the same keyword and day (index) or keyword and week (related, audience).
    Sorted by keyword, then by day or week; within a week the API's order is kept."""
    field = "date" if kind == "index" else "week_start"

    def key(r: Dict[str, Any]) -> Tuple[str, str]:
        return str(r["keyword"]).casefold(), str(r[field])

    replaced = {key(r) for r in new}
    kept = [r for r in old if key(r) not in replaced] + [{k: cell(v) for k, v in r.items()} for r in new]
    return sorted(kept, key=key)


# --- the report --------------------------------------------------------------------------------------------------

class Trend(NamedTuple):
    last: date
    average: int
    search: Optional[Fraction]  # change of the daily average, None when the week before was all zero
    composite_average: Optional[int]
    composite: Optional[Fraction]


def averages(points: List[Tuple[date, Optional[int]]], first: date, last: date) -> Optional[Tuple[int, int]]:
    """(sum, days) of the values between first and last, or None with fewer than MIN_DAYS days."""
    values = [v for d, v in points if first <= d <= last and v is not None]
    return (sum(values), len(values)) if len(values) >= MIN_DAYS else None


def change(now: Tuple[int, int], before: Tuple[int, int]) -> Optional[Fraction]:
    return Fraction(now[0] * before[1], before[0] * now[1]) - 1 if before[0] > 0 else None


def trend(rows: Rows) -> Optional[Trend]:
    """The last 7 days with data against the 7 before them, for one keyword's rows."""
    search = sorted(((date.fromisoformat(r["date"]), number(r["search_index"])) for r in rows), key=lambda p: p[0])
    composite = [(date.fromisoformat(r["date"]), number(r["composite_index"])) for r in rows]
    days = [d for d, v in search if v is not None]
    if not days:
        return None
    last = days[-1]
    halves = ((last - timedelta(days=WINDOW - 1), last),
              (last - timedelta(days=2 * WINDOW - 1), last - timedelta(days=WINDOW)))
    now, before = averages(search, *halves[0]), averages(search, *halves[1])
    if now is None or before is None:
        return None
    c_now, c_before = averages(composite, *halves[0]), averages(composite, *halves[1])
    c_average = (c_now[0] + c_now[1] // 2) // c_now[1] if c_now else None
    c_change = change(c_now, c_before) if c_now and c_before else None
    return Trend(last, (now[0] + now[1] // 2) // now[1], change(now, before), c_average, c_change)


def percent(value: Optional[Fraction]) -> str:
    """Signed, one decimal, rounded half away from zero."""
    if value is None:
        return "n/a"
    tenths = int(abs(value) * 1000 + Fraction(1, 2))
    sign = "" if tenths == 0 else "+" if value > 0 else "-"
    return f"{sign}{tenths // 10}.{tenths % 10}%"


def short(value: Optional[int], lang: str) -> str:
    """1234567 -> 1.2m (en) or 123.5万 (zh)."""
    if value is None:
        return "?"
    units = ((100_000_000, "亿"), (10_000, "万")) if lang == "zh" else ((1_000_000, "m"), (1_000, "k"))
    for size, unit in units:
        scaled = round(value / size, 1)
        if abs(scaled) >= 1:
            return f"{scaled:.1f}".rstrip("0").rstrip(".") + unit
    return str(value)


def table(rows: List[Tuple[str, ...]], right: Tuple[bool, ...]) -> List[str]:
    widths = [max(width(r[i]) for r in rows) for i in range(len(right))]
    lines = []
    for r in rows:
        cells = [(" " * (widths[i] - width(c)) + c) if right[i] else (c + " " * (widths[i] - width(c)))
                 for i, c in enumerate(r[:len(right)])]
        lines.append(("  " + "  ".join(cells) + "  " + " ".join(r[len(right):])).rstrip())
    return lines


def trend_section(by_keyword: Dict[str, Rows], keywords: List[str], through: date, t: Dict[str, Any]) -> List[str]:
    found = {k: trend(by_keyword.get(k.casefold(), [])) for k in keywords}
    ranked = sorted((k for k in keywords if found[k]),
                    key=lambda k: (found[k].search is None, -(found[k].search or 0)))  # type: ignore[union-attr]
    rows = [t["columns"]]
    for k in ranked:
        tr = found[k]
        late = (t["through"].format(date=tr.last.isoformat()),) if tr.last != through else ()
        composite = "?" if tr.composite_average is None else f"{tr.composite_average:,}"
        rows.append((k, f"{tr.average:,}", percent(tr.search), composite, percent(tr.composite)) + late)
    for k in (k for k in keywords if not found[k]):
        rows.append((k, "-", "", "-", "", t["too_short"] if by_keyword.get(k.casefold()) else t["missing"]))
    day = lambda n: (through - timedelta(days=n)).isoformat()  # noqa: E731
    compared = t["compared"].format(a=day(WINDOW - 1), b=day(0), c=day(2 * WINDOW - 1), d=day(WINDOW))
    return ["", t["trend_head"]] + table(rows, (False, True, True, True, True)) + ([compared] if ranked else [])


def related_section(by_keyword: Dict[str, Rows], keywords: List[str], top: int, lang: str) -> List[str]:
    t = TEXT[lang]
    lines = ["", t["related_head"]]
    for k in keywords:
        rows = by_keyword.get(k.casefold(), [])
        weeks = sorted({r["week_start"] for r in rows})
        if not weeks:
            continue
        latest = [r for r in rows if r["week_start"] == weeks[-1]]
        previous_week = (date.fromisoformat(weeks[-1]) - timedelta(days=7)).isoformat()
        before = {r["related_word"] for r in rows if r["week_start"] == previous_week}
        fields = {"keyword": k, "week": weeks[-1]}
        if not before:
            lines.append(t["first_week"].format(**fields))
            continue
        new = [r for r in latest if r["related_word"] not in before]
        if not new:
            lines.append(t["no_new"].format(**fields))
            continue
        lines.append(t["related_line"].format(new=len(new), total=len({r["related_word"] for r in latest}),
                                              **fields))
        for relation in RELATIONS.values():
            words = sorted((r for r in new if r["relation"] == relation), key=lambda r: number(r["rank"]) or 0)
            if words:
                shown = " · ".join(f"{r['related_word']} {short(number(r['search_index']), lang)}"
                                   for r in words[:top])
                more = t["more"].format(n=len(words) - top) if len(words) > top else ""
                lines.append(t["group"].format(label=t[relation], words=shown + more))
    return lines if len(lines) > 2 else []


def audience_parts(rows: Rows, lang: str) -> List[str]:
    """The largest gender, age group and city tier, and the interests the keyword over-indexes on."""
    t = TEXT[lang]
    names = SEGMENTS_EN if lang == "en" else {}
    parts = []
    for dimension in ("gender", "age", "city_tier"):
        segments = [r for r in rows if r["dimension"] == dimension and ratio(r["share"]) is not None]
        if segments:
            top = max(segments, key=lambda r: ratio(r["share"]) or 0)
            label = names.get(top["segment"], top["segment"])
            label = t["age"].format(label=label) if dimension == "age" else label
            parts.append(f"{label} {round((ratio(top['share']) or 0) * 100)}%")
    interests = [r for r in rows if r["dimension"] == "interest" and (ratio(r["share"]) or 0) >= MIN_INTEREST_SHARE
                 and ratio(r["tgi"]) is not None]
    interests.sort(key=lambda r: -(ratio(r["tgi"]) or 0))
    if interests:
        shown = t["list_sep"].join(f"{names.get(r['segment'], r['segment'])} {round(ratio(r['tgi']) or 0)}"
                                   for r in interests[:INTERESTS_SHOWN])
        parts.append(t["interests"].format(list=shown))
    return parts


def audience_section(by_keyword: Dict[str, Rows], keywords: List[str], lang: str) -> List[str]:
    t = TEXT[lang]
    lines = []
    for k in keywords:
        rows = by_keyword.get(k.casefold(), [])
        if rows:
            week = max(r["week_start"] for r in rows)
            parts = audience_parts([r for r in rows if r["week_start"] == week], lang)
            lines.append(t["audience_line"].format(keyword=k, week=week, parts=" · ".join(parts)))
    return ["", t["audience_head"]] + lines if lines else []


def report(tables: Dict[str, Rows], keywords: List[str], top: int, lang: str = "en") -> str:
    """Trends of the last 7 days against the 7 before, new related words, and the audience, from the saved CSVs."""
    t = TEXT[lang]
    keywords = keywords or unique([str(r["keyword"]) for kind in FILES for r in tables[kind]])
    wanted = {k.casefold() for k in keywords}
    days = [r["date"] for r in tables["index"] if str(r["keyword"]).casefold() in wanted and number(r["search_index"])
            is not None]
    if not keywords or not days:
        return t["no_data"] + "\n"
    through = date.fromisoformat(max(days))
    lines = [t["title"].format(through=through.isoformat())]
    lines += trend_section(group(tables["index"]), keywords, through, t)
    lines += related_section(group(tables["related"]), keywords, top, lang)
    lines += audience_section(group(tables["audience"]), keywords, lang)
    return "\n".join(lines) + "\n"


# --- the command -------------------------------------------------------------------------------------------------

def hint(code: str, lang: str) -> str:
    sign_up, console = links(lang)
    return {
        "unauthorized": f"Check OKDATA_API_KEY, or get a key at {sign_up}",
        "insufficient_balance": f"Top up at {console} and run again.",
        "key_budget_exceeded": f"This key reached the spending limit set for it at {console}",
        "budget_reached": "Stopped at --budget.",
        "cost_cap_exceeded": "The account reached its daily spending allowance; it resets at the next UTC day.",
        "not_found": "The Douyin index has no data for this keyword.",
    }.get(code, "")


def fetch(ok: Okdata, step: Step, tables: Dict[str, Rows], paths: Dict[str, Path]) -> Tuple[str, List[str]]:
    """Make one call, save its rows at once (so a later failure keeps what was paid for), and return the log line
    and the keywords the index does not cover."""
    body = ok.call(step.endpoint, **step.params)
    meta = body.get("meta") or {}
    note = f" (as of {meta.get('fetched_at') or '?'})" if meta.get("cached") else ""
    missing: List[str] = []
    if step.kind == "index":
        rows, missing = index_rows(body, step.keywords)
        message = f"{len(rows)} days of data for {len(step.keywords) - len(missing)} keyword(s){note}"
    elif step.kind == "related":
        rows = related_rows(body, step.keywords[0], step.span)
        message = f"{len(rows)} related words{note}" if rows else "none yet (a week is published early the next)"
    else:
        rows = audience_rows(body, step.keywords[0], step.span)
        message = f"{len(rows)} audience segments{note}" if rows else "no audience data"
    if rows:
        tables[step.kind] = merge(step.kind, tables[step.kind], rows)
        write_table(paths[step.kind], FIELDS[step.kind], tables[step.kind])
    return message, missing


def print_plan(steps: List[Step], ok: Okdata, most: Decimal, paths: Dict[str, Path]) -> None:
    print(f"plan: {len(steps)} call(s); at most ${usd(most)}", file=sys.stderr)
    for s in steps:
        print(f"  {s.label()}  ({s.endpoint}, ${usd(ok.caps[s.endpoint])} per call)", file=sys.stderr)
    used = sorted({s.kind for s in steps}, key=list(FILES).index)
    print(f"  updates {', '.join(str(paths[k]) for k in used)}", file=sys.stderr)


def execute(ok: Okdata, steps: List[Step], tables: Dict[str, Rows], paths: Dict[str, Path],
            lang: str) -> Tuple[int, bool, List[str]]:
    """Run the plan; returns (failed calls, stopped early, keywords the index does not cover)."""
    failed = 0
    uncovered: List[str] = []
    for step in steps:
        if step.kind != "index" and step.keywords[0] in uncovered:
            continue  # no related words or audience for a word the index does not cover
        try:
            message, missing = fetch(ok, step, tables, paths)
            uncovered += missing
            print(f"{step.label()}: {message}", file=sys.stderr)
            if missing:
                print(f"  not in the Douyin index: {', '.join(missing)}", file=sys.stderr)
        except ApiError as err:
            failed += 1
            print(f"{step.label()}: {err} (charged: {charged(err)}). {hint(err.code, lang)}".rstrip(), file=sys.stderr)
            if err.code in STOP_CODES:
                return failed, True, uncovered
    return failed, False, uncovered


def run(args: argparse.Namespace, ok: Okdata, now: Callable[[], datetime]) -> int:
    out = Path(args.out)
    paths = {kind: out / name for kind, name in FILES.items()}
    tables = {kind: read_table(paths[kind], FIELDS[kind]) for kind in FILES}  # refuses a foreign CSV up front
    if args.report_only:
        sys.stdout.write(report(tables, args.keyword or [], args.top, args.lang))
        return 0
    steps = plan_steps(args.keyword, args.days, now().astimezone(CHINA).date(), tables, args.audience)
    caps = ok.prices()
    most = sum((caps[s.endpoint] for s in steps), Decimal("0"))
    print_plan(steps, ok, most, paths)
    if args.dry_run:
        return 0
    if most > args.budget:
        print(f"over the --budget of ${usd(args.budget)}; raise it or use fewer keywords", file=sys.stderr)
        return 3
    if not ok.key:
        print(f"OKDATA_API_KEY is not set. Get a key at {links(args.lang)[0]}", file=sys.stderr)
        return 2
    for kind in {s.kind for s in steps}:
        check_writable(paths[kind])
    failed, stopped, uncovered = execute(ok, steps, tables, paths, args.lang)
    if not stopped and failed < len(steps):
        sys.stdout.write(report(tables, args.keyword, args.top, args.lang))
    print(f"spent ${usd(ok.spent)}", file=sys.stderr)
    if stopped or failed == len(steps):
        return 1
    return 4 if failed or uncovered else 0


def keyword(value: str) -> str:
    text = WHITESPACE.sub(" ", value).strip(" ")
    if not text or len(text) > KEYWORD_LIMIT or "," in text or "，" in text:
        raise argparse.ArgumentTypeError(
            f"not a keyword (1 to {KEYWORD_LIMIT} characters, no commas; repeat --keyword for more): {value!r}")
    return text


def unique(keywords: List[str]) -> List[str]:
    """Letter case does not matter to the Douyin index, so CityWalk and citywalk are one keyword."""
    seen: Dict[str, str] = {}
    for k in keywords:
        seen.setdefault(k.casefold(), k)
    return list(seen.values())


def money(value: str) -> Decimal:
    if not AMOUNT.fullmatch(value.strip()):
        raise argparse.ArgumentTypeError(f"not an amount in USD: {value!r}")
    return Decimal(value.strip())


def between(low: int, high: int) -> Callable[[str], int]:
    def whole_number(value: str) -> int:
        if not re.fullmatch(r"[0-9]+", value.strip()) or not low <= int(value) <= high:
            raise argparse.ArgumentTypeError(f"must be {low} to {high}")
        return int(value)
    return whole_number


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        allow_abbrev=False,
        description="Track Douyin keywords in the Douyin index (巨量算数): keep the daily search and composite index "
                    "in a CSV, save related words and the audience weekly, and report the biggest movers "
                    "(okdata API, $0.007 per call for up to five keywords).")
    p.add_argument("--keyword", action="append", type=keyword, metavar="TEXT",
                   help="a keyword as people type it into Douyin search, in Chinese for most topics (repeat for more)")
    p.add_argument("--days", type=between(MIN_DAYS_BACK, MAX_DAYS_BACK), default=DEFAULT_DAYS, metavar="N",
                   help=f"days of index each run asks for, ending yesterday (default {DEFAULT_DAYS}, at most "
                        f"{MAX_DAYS_BACK}; the price is the same)")
    p.add_argument("--audience", action="store_true",
                   help="also save who searches for each keyword, once a week ($0.0025 per keyword)")
    p.add_argument("--out", default="data", metavar="DIR", help="folder for the CSV files (default data)")
    p.add_argument("--top", type=between(1, 100), default=5, metavar="N",
                   help="new related words to list per keyword and kind (default 5)")
    p.add_argument("--budget", type=money, default=Decimal("0.5"), metavar="USD",
                   help="refuse runs that could cost more (USD, default 0.5)")
    p.add_argument("--lang", choices=tuple(TEXT), default="en", help="language of the report: en or zh (default en)")
    p.add_argument("--dry-run", action="store_true", help="print the plan and the most it can cost, then stop")
    p.add_argument("--report-only", action="store_true",
                   help="print the report from the saved CSVs without calling anything (all keywords if none given)")
    args = p.parse_args(argv)
    if not (args.keyword or args.report_only):
        p.error("give at least one --keyword")
    args.keyword = unique(args.keyword or [])
    return args


def main(argv: Optional[List[str]] = None,
         now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> int:
    use_utf8()
    args = parse_args(argv)
    ok = Okdata(os.environ.get("OKDATA_API_KEY", "").strip() or None, budget=args.budget)
    try:
        return run(args, ok, now)
    except (OutputError, OSError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
