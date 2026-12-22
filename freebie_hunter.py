#!/usr/bin/env python3
"""Freebie Hunter pipeline (OpenClaw Challenge prototype).

Keenable search (public queries only) -> TeleAI Xing scoring -> structured daily report.
Keys stay in registered connectors (custom.keenable / custom.teleai); none in files.
Usage: freebie_hunter.py [output_dir]
"""
import json, subprocess, sys, datetime, pathlib

KEENABLE = "/home/hatch/workspace/custom-connectors/custom.keenable/bin/keenable.py"
TELEAI = "/home/hatch/workspace/custom-connectors/custom.teleai/bin/client.py"
QUERIES = [
    "free VPS no credit card December 2026 giveaway",
    "free AI API credits no credit card required developer offer",
    "free cloud server trial no card 2026 promotion",
]

def run(cmd, timeout=180):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[1]} failed: {r.stderr[-500:]}")
    return json.loads(r.stdout)

def main():
    out_dir = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M CST")
    candidates = []
    for q in QUERIES:
        res = run(["python3", KEENABLE, "search", q, "5"])
        for r in res.get("results", []):
            candidates.append({"query": q, **r})
    # dedupe by url
    seen, uniq = set(), []
    for c in candidates:
        if c["url"] not in seen:
            seen.add(c["url"]); uniq.append(c)
    prompt = (
        "你是免费羊毛筛选员。下面是公开搜索结果（标题/链接/摘录）。逐条评估，输出中文 Markdown 表格，"
        "列：名称 | 送什么 | 真实性(高/中/低+一句理由) | 绑卡风险(无/疑似/明确) | 截止时间(摘录没写就写未公布) | "
        "值得领评分(0-10) | 链接。只依据摘录，不要编造摘录里没有的金额和日期。最后给一句总结：今天最值得看的一条。\n\n"
        + json.dumps(uniq[:10], ensure_ascii=False)[:9000]
    )
    out = run(["python3", TELEAI, "chat", prompt, "6144"], timeout=300)
    report_md = out["choices"][0]["message"]["content"]
    usage = out.get("usage", {})
    report = (f"# 免费羊毛猎手日报 — {stamp}\n\n"
              f"搜索层 Keenable（{len(QUERIES)} 组公开搜索词，去重后 {len(uniq)} 条候选）→ "
              f"大脑 TeleAI Xing4.1-Preview 筛选打分（tokens: {usage.get('total_tokens','?')}）。\n\n"
              + report_md + "\n")
    (out_dir / "freebie-hunter-report.md").write_text(report, encoding="utf-8")
    (out_dir / "freebie-hunter-raw.json").write_text(
        json.dumps({"generated_at": stamp, "queries": QUERIES, "candidates": uniq,
                    "usage": usage}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(report)

if __name__ == "__main__":
    main()
