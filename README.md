# douyin-keyword-trends: daily Douyin search trends for your keywords, in a CSV

[中文说明](#中文说明)

How many people on Douyin (抖音, China's TikTok) search for your brand, your product category or your
competitor, day by day? This script reads the answer from **巨量算数**, the official Douyin index, and keeps it
in a CSV you can chart: the daily **search index** and **composite index** of each keyword, the words people
search together with it, and who those people are (gender, age, city tier, interests). Every run prints a short
report: which keywords rose or fell most over the last 7 days against the 7 before, and which related words are
new this week.

Part of [okdata](https://okdata.online/?src=gh-douyin-keyword-trends): Chinese social media data in English, for
people and AI agents. No Douyin account, no Chinese phone number, no cookies, no browser automation. One Python
file, standard library only. Run it by hand, from cron, or let the included GitHub Action add a day of data every
morning.

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/okdataapi/douyin-keyword-trends/blob/main/douyin_keyword_trends.ipynb)
Try it in the browser first: the notebook asks for your key, pulls a year of data for five keywords and charts it.

Good for: brands checking demand in China before they launch, agencies and cross-border sellers timing a campaign
to the season, researchers who need Chinese consumer interest as a time series, and developers giving an AI agent
real Chinese search data.

![A year of Douyin search index for skiing, sunscreen, camping, Luckin Coffee and down jackets, one panel per keyword](examples/search-index-year.svg)

## What you get

The real report from one run on 2026-11-22 (five keywords, a year of daily data, related words and audience;
16 calls, $0.036). Related words that were the names of individual people are replaced with `creator_a`… in
[`examples/`](examples):

```console
$ python3 monitor.py --keyword 露营 --keyword 防晒 --keyword 瑞幸 --keyword 滑雪 --keyword 羽绒服 --days 365 --audience
Douyin keyword trends (Douyin index, 巨量算数), data through 2026-11-21 China time

Last 7 days vs the 7 days before (daily averages):
  keyword  search index  change  composite index  change
  滑雪        1,004,521   +7.1%          361,807   +7.2%
  瑞幸        2,666,609   +2.1%          861,110   +4.0%
  露营          594,487   -2.0%          273,022   -3.5%
  羽绒服     16,551,948  -10.3%        5,415,948   -9.7%
  防晒          393,277  -20.6%          183,574  -20.1%
  compared: 2026-11-15 to 2026-11-21 vs 2026-11-08 to 2026-11-14

New related words in the latest published week (not related the week before), each with its own search index:
  露营 · week of 2026-11-09 · 20 new of 157
    searched together: 假期 1.9m · creator_h 8.4k · 特斯拉 8.5m · 摇曳露营 6.6k · 露营小推车 6.5k · and 14 more
    in videos: 放空 248.8k
  防晒 · week of 2026-11-09 · 14 new of 157
    searched together: 遮阳 878.6k · 小白管 77.4k · 冰丝 542.4k · 什么动物 1.1m · 自带 1.7m · and 8 more
    in videos: 肌肤 507.5k
  瑞幸 · week of 2026-11-09 · 34 new of 158
    searched together: 迪士尼米奇 268.6k · 美式 7.7m · 抹茶贝果 174.7k · 辣皮子 922.3k · 奶皮子 1m · and 22 more
    in videos: 迪士尼米奇 268.6k · 牛乳 1.1m · 米奇米妮 18k · 暖冬 636.3k · 瑞星 65.9k · and 2 more
  滑雪 · week of 2026-11-09 · 27 new of 156
    searched together: 铁锅 8.6m · creator_f 96.7k · 女教练 239.8k · 满级 1.9m · 身亡 1.3m · and 21 more
    in videos: 雪杖 2.1k
  羽绒服 · week of 2026-11-09 · 22 new of 160
    searched together: creator_i 2.8m · 法拉利 3.5m · 山姆 7.8m · lu 31m · ul 24.2m · and 13 more
    in videos: 毛领 1.7m · 保暖羽绒服 63.7k · 显白 874.9k · 防风 4.8m

Who searches (share of the audience; interests by TGI, over 100 = more interested than the average Douyin user):
  露营 · week of 2026-11-09 · men 58% · age 31-40 35% · tier 3 cities 21% · interests fashion 183, cars 162, sports 161
  防晒 · week of 2026-11-09 · women 63% · age 31-40 33% · tier 3 cities 21% · interests fashion 191, sports 166, food 164
  瑞幸 · week of 2026-11-09 · women 69% · age 18-23 33% · new tier 1 cities 23% · interests fashion 180, food 151, sports 150
  滑雪 · week of 2026-11-09 · men 52% · age 31-40 32% · new tier 1 cities 20% · interests fashion 180, food 154, sports 153
  羽绒服 · week of 2026-11-09 · women 62% · age 31-40 32% · tier 3 cities 22% · interests fashion 179, sports 158, dance 155
```

What a year of it shows ([`examples/daily_index.csv`](examples/daily_index.csv)):

- **Down jackets (羽绒服)** dwarf everything else. Their search index hit 22.2 million on 9 November, two days before the
  Singles' Day (11.11) sales, 121 times their low of 183,605 on 14 May. The week of 15–21 November averaged
  10.3% less than the sales week before it.
- **Sunscreen (防晒)** peaked at 9.2 million on 11 May. Its last seven days averaged 393,277, about 4% of that peak.
- **Skiing (滑雪)** doubled overnight on 6 November (599,700 to 1,174,573) and is still climbing: +7.1% this
  week. Last season it peaked on 1 January.
- **Luckin Coffee (瑞幸)**: 迪士尼 (Disney) and 迪士尼联名 (Disney co-brand) were already related words in the
  week of 2–8 November. In the week of 9–15 November the characters arrived: 迪士尼米奇 (Mickey), 唐老鸭 (Donald
  Duck), 米奇米妮 (Mickey and Minnie), and 冰箱贴 (fridge magnets). Its searchers are the youngest of the five:
  33% are 18 to 23, with a TGI of 273.

The files ([`examples/`](examples) has all three from this run, and the report in
[English](examples/report-en.txt) and [Chinese](examples/report-zh.txt)):

```csv
keyword,date,search_index,composite_index
羽绒服,2026-11-09,22212480,7155054
羽绒服,2026-11-10,20730073,6689596
```

```csv
keyword,week_start,week_end,relation,rank,related_word,relevance,search_index,composite_index
瑞幸,2026-11-09,2026-11-15,searched_together,12,迪士尼米奇,0.011242,268593,102292
瑞幸,2026-11-09,2026-11-15,in_videos,12,迪士尼米奇,0.010833,268593,108596
```

## Quick start

1. Get an API key at [okdata.online](https://okdata.online/signup/?src=gh-douyin-keyword-trends) ($0.20 of free credit). Pay per call, no subscription.
2. Put it in your environment and run:

```bash
git clone https://github.com/okdataapi/douyin-keyword-trends
cd douyin-keyword-trends
export OKDATA_API_KEY=okd_...     # keep it out of code and commits

# see the plan and the most it can cost first (no key needed)
python3 monitor.py --keyword 露营 --keyword 瑞幸 --dry-run

# Python 3.9+
python3 monitor.py --keyword 露营 --keyword 瑞幸 --days 365
```

The first run fills `data/` with up to a year of history, so the report has something to compare at once. After
that, run it once a day. Add `--lang zh` for the report in Chinese, and `--report-only` to print the report again
from the saved files without calling anything.

**Use Chinese keywords.** People search Douyin in Chinese, so `露营` (camping) has an index and `camping` mostly
does not. Brand names work as people type them: `瑞幸` for Luckin Coffee, `lululemon`, `始祖鸟` for Arc'teryx.
A keyword the index does not cover is reported as such and skipped for the rest of the run.

## Flags

| Flag | Default | What it does |
|---|---|---|
| `--keyword TEXT` | | A keyword as people type it into Douyin search. Repeat for more. Letter case does not matter. |
| `--days N` | `90` | Days of index each run asks for, ending yesterday (14 to 365). The price per call is the same. |
| `--audience` | | Also save who searches for each keyword, once a week. |
| `--out DIR` | `data` | Folder for the CSV files. |
| `--top N` | `5` | New related words to list per keyword and kind. |
| `--lang en\|zh` | `en` | Language of the report. |
| `--budget USD` | `0.5` | Refuse to start if the run could cost more than this. |
| `--dry-run` | | Print the plan and the most it can cost, then stop. Needs no key. |
| `--report-only` | | Print the report from the saved files and stop. Needs no key; all keywords if none given. |

The report goes to stdout; progress and the amount spent go to stderr. Each file is saved right after the call
that filled it, so a failure halfway keeps what was already fetched.

| Exit code | Meaning |
|---|---|
| `0` | Done |
| `1` | Stopped by an error that would hit every call (bad key, low balance), or every call failed |
| `2` | No key, or a bad flag |
| `3` | The plan could cost more than `--budget`; nothing was called |
| `4` | Done, but a keyword is not in the index or a call failed; the rest was saved |

### The files

`daily_index.csv`, one row per keyword per day. A rerun updates days it already has and adds new ones; days
older than `--days` stay, so the file keeps growing into a long history.

| Column | |
|---|---|
| `keyword` | As you typed it |
| `date` | The day, China time (UTC+8) |
| `search_index` | How much the keyword was searched on Douyin that day |
| `composite_index` | Douyin's overall attention score for the keyword: searches plus how much content mentions it and how much that content is watched |

`related_words.csv`, saved once a week per keyword, about 170 words a week.

| Column | |
|---|---|
| `week_start`, `week_end` | The week, Monday to Sunday, China time |
| `relation` | `searched_together` (searched in the same sessions) or `in_videos` (appears with the keyword in videos) |
| `rank`, `relevance` | How closely related, as the index ranks it (1 is the closest; ranks can skip numbers) |
| `related_word` | The related word, in Chinese mostly |
| `search_index`, `composite_index` | The related word's own index that week |

`audience.csv` (with `--audience`), one row per segment: `dimension` is `gender`, `age`, `city_tier`, `province`,
`city` or `interest`; `share` is the segment's part of the people searching the keyword (0 to 1); `tgi` compares
it with all of Douyin (100 = the same, 150 = one and a half times as likely).

Text that starts like a spreadsheet formula (`=`, `+`, `-`, `@`) gets a leading `'` so Excel shows it instead of
running it.

### Reading the numbers

- **An index is a score, not a count.** Compare a keyword with itself over time, or two keywords with each other;
  do not read 1,000,000 as a million searches.
- **The index runs a day or two behind.** Each run asks up to yesterday (China time) and leaves out the last days
  that have no value yet; the next run fills them in.
- **Related words come by the week** and a week is published early the next one, so the script asks for a new
  week from Tuesday on. The first time it also saves the week before, so new words show at once.
- **New related words are raw.** They include news (an accident, a viral clip), brands and fragments of longer
  searches. They are a lead to check, not a conclusion.

## Endpoints and prices

| What | Endpoint | Price |
|---|---|---|
| Daily search and composite index of up to five keywords | [`douyin.history.index_keyword`](https://okdata.online/apis/douyin/index/keywords/history/?src=gh-douyin-keyword-trends) | $0.007 |
| About 170 related words of one keyword in one week | [`douyin.related.index_keywords`](https://okdata.online/apis/douyin/index/keywords/related/?src=gh-douyin-keyword-trends) | $0.0025 |
| Who searches for one keyword (gender, age, region, city tier, interests) | [`douyin.get.index_keyword_audience`](https://okdata.online/apis/douyin/index/keywords/audience/get/?src=gh-douyin-keyword-trends) | $0.0025 |

Five keywords every day: one index call a day ($0.007) and five related-word calls a week ($0.0125), about $0.26
a month; `--audience` adds $0.0125 a week. Before calling anything, the script reads the current prices from the
public catalog (`GET https://api.okdata.online/v1/catalog`, no key needed), prints the most the run can cost and
refuses runs over `--budget`.

The same key also reads Douyin videos, comments, creators and hot searches, and data from Xiaohongshu (RedNote),
WeChat, Weibo, Bilibili, TikTok, YouTube and more: see the [Douyin endpoints](https://okdata.online/apis/douyin/?src=gh-douyin-keyword-trends).
For how the index endpoints work, read [Douyin Index (巨量算数) keyword trends by API](https://okdata.online/answers/douyin-index-keyword-trend-api/?src=gh-douyin-keyword-trends);
to follow the new videos about a keyword instead, see [How do I monitor brand mentions on Douyin?](https://okdata.online/answers/douyin-keyword-monitoring/?src=gh-douyin-keyword-trends)

## Scheduling

### cron

Keep the key in a file only you can read, for example `~/.okdata.env` containing `export OKDATA_API_KEY=okd_...`
(`chmod 600 ~/.okdata.env`), then `crontab -e`:

```cron
# every day at 08:37
37 8 * * * cd "$HOME/douyin-keyword-trends" && . "$HOME/.okdata.env" && python3 monitor.py --keyword 露营 --keyword 瑞幸 >> "$HOME/douyin-trends.log" 2>&1
```

Give the full path to `python3` if cron cannot find it.

### GitHub Actions

[`.github/workflows/trends.yml`](.github/workflows/trends.yml) runs every day at 00:37 UTC (08:37 in China) and
commits the CSV files in `data/` back to the repository, so the history builds up in git.

1. Fork this repository (or use it as a template).
2. Add your key under **Settings → Secrets and variables → Actions → New repository secret**, named `OKDATA_API_KEY`.
3. Under the **Variables** tab, set `KEYWORDS`, one keyword per line, and optionally `DAYS`, `AUDIENCE` (`true`)
   and `REPORT_LANG` (`en` or `zh`). Without `KEYWORDS` it follows 露营, 防晒, 瑞幸, 滑雪 and 羽绒服.
4. Open the **Actions** tab, enable workflows if GitHub asks (forks start with them off), then
   **trends → Run workflow** to fill the files now.

The report shows up on each run's summary page. Without the `OKDATA_API_KEY` secret the workflow skips quietly.
Make the repository private if the keywords you follow are nobody else's business.

## Use it from an AI client

The same Douyin index endpoints are available to AI assistants through okdata's remote MCP server,
`https://api.okdata.online/mcp`. Ask "how did searches for 瑞幸 and 库迪 move on Douyin this month? Answer in
English" or "who searches for 滑雪 on Douyin, and what do they search with it?". Claude Code:

```bash
claude mcp add --transport http okdata https://api.okdata.online/mcp --header 'Authorization: Bearer ${OKDATA_API_KEY}'
```

Cursor, Dify and other clients: see [okdata.online/mcp](https://okdata.online/mcp/?src=gh-douyin-keyword-trends).

## Notes

- A sample project by [okdata](https://okdata.online/?src=gh-douyin-keyword-trends), not affiliated with Douyin or
  巨量算数. The script only calls the okdata API.
- Aggregate public index data only. Use it to study markets and trends, not people.
- Tests: `python3 -m unittest discover -s tests`. They run against a local mock server (no network, no cost).
- Issues and ideas are welcome.

---

## 中文说明

每天记下抖音上几个关键词的热度。数据来自巨量算数（抖音官方的指数平台）：每个词每天的搜索指数和综合指数，一周一次的关联词（一起被搜的词、视频里一起出现的词），需要的话还有搜索人群画像。每跑一次都会出一份短报告：近 7 天比前 7 天涨得最多、跌得最多的词，以及这周新冒出来的关联词。

适合品牌方盯自家和竞品的声量、运营看品类的季节起伏、代理商做投放前的选词和复盘，也适合研究者把抖音上的消费关注度当成时间序列来用。

一个 Python 文件，只用标准库，Python 3.9 以上就能跑；也可以先在浏览器里试：[Colab 笔记本](https://colab.research.google.com/github/okdataapi/douyin-keyword-trends/blob/main/douyin_keyword_trends.ipynb)。不用登录抖音或巨量算数，不用 Cookie，不开浏览器。数据来自 [okdata](https://okdata.online/zh/?src=gh-douyin-keyword-trends)。

### 快速开始

1. 在 [okdata](https://okdata.online/zh/signup/?src=gh-douyin-keyword-trends) 注册拿一个 Key（以 `okd_` 开头）。新注册的账户一般自带 $0.20 试用额度。之后按次付费，不用订阅。
2. 运行：

```bash
git clone https://github.com/okdataapi/douyin-keyword-trends
cd douyin-keyword-trends
export OKDATA_API_KEY=okd_...     # 别写进代码和提交记录

# 先看计划和最多花多少钱（不用 Key，不花钱）
python3 monitor.py --keyword 露营 --keyword 瑞幸 --lang zh --dry-run

# 第一次可以把一整年的历史一起拉下来，价格一样
python3 monitor.py --keyword 露营 --keyword 瑞幸 --days 365 --lang zh
```

之后每天跑一次就行。想重新看报告又不想花钱，用 `--report-only --lang zh`，它只读本地的 CSV。

上面英文部分的报告换成 `--lang zh` 是这样的（2026-11-22 的真实运行，5 个词、一年的日数据、关联词和人群，共 16 次调用 $0.036；关联词里的个人名字换成了 `creator_a` 这类代号）：

```console
抖音关键词热度（巨量算数），数据截至 2026-11-21（中国时间）

近 7 天对比前 7 天（日均）：
  关键词    搜索指数    变化   综合指数    变化
  滑雪     1,004,521   +7.1%    361,807   +7.2%
  瑞幸     2,666,609   +2.1%    861,110   +4.0%
  露营       594,487   -2.0%    273,022   -3.5%
  羽绒服  16,551,948  -10.3%  5,415,948   -9.7%
  防晒       393,277  -20.6%    183,574  -20.1%
  对比区间：2026-11-15 至 2026-11-21，对比 2026-11-08 至 2026-11-14

最新一周新出现的相关词（前一周不在相关词里），词后是它自己的搜索指数：
  瑞幸 · 2026-11-09 这一周 · 新出现 34 个，共 158 个
    一起搜索：迪士尼米奇 26.9万 · 美式 768.3万 · 抹茶贝果 17.5万 · 辣皮子 92.2万 · 奶皮子 100.6万 · 另有 22 个
    视频同现：迪士尼米奇 26.9万 · 牛乳 108.4万 · 米奇米妮 1.8万 · 暖冬 63.6万 · 瑞星 6.6万 · 另有 2 个
  ……

搜索人群（占比；兴趣按 TGI 排，高于 100 表示比抖音平均用户更感兴趣）：
  瑞幸 · 2026-11-09 这一周 · 女 69% · 18-23 岁 33% · 新一线城市 23% · 兴趣 时尚 180、美食 151、运动 150
  ……
```

完整报告见 [examples/report-zh.txt](examples/report-zh.txt)。从这一年的数据里能看到：羽绒服的搜索指数在 11 月 9 日（双十一前两天）到了全年最高的 2221 万，是 5 月 14 日最低点的 121 倍，11 月 15 日到 21 日这一周比双十一所在的前一周低 10.3%；防晒 5 月 11 日最高，到 916 万，现在每天只有 39 万左右；滑雪 11 月 6 日一天之内翻了一倍，这周还在涨；瑞幸上一周就和「迪士尼」「迪士尼联名」相关，这一周又多了米奇、唐老鸭和冰箱贴。

**关键词用中文**。大家在抖音上用中文搜，`露营` 有指数，`camping` 基本没有。品牌按大家实际搜的写法写，比如 `瑞幸`、`lululemon`、`始祖鸟`。巨量算数没收录的词会在日志和报告里注明，这一轮也不再给它查关联词和人群。

### 参数

| 参数 | 默认 | 作用 |
|---|---|---|
| `--keyword 关键词` | | 和在抖音搜索框里输入的一样，可以写多个，不分大小写 |
| `--days N` | `90` | 每次取截至昨天的多少天（14 到 365），天数多少价格都一样 |
| `--audience` | | 同时保存搜索人群画像，每周一次 |
| `--out 目录` | `data` | CSV 放在哪个目录 |
| `--top N` | `5` | 报告里每个词、每类关联词列几个新词 |
| `--lang en\|zh` | `en` | 报告用英文还是中文 |
| `--budget 美元` | `0.5` | 这次运行最多可能花的钱超过这个数就不跑 |
| `--dry-run` | | 只打印计划和最多花多少钱，不调用，不需要 Key |
| `--report-only` | | 只用已保存的文件出报告，不调用，不需要 Key |

### 数据文件

- `daily_index.csv`：每个词每天一行，日期按中国时间。重跑会更新已有的日期、补上新的日期，超出 `--days` 的老数据也留着，所以文件会越攒越长。
- `related_words.csv`：每个词每周一批，约 170 个关联词。`relation` 是 `searched_together`（一起搜索）或 `in_videos`（视频里一起出现），带名次、相关度，以及这个关联词自己当周的搜索指数和综合指数。
- `audience.csv`（加 `--audience` 才有）：性别、年龄、省份、城市、城市等级、兴趣各段的占比和 TGI。TGI 100 表示和抖音整体持平，150 表示是整体的 1.5 倍。

几点说明：指数是巨量算数算出来的分，不是搜索次数，适合拿同一个词前后比、几个词之间比。指数一般晚一到两天出，最近一两天没有值的会先空着，下次运行再补。关联词按周出（周一到周日），一周的数下周初才出，所以脚本从周二起去拿新的一周；第一次运行会顺带把上一周也存下，报告马上就能比出新词。新冒出来的关联词里常有新闻、品牌和长搜索词的片段，适合当线索再去核实。

### 花多少钱

一次取 5 个词的日数据 $0.007，一个词一周的关联词 $0.0025，一个词一周的人群画像 $0.0025。5 个词每天跑：每天一次日数据，每周五次关联词，一个月约 $0.26；加 `--audience` 每周再多 $0.0125。脚本调用前会先读公开价格表（不用 Key），打印这次最多花多少钱，超过 `--budget` 就不跑。接口说明见 [巨量算数关键词热度趋势怎么用接口拿](https://okdata.online/zh/answers/douyin-index-keyword-trend-api/?src=gh-douyin-keyword-trends)；想每天拿某个词下新发布的视频，见 [怎么监控抖音上的品牌提及](https://okdata.online/zh/answers/douyin-keyword-monitoring/?src=gh-douyin-keyword-trends)。同一个 Key 还能取抖音的视频、评论、达人、热榜，以及小红书、公众号、微博、B 站等平台的数据，见 [抖音接口列表](https://okdata.online/zh/apis/douyin/?src=gh-douyin-keyword-trends)。

### 每天自动跑

- **cron**：把 `export OKDATA_API_KEY=okd_...` 写进只有你能读的 `~/.okdata.env`，再在 `crontab -e` 里加一行，写法见上面英文部分。
- **GitHub Actions**：Fork 本仓库，在 Settings → Secrets and variables → Actions 里加 Secret `OKDATA_API_KEY`，在 Variables 里设置 `KEYWORDS`（每行一个词），想要人群画像就把 `AUDIENCE` 设成 `true`，想看中文报告就把 `REPORT_LANG` 设成 `zh`，然后在 Actions 页面手动运行一次 trends。之后每天北京时间 08:37 自动跑，并把 `data/` 里的 CSV 提交回仓库。没配 Secret 时这个任务会直接跳过，不会报错。盯的是竞品的话，建议把仓库设成私有。

### 让 AI 直接用

同样的巨量算数接口也可以通过 okdata 的远程 MCP（`https://api.okdata.online/mcp`）接进 Claude Code、Cursor、Dify，直接问「这个月瑞幸和库迪在抖音上的搜索热度怎么走的？」「在抖音上搜滑雪的都是什么人，还会一起搜什么？」。接入方法见 [MCP 接入说明](https://okdata.online/zh/mcp/?src=gh-douyin-keyword-trends)。

### 说明

- 这是 [okdata](https://okdata.online/zh/?src=gh-douyin-keyword-trends) 的示例项目，和抖音、巨量算数官方无关，脚本只调用 okdata 的接口。
- 只用公开的汇总指数。请用来研究市场和趋势，不要用来研究具体的人。

## License

MIT, see [LICENSE](LICENSE).
