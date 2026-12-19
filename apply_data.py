#!/usr/bin/env python3
"""把 data.json 的真實數據套進 dashboard HTML（可重複執行：每次都以錨點整段替換）"""
import json, os, re, sys

HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Projects/goodfinance-yt-dashboard/goodfinance-yt-shows.html")
D = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")))

def fmt_dur(sec):
    return f"{int(sec)//60}:{int(sec)%60:02d}" if sec else ""

def wan(v):
    return (f"{v/10000:.1f}".rstrip("0").rstrip(".") + "萬") if v >= 10000 else f"{v:,}"

# 各節目固定屬性（色相）；Studio 近28天曝光/CTR 由 studio28.json 提供
HUE = {"Good Morning 美好": 0, "Better Living 美好生活": 1, "Good Invest 美好投資": 2,
       "老黃 Good Talk": 3, "Good Income": 4, "投資新手村": 2, "Entrepreneurship": 0,
       "美好證券 x 志祺七七": 1, "Know Your Money 錢途診聊室": 3, "A day in the Life 美好日常": 4}
BASE = os.path.dirname(os.path.abspath(__file__))
def load(name, default):
    p = os.path.join(BASE, name)
    return json.load(open(p)) if os.path.exists(p) else default
S28 = load("studio28.json", {"channel": {}, "shows": {}, "videos": {}})
ADV = load("advice.json", {"updated": "", "channel": [], "shows": {}})
ANA = load("analysis.json", {})
CMT_RAW = load("comments.json", {})
# 每支影片嵌入前 6 則熱門留言（截 170 字）
CMT = {vid: [{"l": c["likes"], "t": c["text"][:170]} for c in info.get("comments", [])[:6]]
       for vid, info in CMT_RAW.items() if info.get("comments")}
THUMBS = load("thumbs.json", {})
RANK = load("rank.json", {"updated": "", "industry": [], "kol": []})

j = lambda o: json.dumps(o, ensure_ascii=False)

shows_js = []
recent = {}
for s in D["shows"]:
    name = s["name"]
    entry = {
        "name": name, "hue": HUE[name], "wd26": s["wd26"],
        "n": s["n"], "n26": s["n26"], "avg26": s["avg26"],
        "vu26": s.get("viewsUp26"), "su26": s.get("subsUp26"),
        "views": s["views"], "v26": s["views26"],
        "ev": s.get("ev"), "ev26": s.get("ev26"), "evu26": s.get("evUp26"),
        "eavg26": s.get("eavg26"), "topev": (s["top"] or {}).get("ev"),
        "subs": [s["subs"], s["subs26"]],
        "dur": [fmt_dur(s["dur"]), fmt_dur(s["dur26"])],
        "ctr28": S28["shows"].get(name, {}).get("ctr"),
        "impr28": S28["shows"].get(name, {}).get("impr"),   # 與 ctr28 同一批集數的縮圖曝光
        "topctr": S28["shows"].get(name, {}).get("topctr"),
        "top": s["top"]["title"], "topv": s["top"]["views"], "topid": s["top"]["id"],
        "top26": s["top26"],
    }
    fields = ", ".join(f"{k}:{j(v)}" for k, v in entry.items())
    shows_js.append("  {" + fields + "}")
    for r in s["recent"]:
        r["ctr28"] = S28["videos"].get(r["id"], {}).get("ctr")
        r["impr"] = S28["videos"].get(r["id"], {}).get("impr")   # Studio 自發布至今縮圖曝光（與 ctr28 同一筆）
    recent[name] = s["recent"]

ch = D["channel"]
html = open(HTML, encoding="utf-8").read()

def repl(pattern, new, flags=re.S, optional=False):
    """optional=True：單向替換（第二次執行時錨點已消失即跳過）"""
    global html
    m = re.search(pattern, html, flags)
    if not m:
        if optional:
            return
        raise AssertionError(f"anchor not found: {pattern[:60]}")
    html = html[:m.start()] + new + html[m.end():]

# 1. SHOWS
repl(r"const SHOWS = \[.*?\n\];",
     "const SHOWS = [\n" + ",\n".join(shows_js) + ",\n];")
# 2. RECENT ＋ 建議/分析/留言
repl(r"const RECENT = \{.*?\};", "const RECENT = " + j(recent) + ";")
repl(r"const ADVICE = \{.*?\};\n", "const ADVICE = " + j(ADV) + ";\n")
repl(r"const ANALYSIS = \{.*?\};\n", "const ANALYSIS = " + j(ANA) + ";\n")
repl(r"const COMMENTS = \{.*?\};\n", "const COMMENTS = " + j(CMT) + ";\n")
# 縮圖：GitHub Pages（docs/index.html）直接引用 YouTube 縮圖網址並延遲載入，頁面從 1.2 MB 降到約 130 KB；
# 根目錄 goodfinance-yt-shows.html 給 artifact 用，artifact 安全政策擋外部圖片，維持 base64 內嵌
PAGES = os.path.abspath(HTML) == os.path.join(BASE, "docs", "index.html")
THUMB_SRC = {vid: f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg" for vid in THUMBS} if PAGES else THUMBS
repl(r"const THUMBS = \{.*?\};\n", "const THUMBS = " + j(THUMB_SRC) + ";\n")
repl(r"const RANKS = \{.*?\};\n", "const RANKS = " + j(RANK) + ";\n")
repl(r"const WEEKLY = \[.*?\];\n", "const WEEKLY = " + j(D.get("weekly", [])) + ";\n")
# 訂閱數：Studio 精確值 2 天內有更新就用它，否則退回 YouTube 公開值（三位有效數字）
from datetime import date as _d0
_SS = S28.get("subsStudio") or {}
SUBS_EXACT = bool(_SS.get("n")) and (_d0.today() - _d0.fromisoformat(_SS["date"])).days <= 2
SUBS_SHOW = _SS["n"] if SUBS_EXACT else ch["subs"]
_SS_WHEN = (_SS["date"][5:].replace("-", "/") + (" " + _SS["time"] if _SS.get("time") else "")) if _SS.get("date") else ""   # 一天多輪更新，附抓取時間
repl(r"const SUBS_NOW = \d+;", f"const SUBS_NOW = {SUBS_SHOW};")   # 不用 Analytics 累計（會因重算而回跳，不可靠）
import time as _time
_TS = int(_time.time())
repl(r"const BUILD_TS = \d+;", f"const BUILD_TS = {_TS};")
json.dump({"ts": _TS}, open(os.path.join(BASE, "docs", "version.json"), "w"))
CINS = load("compet_insights.json", {"updated": "", "industry": [], "kol": []})
repl(r"const CINSIGHT = \{.*?\};\n", "const CINSIGHT = " + j(CINS) + ";\n")
EPS26 = {s["name"]: [{k: e.get(k) for k in ("id", "pub", "subs", "ev", "views", "t", "sch")} for e in s.get("eps26", [])] for s in D["shows"]}
repl(r"const EPS26 = \{.*?\};", "const EPS26 = " + j(EPS26) + ";")
NEWRET = load("studio_newret.json", {"updated": "", "videos": {}})
repl(r"const NEWRET = \{.*?\};\n", "const NEWRET = " + j({"updated": NEWRET.get("updated", ""), "videos": NEWRET.get("videos", {})}) + ";\n")
# 逐日 CTR（Reporting API，見 fetch_reach.py）：每支影片以「上片第 N 天」對齊，最多 28 天
from datetime import date as _date, timedelta as _td
CD = load("ctr_daily.json", {"videos": {}})
_ctrd = {}
for _vid, _v in CD.get("videos", {}).items():
    _ds = sorted(d for d, x in _v.get("d", {}).items() if x[0] > 0)
    if not _ds:
        continue
    _pub, _first = _date.fromisoformat(_v["pub"]), _date.fromisoformat(_ds[0])
    # 報表日期是美西時間、上片日是 UTC：首個有曝光的日期落在上片日 ±1 天內＝有抓到首日，以它當第 0 天；
    # 否則（30 天回補沒涵蓋到上片日）以上片日近似第 0 天，並標記 p＝缺首日
    _partial = _first > _pub + _td(days=1)
    _launch = _pub if _partial else _first
    _n = min((_date.fromisoformat(max(_v["d"])) - _launch).days + 1, 28)
    _I, _C, _E, _ev = [], [], [], _v.get("ev", {})
    for _k in range(_n):
        _dk = (_launch + _td(days=_k)).isoformat()
        _x = _v["d"].get(_dk)
        _I.append(_x[0] if _x else 0)
        _C.append(_x[1] if _x and _x[0] else None)
        _E.append(_ev.get(_dk))
    _ctrd[_vid] = {"s": _launch.isoformat(), "i": _I, "c": _C, **({"e": _E} if any(e is not None for e in _E) else {}),
                   **({"p": 1} if _partial else {})}
repl(r"const CTRD = \{.*?\};\n", "const CTRD = " + j({"u": CD.get("latest", ""), "v": _ctrd}) + ";\n")
# 2027 定位：每集從兩個角度標記——人生階段（準備退休、屆齡退休、傳承、安養）與理財目標（增值、保值、節稅），一律用互動觀看數
# positioning.json：定位聲明、stages、goals、每集人工標記 tags{id:{s,g}}、節目預設 default
POS = load("positioning.json", {})
if POS:
    _tags, _dflt = POS.get("tags", {}), POS.get("default", {})
    _end = _date.fromisoformat(D["endDate"])
    _agg = {"s": {}, "g": {}}
    _un = {}
    for _sh in D["shows"]:
        for _e in _sh.get("eps26", []):
            _tg = _tags.get(_e["id"]) or _dflt.get(_sh["name"]) or {}
            if not (_tg.get("s") or _tg.get("g")):
                _un[_sh["name"]] = _un.get(_sh["name"], 0) + 1
            _new = (_end - _date.fromisoformat(_e["pub"])).days < 7
            _ev = _e.get("ev") or 0
            for _ax, _other in (("s", "g"), ("g", "s")):
                _k = _tg.get(_ax)
                if not _k:
                    continue
                _g = _agg[_ax].setdefault(_k, {"n": 0, "ev": 0, "top": None, "by": {}, "x": {}})
                _g["n"] += 1; _g["ev"] += _ev
                _g["by"][_sh["name"]] = _g["by"].get(_sh["name"], 0) + 1
                if _tg.get(_other):
                    _g["x"][_tg[_other]] = _g["x"].get(_tg[_other], 0) + 1
                if not _new and (_g["top"] is None or _ev > _g["top"]["ev"]):
                    _g["top"] = {"t": _e["t"], "show": _sh["name"], "ev": _ev, "pub": _e["pub"]}
    _blank = {"n": 0, "ev": 0, "top": None, "by": {}, "x": {}}
    POS = {"since": POS.get("since"), "who": POS.get("who"), "what": POS.get("what"), "frame": POS.get("frame"),
           "stages": [{**n, **_agg["s"].get(n["k"], _blank)} for n in POS.get("stages", [])],
           "goals": [{**n, **_agg["g"].get(n["k"], _blank)} for n in POS.get("goals", [])],
           "untagged": _un, "year": D["endDate"][:4]}
repl(r"const POSITION = \{.*?\};\n", "const POSITION = " + j(POS) + ";\n")
# 3. 總量常數
repl(r"const CHANNEL_TOTAL = [^;]+;",
     f"const CHANNEL_TOTAL = {ch['totalViews']}, TOTAL_2026 = {ch['views26']}, EV_LIFE = {ch.get('evLife') or 0}, EV_TOTAL_2026 = {ch.get('ev26') or 0};")
# 4. KPI 八卡
VM = S28.get("viewerMix", {})
kpis = f'''<div class="kpis">
    <div class="card kpi hero">
      <div class="label">訂閱數</div>
      <div class="num">{SUBS_SHOW:,}</div>
      <div class="foot">{("Studio 精確值（" + _SS_WHEN + " 更新）· YouTube 公開值 " + format(ch["subs"], ",")) if SUBS_EXACT else ("YouTube 公開值（三位有效數字、可能延遲數小時）" + ("· Studio 精確 " + format(_SS["n"], ",") + "（" + _SS_WHEN + "）" if _SS.get("n") else "· Studio 後台精確值僅登入可見"))}</div>
    </div>
    <div class="card kpi hero">
      <div class="label">總觀看數</div>
      <div class="num">{(ch.get("evLife") or ch["totalViews"])/10000:.1f}<small>萬</small></div>
      <div class="foot">互動觀看 {(ch.get("evLife") or ch["totalViews"]):,} · 公開 {ch["totalViews"]/10000:.1f}萬（全頻道 {ch["totalVideos"]} 支）</div>
    </div>
    <div class="card kpi hero">
      <div class="label">觀看訂閱轉化率</div>
      <div class="num">{round((ch.get("ev26") or ch["views26"])/ch["subsGained26"])}<small> : 1</small></div>
      <div class="foot">2026：{(ch.get("ev26") or ch["views26"])/10000:.0f}萬互動觀看 ÷ {ch["subsGained26"]:,} 訂閱</div>
    </div>
    <div class="card kpi hero">
      <div class="label">2026 訂閱轉化</div>
      <div class="num">+{ch["subsGained26"]/10000:.2f}<small>萬</small></div>
      <div class="foot">+{ch["subsGained26"]:,}（全期間累計 +{ch["subsGainedLife"]:,}）</div>
    </div>
    <div class="card kpi hero">
      <div class="label">平均觀看時長</div>
      <div class="num">{fmt_dur(ch["avgDur26"])}</div>
      <div class="foot">2026 全頻道（全期間 {fmt_dur(ch["avgDurLife"])}）</div>
    </div>
    <div class="card kpi hero">
      <div class="label">平均完播率</div>
      <div class="num">{ch["avgPct26"]:.1f}<small>%</small></div>
      <div class="foot">2026 平均觀看百分比</div>
    </div>
    <div class="card kpi hero">
      <div class="label">縮圖 CTR（近28天）</div>
      <div class="num">{S28["channel"].get("ctr", 0)}<small>%</small></div>
      <div class="foot">曝光 {S28["channel"].get("impressions", 0)/10000:.0f}萬 · Studio {S28.get("period", "")}</div>
    </div>
    <div class="card kpi hero">
      <div class="label">新觀眾占比（近28天）</div>
      <div class="num">{VM.get("new", 0):.1f}<small>%</small></div>
      <div class="foot">每月觀眾 {VM.get("monthly", 0)/10000:.1f}萬中首次來訪者 · 游離 {VM.get("casual", 0):.1f}% / 一般 {VM.get("regular", 0):.1f}%（Studio 按觀看行為三分）</div>
    </div>
  </div>'''
repl(r'<div class="kpis">.*?\n  </div>', kpis)
# 5. 觀眾輪廓：區塊 badge、性別、年齡、40+、流量
repl(r'<span class="badge demo">示意數據 · 需接 YouTube Studio</span>',
     '<span class="badge real">實 · 2026 YouTube Analytics</span>', optional=True)
repl(r'<span class="badge real">實 · 2026 YouTube Analytics</span>',
     '<span class="badge real">2026 YouTube Analytics</span>', optional=True)
g = D["gender"]
repl(r'<div class="gender-bar">.*?</div>\n      <div class="gender-legend">',
     f'''<div class="gender-bar">
        <div style="width:{g["male"]}%;background:var(--blue)" data-tip="男性觀眾 {g["male"]}%（2026 實際）">男 {g["male"]:.0f}%</div>
        <div style="width:{g["female"]}%;background:var(--pink)" data-tip="女性觀眾 {g["female"]}%（2026 實際）">女 {g["female"]:.0f}%</div>
      </div>
      <div class="gender-legend">''')
AGE_LABELS = [("age13-17", "13–17"), ("age18-24", "18–24"), ("age25-34", "25–34"), ("age35-44", "35–44"),
              ("age45-54", "45–54"), ("age55-64", "55–64"), ("age65-", "65+")]
ages = [(lb, D["age"].get(k, 0)) for k, lb in AGE_LABELS]
mx = max(p for _, p in ages) or 1
cols = "\n        ".join(
    f'<div class="col"><span class="v">{p:.0f}%</span><div class="bar" style="height:{max(p/mx*100,2):.0f}%" data-tip="{lb} 歲：{p}%（2026 實際）"></div><span class="t">{lb}</span></div>'
    for lb, p in ages)
repl(r'<div class="age">.*?\n      </div>', f'<div class="age">\n        {cols}\n      </div>')
repl(r'<span class="age40"[^>]*>40\+ 佔 ≈?\d+%</span>',
     f'<span class="age40" data-tip="35–44 取一半＋45 歲以上各組加總（2026 實際）">40+ 佔 {D["age40"]:.0f}%</span>')
repl(r'\.age40\{font-size:11px;font-weight:600;color:#f09dc2;border:1\.5px dashed rgba\(224,86,143,\.55\);',
     '.age40{font-size:11px;font-weight:600;color:#8fc1ff;border:1px solid rgba(61,139,253,.45);', optional=True)
rows = "\n        ".join(
    f'<div class="row"><span class="name">{t["type"]}</span><div class="track"><div class="fill" style="width:{t["pct"]}%" data-tip="{t["type"]} {t["pct"]}%（2026 實際）"></div></div><span class="val">{t["pct"]:.0f}%</span></div>'
    for t in D["traffic"])
repl(r'<h3>流量來源</h3>\n      <div class="rows">.*?\n      </div>',
     f'<h3>流量來源</h3>\n      <div class="rows">\n        {rows}\n      </div>')
# 6. 頁首圖例與資料時間
repl(r'<span>資料時間 [^<]+</span>', f'<span>資料時間 {D["generated"].replace("-", "/")}（數據至 {D["endDate"].replace("-", "/")}）</span>')
repl(r'<span><span class="dot"></span>公開數據實抓</span>\s*<span><span class="dot demo"></span>示意 · 待接 YouTube Studio</span>',
     '<span><span class="dot"></span>YouTube Analytics 官方數據</span>', optional=True)
repl(r'<span><span class="dot demo"></span>「≈」示意：CTR、新舊觀眾比（API 未提供）</span>',
     f'<span><span class="dot"></span>CTR／新觀眾：Studio 近 28 天（{S28.get("period", "")}）</span>', optional=True)
# 圖例日期區間每次跟著 studio28.json 的 period 更新（上一行只在首次轉換時命中，之後靠這行）
repl(r'<span><span class="dot"></span>CTR／新觀眾：Studio 近 28 天（[^）]*）</span>',
     f'<span><span class="dot"></span>CTR／新觀眾：Studio 近 28 天（{S28.get("period", "")}）</span>', optional=True)
# 7. 頁尾資料說明
repl(r'<footer class="src">.*?</footer>',
     f'''<footer class="src">
  <b>⚠️ YouTube 於 2026/8/24 起變更觀看數計法</b>：開始播放即計一次觀看（長片原需觀看 30 秒），本頻道數據自 8/27 起反映，公開觀看數約為舊口徑 2 倍以上，<b>不可與先前時序直接比較</b>。因此<b>本站所有觀看數（頻道、節目、逐支、平均、占比、轉化率）一律採用互動觀看數</b>（engaged views；定義未變、8/27 前與公開觀看數幾乎相同），小字「公開 N」為 YouTube 頁面顯示的公開觀看數；Analytics 尚未處理完的新片（48–72 小時）暫以公開數顯示並標「互動 處理中」。競品頁僅有公開數據，所有頻道同受影響。<br>
  <b>資料說明</b> — 觀看數為互動觀看數（YouTube Analytics）；時長、訂閱轉化、觀眾輪廓來自 <b>YouTube Analytics API</b>（頻道擁有者授權，統計至 {D["endDate"].replace("-", "/")}）；<b>縮圖 CTR、曝光、新觀眾占比</b>來自 <b>YouTube Studio</b>（新觀眾占比為 Studio「觀眾（按觀看行為）」三分法：新觀眾／游離／一般，母數為每月觀眾人數）（近 28 天：{S28.get("period", "")}，API 未提供此三項，更新時需重新自 Studio 抓取）。「2026」為該期間實際發生之觀看／訂閱（含舊影片今年的觀看）；「2026 集數」與「平均單支觀看」以 2026 上片影片計。<b>平均更新週期以天計</b>，自該節目 2026 年首支上片日起算。<b>新觀眾比</b>＝Studio 逐支影片「自上傳至今」新觀眾佔非重複觀眾比例（YouTube 僅提供上傳 90 天內且資料量足夠之影片，其餘顯示 —；節目值＝有資料集數之觀看加權，每週更新）。訂閱轉化數＝該影片觀看頁產生的訂閱；觀看訂閱轉化率＝觀看數 ÷ 訂閱轉化數（愈低愈好）。節目數據以 10 檔播放清單歸屬（{sum(s["n"] for s in D["shows"])} 支）；Shorts 與清單外影片計入頻道總量、不入節目卡。
</footer>''')

open(HTML, "w", encoding="utf-8").write(html)
print("✅ applied to", HTML)
