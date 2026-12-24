#!/usr/bin/env python3
"""公考备考教练统一数据操作 CLI（全部输出 JSON）。

子命令：
  load             恢复并输出完整诊断摘要（同时幂等确保工作区目录存在）
  queue-list       查看网站送入的待讲错题队列 (学习数据/wrong_queue.json)
  queue-pop        将已精讲归档的 qid 移出待讲队列
  add-wrong        创建或更新标准行测错题卡（自动算三连绿排期并同步 Bases 字段）
  review-due       列出当前到期的复刷题目（错题卡 + 网站到期合并）
  review-update    记录一次错题卡无泄题复习结果并重算三连绿排期
  import-sessions  将网站 sessions 中的整卷/专项记录幂等导入 成绩记录/
  add-score        手工录入纸质卷/模考成绩到 成绩记录/
  shenlun-drafts   查看网站申论草稿箱 slDrafts
  log-shenlun      归档一篇申论作答与批改记录到 申论练笔/
  set-plan         更新 学习计划/今日计划.md
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

from gwy_lib import (
    MODULE_META,
    STATUS_TO_RES,
    analyze_workspace,
    atomic_write,
    compute_srs_from_history,
    dump_frontmatter,
    load_site_meta,
    load_wall_state,
    load_wrong_queue,
    normalize_mod,
    parse_frontmatter,
    parse_iso_date,
    parse_today,
    resolve_obsidian_root,
    resolve_site_root,
    sanitize_filename,
    save_wrong_queue,
)
from init_workspace import init_workspace


def cmd_load(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    site_root = resolve_site_root(args.site_root)
    today = parse_today(args.today)
    init_res = init_workspace(obs_root)
    snap = analyze_workspace(obs_root, site_root, today)
    return {
        "ok": True,
        "initialized_created": init_res["created"],
        **snap,
    }


def cmd_queue_list(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    items = load_wrong_queue(obs_root)
    return {"ok": True, "count": len(items), "items": items}


def cmd_queue_pop(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    items = load_wrong_queue(obs_root)
    remove_set = set(args.qids or [])
    if args.all:
        remaining: List[Dict[str, Any]] = []
        removed = len(items)
    else:
        remaining = [x for x in items if str(x.get("qid") or "") not in remove_set]
        removed = len(items) - len(remaining)
    save_wrong_queue(obs_root, remaining)
    return {"ok": True, "removed": removed, "remaining": len(remaining)}


def cmd_add_wrong(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    site_root = resolve_site_root(args.site_root)
    today = parse_today(args.today)
    init_workspace(obs_root)

    site_meta = load_site_meta(site_root)
    qid = args.qid.strip()
    meta_info = site_meta["qid_map"].get(qid, {})

    mod_id = normalize_mod(args.module or meta_info.get("mod") or "cs")
    mod_name = MODULE_META[mod_id]["name"]
    region = args.region or meta_info.get("region") or (qid.split("-")[0] if "-" in qid else "国考")
    year = args.year or meta_info.get("year") or today.year
    topic = args.topic or (" / ".join(meta_info.get("topics", [])[:2]) if meta_info else "综合")

    res_code = STATUS_TO_RES.get(args.status, "bad")
    history = [{"date": today.isoformat(), "res": res_code, "sec": args.sec or 0, "note": "首次归档"}]
    srs = compute_srs_from_history(history, today)

    folder = obs_root / "错题本" / mod_name
    folder.mkdir(parents=True, exist_ok=True)
    fname = sanitize_filename(f"{qid}-{topic[:24]}") + ".md"
    out_path = folder / fname

    # If same qid card already exists, update it in place instead of creating duplicate
    existing = list((obs_root / "错题本").rglob(f"{sanitize_filename(qid)}*.md"))
    if existing:
        out_path = existing[0]

    fm = {
        "type": "gwy-wrong",
        "qid": qid,
        "region": region,
        "year": year,
        "module": mod_name,
        "topic": topic,
        "status": srs["status"],
        "error_type": args.error_type or "思路卡壳",
        "green_streak": srs["green_streak"],
        "mastered": srs["mastered"],
        "last_review": srs["last_date"],
        "next_review": srs["next_review"],
        "sec": args.sec or 0,
        "ans": args.ans or "",
        "picked": args.picked or "",
        "tags": ["公考错题", mod_name, region],
    }

    body_parts = [
        dump_frontmatter(fm),
        "",
        f"# {qid}｜{mod_name} · {topic}",
        "",
        f"> **状态**：{srs['trajectory']} {srs['status']}（连绿 `{srs['green_streak']}/3`） ｜ **下次复刷**：`{srs['next_review'] or '已稳固'}` ｜ **耗时**：`{args.sec or 0}s` ｜ **答案/作答**：`{args.ans or '-'} / {args.picked or '-'}`",
        "",
        "## 原题题干",
        args.stem.strip() if args.stem else "（见真题墙原题）",
        "",
        "## 速解思路与考点定位",
        args.analysis.strip() if args.analysis else "（待补充）",
        "",
        "## 错因诊断与避坑红线",
        f"- **错因类型**：{args.error_type or '思路卡壳'}",
        f"- **考场口诀**：{args.takeaway.strip() if args.takeaway else '做题前先定题型与红线，不恋战。'}",
        "",
        "## 复习轨迹",
        "| 日期 | 结果 | 耗时(秒) | 备注 |",
        "| :--- | :---: | ---: | :--- |",
        f"| {today.isoformat()} | {srs['status']} | {args.sec or 0} | 首次归档 |",
        "",
    ]
    atomic_write(out_path, "\n".join(body_parts))
    return {
        "ok": True,
        "path": str(out_path),
        "rel_path": str(out_path.relative_to(obs_root)),
        "qid": qid,
        "module": mod_name,
        "srs": srs,
    }


def cmd_review_due(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    site_root = resolve_site_root(args.site_root)
    today = parse_today(args.today)
    snap = analyze_workspace(obs_root, site_root, today)
    due = snap["due_items"]
    if args.module:
        target_mod = normalize_mod(args.module)
        due = [x for x in due if x.get("mod_id") == target_mod]
    return {"ok": True, "today": today.isoformat(), "count": len(due), "items": due[: args.limit]}


def _parse_review_table(body: str) -> List[Dict[str, Any]]:
    rows = []
    for line in body.splitlines():
        m = re.match(r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*(会|半会|不会)\s*\|\s*(\d+)\s*\|\s*(.*?)\s*\|$", line.strip())
        if m:
            rows.append(
                {
                    "date": m.group(1),
                    "res": STATUS_TO_RES.get(m.group(2), "bad"),
                    "sec": int(m.group(3)),
                    "note": m.group(4),
                }
            )
    return rows


def cmd_review_update(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    today = parse_today(args.today)
    qid = args.qid.strip()
    matches = list((obs_root / "错题本").rglob(f"{sanitize_filename(qid)}*.md"))
    if not matches:
        # fallback: scan frontmatter
        for p in (obs_root / "错题本").rglob("*.md"):
            fm, _ = parse_frontmatter(p.read_text(encoding="utf-8"))
            if str(fm.get("qid") or "") == qid:
                matches = [p]
                break
    if not matches:
        return {"ok": False, "error": f"未在错题本找到题卡：{qid}"}

    card_path = matches[0]
    text = card_path.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    rows = _parse_review_table(body)
    res_code = STATUS_TO_RES.get(args.status, "bad")
    rows.append({"date": today.isoformat(), "res": res_code, "sec": args.sec or 0, "note": args.note or "间隔复刷"})
    srs = compute_srs_from_history(rows, today)

    fm["status"] = srs["status"]
    fm["green_streak"] = srs["green_streak"]
    fm["mastered"] = srs["mastered"]
    fm["last_review"] = srs["last_date"]
    fm["next_review"] = srs["next_review"]
    if args.sec:
        fm["sec"] = args.sec

    new_row = f"| {today.isoformat()} | {srs['status']} | {args.sec or 0} | {args.note or '间隔复刷'} |"
    if "## 复习轨迹" in body:
        body = body.rstrip() + "\n" + new_row + "\n"
    else:
        body = (
            body.rstrip()
            + "\n\n## 复习轨迹\n| 日期 | 结果 | 耗时(秒) | 备注 |\n| :--- | :---: | ---: | :--- |\n"
            + new_row
            + "\n"
        )

    # Refresh top status callout line if present
    status_line = f"> **状态**：{srs['trajectory']} {srs['status']}（连绿 `{srs['green_streak']}/3`） ｜ **下次复刷**：`{srs['next_review'] or '已稳固'}` ｜ **耗时**：`{fm.get('sec', 0)}s` ｜ **答案/作答**：`{fm.get('ans', '-') or '-'} / {fm.get('picked', '-') or '-'}`"
    body = re.sub(r"^> \*\*状态\*\*：.*$", status_line, body, count=1, flags=re.M)

    atomic_write(card_path, dump_frontmatter(fm) + "\n" + body.lstrip("\n"))
    return {
        "ok": True,
        "path": str(card_path),
        "qid": qid,
        "srs": srs,
    }


def _session_weak_mod(mod_stats: Dict[str, Any]) -> str:
    worst_label = ""
    worst_score = -1.0
    for mid, st in (mod_stats or {}).items():
        done = int(st.get("done") or 0)
        if done <= 0:
            continue
        ok = int(st.get("ok") or 0)
        sec = float(st.get("sec") or 0)
        acc = ok * 100.0 / done
        avg_sec = sec / done if sec > 0 else 0
        redline = MODULE_META.get(mid, {}).get("redline_sec", 60)
        score = (100.0 - acc) + max(0.0, (avg_sec - redline) * 1.2)
        if score > worst_score:
            worst_score = score
            name = MODULE_META.get(mid, {}).get("short", mid)
            worst_label = f"{name}({acc:.0f}%/{avg_sec:.0f}s)"
    return worst_label


def cmd_import_sessions(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    init_workspace(obs_root)
    wall = load_wall_state(obs_root)
    sessions = wall.get("sessions") or []

    existing_ids = set()
    for p in (obs_root / "成绩记录").glob("*.md"):
        fm, _ = parse_frontmatter(p.read_text(encoding="utf-8"))
        if fm.get("session_id"):
            existing_ids.add(str(fm["session_id"]))

    imported = []
    for s in sessions:
        sid = str(s.get("id") or "")
        if not sid or sid in existing_ids:
            continue
        done = int(s.get("done") or 0)
        if done < args.min_done:
            continue
        d = parse_iso_date(str(s.get("ts") or "")) or dt.date.today()
        title = str(s.get("title") or s.get("paperId") or "行测测验")
        paper_id = str(s.get("paperId") or title)
        region = paper_id.split("-")[0] if "-" in paper_id else "综合"
        sw = s.get("scoreWeighted") or {}
        score = float(sw.get("score100") or s.get("rate") or 0)
        rate = float(s.get("rate") or 0)
        total = int(s.get("total") or done)
        sec = float(s.get("sec") or 0)
        dur_min = round(sec / 60.0, 1)
        weak_mod = _session_weak_mod(s.get("modStats") or {})

        fm = {
            "type": "gwy-score",
            "date": d.isoformat(),
            "region": region,
            "paper": title,
            "mode": str(s.get("mode") or "exam"),
            "score": round(score, 1),
            "rate": round(rate, 1),
            "done": done,
            "total": total,
            "duration_min": dur_min,
            "weak_mod": weak_mod,
            "session_id": sid,
            "tags": ["公考成绩", region],
        }

        mod_rows = [
            "| 模块 | 已答/总题 | 正确率 | 总耗时 | 单题均时 | 红线 | 诊断 |",
            "| :--- | :---: | ---: | ---: | ---: | ---: | :---: |",
        ]
        for mid, st in (s.get("modStats") or {}).items():
            mdone = int(st.get("done") or 0)
            mtotal = int(st.get("total") or 0)
            if mdone == 0 and mtotal == 0:
                continue
            mok = int(st.get("ok") or 0)
            msec = float(st.get("sec") or 0)
            macc = round(mok * 100.0 / mdone, 1) if mdone else 0.0
            mavg = round(msec / mdone, 1) if mdone and msec > 0 else 0.0
            meta = MODULE_META.get(mid, {"name": mid, "redline_sec": 60, "target_acc": 75})
            flag = "—" if mdone == 0 else ("🔴 超时" if mavg > meta["redline_sec"] * 1.25 else ("🟡 偏弱" if macc < meta["target_acc"] else "⚡ 达标"))
            mod_rows.append(
                f"| {meta['name']} | {mdone}/{mtotal} | {macc}% | {int(msec)}s | {mavg}s | ≤{meta['redline_sec']}s | {flag} |"
            )

        wrong_ids = s.get("wrongIds") or []
        wrong_preview = ", ".join(f"`{w}`" for w in wrong_ids[:15]) + (f" …等共 {len(wrong_ids)} 题" if len(wrong_ids) > 15 else "")

        content = "\n".join(
            [
                dump_frontmatter(fm),
                "",
                f"# {d.isoformat()}｜{title}",
                "",
                f"> **加权估分**：`{round(score, 1)}` ｜ **正确率**：`{round(rate, 1)}%`（{done}/{total} 题） ｜ **用时**：`{dur_min} 分钟` ｜ **最弱/超时板块**：{weak_mod or '—'}",
                "",
                "## 分板块得分与控速诊断",
                *mod_rows,
                "",
                "## 错题与未答题快照",
                wrong_preview or "无错题",
                "",
                "## 复盘结论（教练补充）",
                "- ",
                "",
            ]
        )
        fname = sanitize_filename(f"{d.isoformat()}-{paper_id}-{sid[-4:]}") + ".md"
        out_path = obs_root / "成绩记录" / fname
        atomic_write(out_path, content)
        imported.append({"session_id": sid, "path": str(out_path), "paper": title, "score": round(score, 1)})

    return {"ok": True, "imported_count": len(imported), "imported": imported}


def cmd_add_score(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    init_workspace(obs_root)
    d = parse_today(args.date).isoformat()
    fm = {
        "type": "gwy-score",
        "date": d,
        "region": args.region,
        "paper": args.paper,
        "mode": args.mode or "paper",
        "score": round(args.score, 1),
        "rate": round(args.rate, 1),
        "done": args.done,
        "total": args.total,
        "duration_min": round(args.duration_min, 1),
        "weak_mod": args.weak_mod or "",
        "session_id": "",
        "tags": ["公考成绩", args.region],
    }
    content = "\n".join(
        [
            dump_frontmatter(fm),
            "",
            f"# {d}｜{args.paper}",
            "",
            f"> **得分**：`{round(args.score, 1)}` ｜ **正确率**：`{round(args.rate, 1)}%`（{args.done}/{args.total}） ｜ **用时**：`{round(args.duration_min, 1)} 分钟` ｜ **最弱板块**：{args.weak_mod or '—'}",
            "",
            "## 复盘要点",
            args.notes.strip() if args.notes else "- ",
            "",
        ]
    )
    fname = sanitize_filename(f"{d}-{args.region}-{args.paper}") + ".md"
    out_path = obs_root / "成绩记录" / fname
    atomic_write(out_path, content)
    return {"ok": True, "path": str(out_path), "rel_path": str(out_path.relative_to(obs_root))}


def cmd_shenlun_drafts(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    wall = load_wall_state(obs_root)
    drafts = []
    for k, text in (wall.get("slDrafts") or {}).items():
        clean = str(text or "").strip()
        if not clean:
            continue
        drafts.append(
            {
                "id": k,
                "word_count": len(re.sub(r"\s+", "", clean)),
                "updated_at": (wall.get("slDraftTimes") or {}).get(k, ""),
                "content": clean,
            }
        )
    return {"ok": True, "count": len(drafts), "drafts": drafts}


def cmd_log_shenlun(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    init_workspace(obs_root)
    d = parse_today(args.date).isoformat()
    wc = args.word_count or len(re.sub(r"\s+", "", args.draft or ""))
    fm = {
        "type": "gwy-shenlun",
        "date": d,
        "region": args.region,
        "paper": args.paper,
        "qtype": args.qtype,
        "score": args.score,
        "full_score": args.full_score,
        "word_count": wc,
        "tags": ["申论练笔", args.region, args.qtype],
    }
    content = "\n".join(
        [
            dump_frontmatter(fm),
            "",
            f"# {d}｜{args.paper}（{args.qtype}）",
            "",
            f"> **考区**：{args.region} ｜ **估分**：`{args.score} / {args.full_score}` ｜ **字数**：`{wc}`",
            "",
            "## 我的作答",
            args.draft.strip() if args.draft else "（见网站申论草稿箱）",
            "",
            "## 踩分批改与失分点",
            args.feedback.strip() if args.feedback else "（待补充）",
            "",
            "## 升格参考答案",
            args.improved.strip() if args.improved else "（待补充）",
            "",
        ]
    )
    fname = sanitize_filename(f"{d}-{args.region}-{args.paper}-{args.qtype}") + ".md"
    out_path = obs_root / "申论练笔" / fname
    atomic_write(out_path, content)
    return {"ok": True, "path": str(out_path), "rel_path": str(out_path.relative_to(obs_root))}


def cmd_set_plan(args: argparse.Namespace) -> Dict[str, Any]:
    obs_root = resolve_obsidian_root(args.obsidian_root)
    init_workspace(obs_root)
    d = parse_today(args.date).isoformat()
    out_path = obs_root / "学习计划/今日计划.md"
    content = f"---\ntype: gwy-plan\ndate: {d}\n---\n\n{args.content.strip()}\n"
    atomic_write(out_path, content)
    return {"ok": True, "path": str(out_path)}


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--obsidian-root", default=argparse.SUPPRESS)
    common.add_argument("--site-root", default=argparse.SUPPRESS)
    common.add_argument("--today", default=argparse.SUPPRESS)

    p = argparse.ArgumentParser(description="公考备考教练数据操作 CLI")
    p.add_argument("--obsidian-root", default=None)
    p.add_argument("--site-root", default=None)
    p.add_argument("--today", default=None)

    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("load", parents=[common], help="恢复并输出诊断快照")

    sub.add_parser("queue-list", parents=[common], help="列出网站待讲错题队列")

    qp = sub.add_parser("queue-pop", parents=[common], help="移出待讲错题队列")
    qp.add_argument("qids", nargs="*")
    qp.add_argument("--all", action="store_true")

    aw = sub.add_parser("add-wrong", parents=[common], help="归档行测错题卡")
    aw.add_argument("--qid", required=True)
    aw.add_argument("--module", default="")
    aw.add_argument("--region", default="")
    aw.add_argument("--year", type=int, default=0)
    aw.add_argument("--topic", default="")
    aw.add_argument("--status", default="不会", choices=["会", "半会", "不会"])
    aw.add_argument("--error-type", default="思路卡壳")
    aw.add_argument("--sec", type=int, default=0)
    aw.add_argument("--ans", default="")
    aw.add_argument("--picked", default="")
    aw.add_argument("--stem", default="")
    aw.add_argument("--analysis", default="")
    aw.add_argument("--takeaway", default="")

    rd = sub.add_parser("review-due", parents=[common], help="列出到期复刷题目")
    rd.add_argument("--module", default="")
    rd.add_argument("--limit", type=int, default=15)

    ru = sub.add_parser("review-update", parents=[common], help="记录一次错题复刷结果")
    ru.add_argument("--qid", required=True)
    ru.add_argument("--status", required=True, choices=["会", "半会", "不会"])
    ru.add_argument("--sec", type=int, default=0)
    ru.add_argument("--note", default="")

    imp = sub.add_parser("import-sessions", parents=[common], help="导入网站整卷/专项会话")
    imp.add_argument("--min-done", type=int, default=5)

    sc = sub.add_parser("add-score", parents=[common], help="手工录入套卷成绩")
    sc.add_argument("--region", required=True)
    sc.add_argument("--paper", required=True)
    sc.add_argument("--score", type=float, required=True)
    sc.add_argument("--rate", type=float, default=0.0)
    sc.add_argument("--done", type=int, default=0)
    sc.add_argument("--total", type=int, default=90)
    sc.add_argument("--duration-min", type=float, default=90.0)
    sc.add_argument("--mode", default="paper")
    sc.add_argument("--weak-mod", default="")
    sc.add_argument("--notes", default="")
    sc.add_argument("--date", default=None)

    sub.add_parser("shenlun-drafts", parents=[common], help="查看网站申论草稿箱")

    sl = sub.add_parser("log-shenlun", parents=[common], help="归档申论练笔与批改")
    sl.add_argument("--region", required=True)
    sl.add_argument("--paper", required=True)
    sl.add_argument("--qtype", required=True)
    sl.add_argument("--score", type=float, required=True)
    sl.add_argument("--full-score", type=float, required=True)
    sl.add_argument("--word-count", type=int, default=0)
    sl.add_argument("--draft", default="")
    sl.add_argument("--feedback", default="")
    sl.add_argument("--improved", default="")
    sl.add_argument("--date", default=None)

    sp = sub.add_parser("set-plan", parents=[common], help="更新今日计划")
    sp.add_argument("--content", required=True)
    sp.add_argument("--date", default=None)

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    dispatch = {
        "load": cmd_load,
        "queue-list": cmd_queue_list,
        "queue-pop": cmd_queue_pop,
        "add-wrong": cmd_add_wrong,
        "review-due": cmd_review_due,
        "review-update": cmd_review_update,
        "import-sessions": cmd_import_sessions,
        "add-score": cmd_add_score,
        "shenlun-drafts": cmd_shenlun_drafts,
        "log-shenlun": cmd_log_shenlun,
        "set-plan": cmd_set_plan,
    }
    res = dispatch[args.cmd](args)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
