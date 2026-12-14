# -*- coding: utf-8 -*-
"""对已启动的服务做一次端到端冒烟测试。用法：python tools/smoke.py [base_url]"""
import json
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8848"


def show(title: str, payload) -> None:
    print(f"\n=== {title}")
    print(json.dumps(payload, ensure_ascii=False, indent=2)[:1200])


def main() -> int:
    with httpx.Client(base_url=BASE, timeout=30) as c:
        health = c.get("/api/health").json()
        show("health", health)

        page = c.get("/")
        print(f"\n=== index: {page.status_code}, {len(page.text)} bytes, "
              f"title={'人味工坊' in page.text}")

        css = c.get("/static/style.css")
        js = c.get("/static/app.js")
        print(f"=== assets: css={css.status_code}/{len(css.text)}B js={js.status_code}/{len(js.text)}B")

        sample = c.get("/api/sample").json()["text"]
        print(f"\n=== sample: {len(sample)} chars")

        base_items = c.get("/api/history").json()["items"]
        base_ids = {item["id"] for item in base_items}

        analyzed = c.post("/api/analyze", json={"text": sample}).json()
        print(f"=== analyze: AI 味 {analyzed['score']} ({analyzed['level']['label']})")
        for f in analyzed["features"][:4]:
            print(f"    - {f['label']}: {f['score']}  {f['detail']}")

        res = c.post("/api/rewrite", json={"text": sample, "engine": "rule", "strength": 0.75}).json()
        print(f"\n=== rewrite(rule): {res['before']['score']} → {res['after']['score']} "
              f"({res['elapsed_ms']}ms, engine={res['engine']})")
        print("    规则:", "；".join(res["applied_labels"]))
        print("    改写后:\n" + res["text"])

        hybrid = c.post("/api/rewrite", json={"text": sample, "engine": "hybrid", "strength": 0.6})
        hb = hybrid.json()
        print(f"\n=== rewrite(hybrid): {hybrid.status_code}, engine={hb.get('engine')}, notes={hb.get('notes')}")

        cfg = c.get("/api/config").json()
        print(f"\n=== config: base_url={cfg['base_url']!r} model={cfg['model']!r} "
              f"key_set={cfg['api_key_set']} llm={health['llm_configured']}")

        diff_blocks = res.get("diff", [])
        print(f"=== diff blocks: {len(diff_blocks)}")

        # 术语白名单：设置 → 改写 → 校验 → 还原
        c.put("/api/config", json={"whitelist": ["赋能", "抓手"]})
        wl_text = "首先，我们要用抓手赋能一线，形成闭环。"
        wl_res = c.post("/api/rewrite", json={"text": wl_text, "engine": "rule", "strength": 1.0}).json()
        print(f"=== whitelist: {wl_res['text']!r}")
        wl_ok = "赋能" in wl_res["text"] and "抓手" in wl_res["text"] and "闭环" not in wl_res["text"]
        print(f"    preserved={wl_ok}")
        c.put("/api/config", json={"whitelist": []})

        # 历史记录：改写自动入库 → 列表 → 详情 → 清理本次产生的记录
        rid = res.get("id")
        hist = c.get("/api/history?limit=20").json()
        found = any(item["id"] == rid for item in hist["items"])
        print(f"\n=== history: id={rid} listed={found} total={hist['total']}")
        hist_ok = bool(rid) and found
        if hist_ok:
            detail = c.get(f"/api/history/{rid}").json()
            print(f"    详情: {detail['before']['score']} → {detail['after']['score']}, "
                  f"diff={len(detail['diff'])}, applied={detail['applied_labels']}")
            hist_ok = detail["text"] == res["text"]

        new_ids = [item["id"] for item in c.get("/api/history?limit=50").json()["items"]
                   if item["id"] not in base_ids]
        for nid in new_ids:
            c.delete(f"/api/history/{nid}")
        print(f"    清理测试记录 {len(new_ids)} 条，剩余 {c.get('/api/history').json()['total']} 条")

    ok = (health.get("ok") and page.status_code == 200
          and res["after"]["score"] < res["before"]["score"] and wl_ok and hist_ok)
    print("\nSMOKE", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())