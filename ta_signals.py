#!/usr/bin/env python3
"""TA 需求訊號：用行為而不是年齡辨認「準備退休、屆齡退休、傳承、安養」的觀眾（JL 2026-12-20 指示）。
讀 episode_metrics.json 與 comments.json，逐集輸出：
  need      標題屬於哪一種需求（退休／傳承／安養，沒有就是空）
  rel_need  推薦來源影片裡，標題是需求類的觀看次數與占列出來源的比例（觀眾進來前在看什麼）
  search    需求搜尋字詞帶進的觀看次數
  self      留言裡自述處境的則數（comments.json 每支最多 30 則）
  p45／p55  45 歲以上、55 歲以上觀看占比（只當背景，不當 TA 的定義）
用法：python3 ta_signals.py [天數=全部] → 印表並寫 ta_signals.json"""
import json, os, sys
from datetime import date, timedelta
BASE = os.path.dirname(os.path.abspath(__file__))
NEEDS = {"退休": ["退休", "養老", "年金", "勞退", "勞保", "樂齡"],
         "傳承": ["傳承", "遺產", "繼承", "贈與", "信託", "遺囑", "留給", "給孩子", "給小孩"],
         "安養": ["安養", "長照", "照護", "看護", "失智"]}
CORE = [k for v in NEEDS.values() for k in v]
SELF = ["我退休", "退休了", "退休後", "退休族", "爸媽", "父母", "繼承", "遺產", "贈與", "信託", "長照", "安養", "看護"]
E = json.load(open(os.path.join(BASE, "episode_metrics.json")))["videos"]
C = json.load(open(os.path.join(BASE, "comments.json")))
since = (date.today() - timedelta(days=int(sys.argv[1]))).isoformat() if len(sys.argv) > 1 else ""
out = {}
for vid, x in E.items():
    if not x.get("ev") or x["pub"] < since:
        continue
    rel = x.get("related", [])
    rel_need = sum(r[2] for r in rel if any(k in r[0] for k in CORE))
    rel_tot = sum(r[2] for r in rel) or 1
    a = x.get("age", {})
    p55 = a.get("55-64", 0) + a.get("65-", 0)
    cm = C.get(vid, {}).get("comments", []) if isinstance(C.get(vid), dict) else []
    out[vid] = {"show": x["show"], "pub": x["pub"], "title": x["title"], "ev": x["ev"], "subs": x.get("subs"),
                "need": [n for n, ks in NEEDS.items() if any(k in x["title"] for k in ks)],
                "rel_need": rel_need, "rel_need_pct": round(rel_need / rel_tot * 100),
                "search": sum(n for t, n in x.get("search", []) if any(k in t for k in CORE)),
                "self": sum(1 for m in cm if any(k in m["text"] for k in SELF)), "comments": len(cm),
                "p45": round(p55 + a.get("45-54", 0), 1), "p55": round(p55, 1)}
json.dump({"updated": date.today().isoformat(), "videos": out}, open(os.path.join(BASE, "ta_signals.json"), "w"), ensure_ascii=False, indent=1)
for vid, r in sorted(out.items(), key=lambda kv: -kv[1]["rel_need"]):
    print(r["pub"], r["show"][:8], "需求", "／".join(r["need"]) or "—", "| 推薦來源含需求", r["rel_need"], f'({r["rel_need_pct"]}%)',
          "| 搜尋", r["search"], "| 自述", f'{r["self"]}/{r["comments"]}', "| 45+", r["p45"], "55+", r["p55"], "|", r["title"][:26])
