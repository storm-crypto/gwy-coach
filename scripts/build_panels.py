#!/usr/bin/env python3
"""公考双面板生成器：
1. Obsidian 原生总控看板（备考看板.md，含 Callouts + Mermaid 图表 + 7大模块体检 + 薄弱考点 + 内嵌 Bases 交互数据库）
2. 本地轻量 HTML 可视化驾驶舱（可视化面板/index.html，零外部依赖，支持 --open 直接打开）
"""
from __future__ import annotations

import argparse
import html
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

from gwy_lib import (
    SITE_URL,
    analyze_workspace,
    atomic_write,
    parse_today,
    resolve_obsidian_root,
    resolve_site_root,
)
from init_workspace import init_workspace


def e(val: Any) -> str:
    return html.escape(str(val if val is not None else ""))


def render_obsidian_dashboard(snap: Dict[str, Any]) -> str:
    kpi = snap["kpi"]
    mods = snap["modules"]
    weak_topics = snap["weak_topics"]
    due_items = snap["due_items"]
    wrong_queue = snap["wrong_queue"]
    sessions = snap["site_sessions"]
    scores = snap["score_records"]
    sl_records = snap["shenlun_records"]
    sl_drafts = snap["shenlun_drafts"]

    # Mermaid xychart-beta for 7 modules accuracy
    tested_mods = [m for m in mods if m["attempts"] > 0]
    x_labels = ", ".join(f'"{m["short"]}"' for m in mods)
    y_vals = ", ".join(str(m["accuracy"]) for m in mods)
    target_vals = ", ".join(str(m["target_acc"]) for m in mods)

    lines: List[str] = [
        "---",
        "title: 公考备考总控看板",
        f"updated: {snap['generated_at']}",
        "cssclasses: [wide-page]",
        "---",
        "",
        "# 🏛️ 公考备考总控看板（广东省考 + 国考双线）",
        "",
        f"> [!info] 实时同步快照（更新时间：`{snap['generated_at']}`）",
        f"> - **刷题网站联动**：{'🟢 已读取本地落盘 (`' + snap['wall_updated_at'] + '`)' if snap['wall_exists'] else '⚪ 尚未检测到网站落盘数据，请先启动本地刷题服务'} ｜ [打开公考真题墙]({SITE_URL}) ｜ [[做题网站总入口|入口说明]]",
        f"> - **备考进度**：累计刷题 **{kpi['total_attempts']}** 次（去重 **{kpi['unique_done']}** 题） ｜ 综合正确率 **{kpi['overall_accuracy']}%** ｜ 三连绿稳固 **{kpi['mastered_count']}** 题 ｜ 连续打卡 **{kpi['streak_days']}** 天",
        f"> - **待办收件箱**：网站待讲错题队列 **{kpi['wrong_queue_count']}** 题（`/wrong queue`） ｜ 今日到期复刷 **{kpi['due_count']}** 题（`/review`） ｜ 申论草稿箱 **{kpi['shenlun_drafts_count']}** 篇（`/shenlun`）",
        f"> - **快捷入口**：[[我的备考档案|📋 备考档案]] · [[学习计划/今日计划|📅 今日计划]] · [📊 打开本地 HTML 驾驶舱](可视化面板/index.html)",
        "",
        "---",
        "",
        "## 1. 行测七大模块水平 & 控速红线体检",
        "",
        "| 模块 | 去重已刷 | 正确率 | 目标率 | 实测均时 | 控速红线 | 三连绿 | 错题卡 | 当前诊断 |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
    ]

    for m in mods:
        acc_str = f"**{m['accuracy']}%**" if m["attempts"] > 0 else "—"
        sec_str = f"{m['avg_sec']}s" if m["avg_sec"] is not None else "—"
        lines.append(
            f"| **{m['name']}** | {m['unique_done']} 题 | {acc_str} | {m['target_acc']}% | {sec_str} | ≤{m['redline_sec']}s | {m['mastered']} | {m['active_wrong_cards']} | {m['grade']} |"
        )

    lines += [
        "",
        "```mermaid",
        "xychart-beta",
        '    title "行测七大模块正确率(%) vs 目标线"',
        f"    x-axis [{x_labels}]",
        '    y-axis "正确率 (%)" 0 --> 100',
        f"    bar [{y_vals}]",
        f"    line [{target_vals}]",
        "```",
        "",
        "> [!tip] 双线备考提示",
        "> - **广东省考（90 分钟 / 90 题）**：优先把 **科学推理（5 题）** 和 **数字推理（5 题）** 练到高稳分，资料分析保持 ≥85% 且单题 ≤75s。",
        "> - **国考（120 分钟 / 130–135 题）**：关注 **政治理论（20 题）** 速答控时，以及判断推理逻辑一拖五与言语篇章阅读节奏。",
        "",
        "---",
        "",
        "## 2. 薄弱细分考点雷达（按错误率 + 超速 + 近5年考频综合排序）",
        "",
    ]

    if weak_topics:
        lines += [
            "| 优先级 | 模块 | 细分考点（所属专题） | 已刷 | 正确率 | 均时 vs 红线 | 近5年真题 | 薄弱指数 |",
            "| :---: | :--- | :--- | ---: | ---: | :---: | ---: | ---: |",
        ]
        for idx, wt in enumerate(weak_topics[:12], 1):
            sec_cmp = f"{wt['avg_sec']}s / ≤{wt['redline_sec']}s" if wt["avg_sec"] is not None else f"— / ≤{wt['redline_sec']}s"
            lines.append(
                f"| #{idx} | {wt['module']} | **{wt['name']}**（{wt['group']}） | {wt['unique_done']} | {wt['accuracy']}% | {sec_cmp} | {wt['recent5']} 题 | `{wt['weakness_score']}` |"
            )
    else:
        lines.append("> 暂无明显薄弱细分考点数据——在 [公考真题墙](http://127.0.0.1:8791/index.html) 刷一组真题后运行 `/desk` 即可自动生成薄弱点排行。")

    lines += [
        "",
        "---",
        "",
        "## 3. 待讲错题队列 & 今日到期复刷",
        "",
    ]

    if wrong_queue:
        lines.append(f"### 📥 网站送入待讲队列（共 {len(wrong_queue)} 题，在对话发 `/wrong queue` 一键精讲归档）")
        lines.append("| 题号 | 模块 | 考点 | 答案 / 我的作答 | 入队时间 |")
        lines.append("| :--- | :--- | :--- | :---: | :--- |")
        for item in wrong_queue[:15]:
            lines.append(
                f"| `{item.get('qid', '')}` | {item.get('module', '')} | {item.get('topic', '')} | {item.get('ans', '-')} / {item.get('picked', '-')} | {str(item.get('queued_at', ''))[:16]} |"
            )
        lines.append("")
    else:
        lines.append("- **📥 待讲错题队列**：当前清空（在刷题网站点「📥 送教练」即可自动入队）。")

    if due_items:
        lines.append(f"### ⏰ 今日到期复刷（共 {kpi['due_count']} 题，优先处理超期与红色不会题）")
        lines.append("| 题号 | 来源 | 模块 | 考点 | 当前状态 | 连绿 | 到期日 |")
        lines.append("| :--- | :---: | :--- | :--- | :---: | :---: | :--- |")
        for d in due_items[:12]:
            lines.append(
                f"| `{d['qid']}` | {d['source']} | {d['module']} | {d['topic'] or '—'} | {d['status']} | {d['green_streak']}/3 | {d['next_review']} |"
            )
    else:
        lines.append("- **⏰ 今日到期复刷**：当前 0 题到期。")

    lines += [
        "",
        "---",
        "",
        "## 4. 近期套卷模考 & 申论练笔",
        "",
    ]

    if sessions or scores:
        lines.append("### 近期整卷 / 专项测验（网站实时同步）")
        lines.append("| 日期 | 试卷 | 已答/总题 | 正确率 | 加权估分 | 总耗时 |")
        lines.append("| :--- | :--- | :---: | ---: | ---: | ---: |")
        for s in sessions[:8]:
            dstr = str(s.get("ts") or "")[:10]
            sw = s.get("scoreWeighted") or {}
            sc = sw.get("score100", s.get("rate", 0))
            dur = round(float(s.get("sec") or 0) / 60.0, 1)
            lines.append(
                f"| {dstr} | {s.get('title', s.get('paperId', ''))} | {s.get('done', 0)}/{s.get('total', 0)} | {s.get('rate', 0)}% | **{sc}** | {dur} 分 |"
            )
    else:
        lines.append("- 暂无套卷记录：在刷题网站开启一次整卷限时模考，或用 `/paper` 录入纸质真题成绩。")

    lines.append("")
    lines.append(
        f"- **✍️ 申论练笔**：已归档 **{len(sl_records)}** 篇 ｜ 网站草稿箱待批改 **{len(sl_drafts)}** 篇（发 `/shenlun` 即可按踩分点批改）。"
    )

    lines += [
        "",
        "---",
        "",
        "## 5. Obsidian 交互数据库视图（Bases 原生筛选）",
        "",
        "### 错题本实时筛选表",
        "![[错题本.base]]",
        "",
        "### 套卷成绩追踪表",
        "![[套卷成绩.base]]",
        "",
    ]
    return "\n".join(lines)


def _render_score_svg(sessions: List[Dict[str, Any]], scores: List[Dict[str, Any]]) -> str:
    points = []
    # Merge sessions + manual scores sorted chronologically
    seen = set()
    for s in reversed(sessions[:12]):
        d = str(s.get("ts") or "")[:10]
        sw = s.get("scoreWeighted") or {}
        val = float(sw.get("score100") or s.get("rate") or 0)
        key = (d, s.get("title", ""))
        if key not in seen:
            seen.add(key)
            points.append((d[5:] or d, val, str(s.get("title") or "")))
    for r in reversed(scores[:12]):
        key = (r["date"], r["paper"])
        if key not in seen:
            seen.add(key)
            points.append((r["date"][5:] or r["date"], float(r["score"]), r["paper"]))

    if not points:
        return '<div class="empty">暂无整卷/模考成绩，完成一次限时刷卷后这里将自动绘制分数曲线。</div>'

    w, h = 560, 185
    pad_l, pad_r, pad_t, pad_b = 38, 18, 18, 28
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    n = len(points)

    coords = []
    for i, (label, val, title) in enumerate(points):
        x = pad_l + (plot_w * i / max(1, n - 1)) if n > 1 else pad_l + plot_w / 2
        clamped = max(0.0, min(100.0, val))
        y = pad_t + plot_h * (1.0 - clamped / 100.0)
        coords.append((x, y, label, val, title))

    grid = []
    for tick in [0, 25, 50, 75, 100]:
        gy = pad_t + plot_h * (1.0 - tick / 100.0)
        grid.append(
            f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{w - pad_r}" y2="{gy:.1f}" stroke="var(--line)" stroke-dasharray="3,3"/>'
            f'<text x="{pad_l - 6}" y="{gy + 3:.1f}" text-anchor="end" font-size="10" fill="var(--muted)">{tick}</text>'
        )

    # Target line at 75
    ty = pad_t + plot_h * (1.0 - 75.0 / 100.0)
    target_line = (
        f'<line x1="{pad_l}" y1="{ty:.1f}" x2="{w - pad_r}" y2="{ty:.1f}" stroke="#059669" stroke-width="1.3" stroke-dasharray="5,4"/>'
        f'<text x="{w - pad_r}" y="{ty - 4:.1f}" text-anchor="end" font-size="10" fill="#059669">目标 75</text>'
    )

    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y, *_ in coords)
    dots = []
    for x, y, label, val, title in coords:
        dots.append(
            f'<g><circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="#2563eb" stroke="var(--card)" stroke-width="2">'
            f"<title>{e(title)}：{val:.1f}分</title></circle>"
            f'<text x="{x:.1f}" y="{y - 8:.1f}" text-anchor="middle" font-size="10" font-weight="600" fill="var(--text)">{val:.1f}</text>'
            f'<text x="{x:.1f}" y="{h - 8}" text-anchor="middle" font-size="10" fill="var(--muted)">{e(label)}</text></g>'
        )

    line_el = f'<polyline fill="none" stroke="#2563eb" stroke-width="2.4" points="{poly}"/>' if n > 1 else ""
    return f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;display:block">{"".join(grid)}{target_line}{line_el}{"".join(dots)}</svg>'


def render_html_cockpit(snap: Dict[str, Any]) -> str:
    kpi = snap["kpi"]
    mods = snap["modules"]
    weak_topics = snap["weak_topics"]
    due_items = snap["due_items"]
    wrong_queue = snap["wrong_queue"]
    sessions = snap["site_sessions"]
    scores = snap["score_records"]

    mod_cards_html = []
    for m in mods:
        acc = m["accuracy"]
        avg_sec = m["avg_sec"]
        redline = m["redline_sec"]
        speed_pct = min(100.0, (avg_sec / (redline * 1.4)) * 100.0) if avg_sec is not None else 0.0
        speed_color = "#dc2626" if (avg_sec is not None and avg_sec > m["warn_sec"]) else ("#d97706" if (avg_sec is not None and avg_sec > redline) else "#059669")
        badge_cls = f"badge-{m['tone']}"
        mod_cards_html.append(
            f"""
            <div class="mod-card">
              <div class="mod-head">
                <div>
                  <span class="mod-dot" style="background:{m['color']}"></span>
                  <span class="mod-name">{e(m['name'])}</span>
                  <span class="mod-sub">{m['unique_done']} 题 · 三连绿 {m['mastered']}</span>
                </div>
                <span class="badge {badge_cls}">{e(m['grade'])}</span>
              </div>
              <div class="bar-group">
                <div class="bar-label"><span>正确率</span><span><b>{acc}%</b> <small>(目标 {m['target_acc']}%)</small></span></div>
                <div class="track">
                  <div class="fill" style="width:{min(100, acc)}%;background:{m['color']}"></div>
                  <div class="target-mark" style="left:{m['target_acc']}%" title="目标线 {m['target_acc']}%"></div>
                </div>
              </div>
              <div class="bar-group">
                <div class="bar-label"><span>单题均时</span><span><b>{f'{avg_sec}s' if avg_sec is not None else '—'}</b> <small>(红线 ≤{redline}s)</small></span></div>
                <div class="track">
                  <div class="fill" style="width:{speed_pct:.1f}%;background:{speed_color}"></div>
                  <div class="target-mark red" style="left:71.4%" title="红线 {redline}s"></div>
                </div>
              </div>
              <div class="mod-foot">{e(m['note'])}</div>
            </div>
            """
        )

    weak_rows = []
    for idx, wt in enumerate(weak_topics[:15], 1):
        sec_txt = f"{wt['avg_sec']}s / ≤{wt['redline_sec']}s" if wt["avg_sec"] is not None else f"— / ≤{wt['redline_sec']}s"
        weak_rows.append(
            f"""
            <tr>
              <td><span class="rank">#{idx}</span></td>
              <td><b>{e(wt['name'])}</b><div class="sub">{e(wt['module'])} · {e(wt['group'])}</div></td>
              <td class="num">{wt['unique_done']}</td>
              <td class="num"><span class="{'bad-txt' if wt['accuracy'] < 65 else 'warn-txt'}">{wt['accuracy']}%</span></td>
              <td class="num">{e(sec_txt)}</td>
              <td class="num">{wt['recent5']} 题</td>
              <td class="num"><span class="pill">{wt['weakness_score']}</span></td>
            </tr>
            """
        )

    weak_table_html = (
        f"""
        <table>
          <thead><tr><th>序</th><th>细分考点</th><th class="num">已刷</th><th class="num">正确率</th><th class="num">均时/红线</th><th class="num">近5年考频</th><th class="num">薄弱指数</th></tr></thead>
          <tbody>{''.join(weak_rows)}</tbody>
        </table>
        """
        if weak_rows
        else '<div class="empty">暂无薄弱细分考点数据——在公考真题墙刷题后运行 <code>/desk</code> 即可实时定位短板。</div>'
    )

    queue_html = (
        "".join(
            f"""
            <div class="list-item">
              <div>
                <div class="li-title"><code>{e(it.get('qid',''))}</code> · {e(it.get('module',''))}</div>
                <div class="sub">{e(it.get('topic',''))} ｜ 答案 {e(it.get('ans','-'))} / 作答 {e(it.get('picked','-'))}</div>
              </div>
              <button class="btn-mini" onclick="copyCmd('/wrong queue')">复制 /wrong queue</button>
            </div>
            """
            for it in wrong_queue[:10]
        )
        if wrong_queue
        else '<div class="empty">待讲错题队列为空。在刷题网站点「📥 送教练」即可把卡壳题一键送入这里。</div>'
    )

    due_html = (
        "".join(
            f"""
            <div class="list-item">
              <div>
                <div class="li-title"><code>{e(d['qid'])}</code> · {e(d['module'])} <span class="tag-sm">{e(d['status'])} {d['green_streak']}/3</span></div>
                <div class="sub">{e(d['topic'] or '综合')} · 来源：{e(d['source'])} · 到期：{e(d['next_review'])}</div>
              </div>
              <button class="btn-mini" onclick="copyCmd('/review {e(d['qid'])}')">复制复习指令</button>
            </div>
            """
            for d in due_items[:12]
        )
        if due_items
        else '<div class="empty">今日无到期复刷题，状态很干净！</div>'
    )

    score_svg = _render_score_svg(sessions, scores)

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>公考备考驾驶舱 · 广东省考 + 国考双线</title>
<style>
  :root {{
    --bg:#f5f7fb; --card:#ffffff; --soft:#f1f5f9; --line:#e2e8f0;
    --text:#0f172a; --muted:#64748b; --brand:#2563eb;
    --ok:#059669; --warn:#d97706; --bad:#dc2626;
  }}
  [data-theme="dark"] {{
    --bg:#0b1120; --card:#111827; --soft:#1e293b; --line:#273449;
    --text:#f1f5f9; --muted:#94a3b8; --brand:#60a5fa;
    --ok:#34d399; --warn:#fbbf24; --bad:#f87171;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif; background:var(--bg); color:var(--text); line-height:1.5; }}
  .wrap {{ max-width:1280px; margin:0 auto; padding:22px 20px 48px; }}
  header {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:18px; }}
  h1 {{ margin:0; font-size:22px; font-weight:800; letter-spacing:-0.01em; }}
  .meta-line {{ font-size:12.5px; color:var(--muted); margin-top:3px; }}
  .actions {{ display:flex; gap:8px; flex-wrap:wrap; }}
  .btn {{ border:1px solid var(--line); background:var(--card); color:var(--text); padding:7px 12px; border-radius:9px; font-size:12.5px; font-weight:600; cursor:pointer; text-decoration:none; display:inline-flex; align-items:center; gap:5px; }}
  .btn.primary {{ background:var(--brand); color:#fff; border-color:transparent; }}
  .btn:hover {{ opacity:.9; }}
  .kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(175px,1fr)); gap:12px; margin-bottom:18px; }}
  .kpi {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:14px 16px; }}
  .kpi-label {{ font-size:12px; color:var(--muted); font-weight:600; }}
  .kpi-val {{ font-size:26px; font-weight:800; margin:4px 0 2px; font-variant-numeric:tabular-nums; }}
  .kpi-cap {{ font-size:11.5px; color:var(--muted); }}
  .section {{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:18px; margin-bottom:16px; }}
  .sec-head {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; gap:10px; flex-wrap:wrap; }}
  .sec-head h2 {{ margin:0; font-size:16px; font-weight:750; }}
  .mod-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(270px,1fr)); gap:12px; }}
  .mod-card {{ background:var(--soft); border:1px solid var(--line); border-radius:12px; padding:13px 14px; }}
  .mod-head {{ display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:10px; }}
  .mod-dot {{ width:9px; height:9px; border-radius:50%; display:inline-block; margin-right:6px; }}
  .mod-name {{ font-weight:750; font-size:14px; }}
  .mod-sub {{ font-size:11.5px; color:var(--muted); margin-left:6px; }}
  .badge {{ font-size:11px; padding:2px 8px; border-radius:999px; font-weight:700; white-space:nowrap; }}
  .badge-ok {{ background:rgba(5,150,105,.14); color:var(--ok); }}
  .badge-warn {{ background:rgba(217,119,6,.16); color:var(--warn); }}
  .badge-bad {{ background:rgba(220,38,38,.15); color:var(--bad); }}
  .badge-neutral {{ background:rgba(100,116,139,.15); color:var(--muted); }}
  .bar-group {{ margin-bottom:8px; }}
  .bar-label {{ display:flex; justify-content:space-between; font-size:12px; margin-bottom:4px; }}
  .bar-label small {{ color:var(--muted); font-weight:400; }}
  .track {{ position:relative; height:8px; background:var(--card); border-radius:999px; overflow:visible; border:1px solid var(--line); }}
  .fill {{ height:100%; border-radius:999px; transition:width .3s; }}
  .target-mark {{ position:absolute; top:-3px; width:2px; height:12px; background:var(--text); opacity:.45; border-radius:1px; }}
  .target-mark.red {{ background:var(--bad); opacity:.7; }}
  .mod-foot {{ font-size:11.5px; color:var(--muted); margin-top:6px; }}
  .two-col {{ display:grid; grid-template-columns:1.35fr 1fr; gap:16px; }}
  @media (max-width:920px) {{ .two-col {{ grid-template-columns:1fr; }} }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ padding:9px 8px; border-bottom:1px solid var(--line); text-align:left; vertical-align:middle; }}
  th {{ font-size:11.5px; color:var(--muted); font-weight:700; }}
  .num {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
  .sub {{ font-size:11.5px; color:var(--muted); }}
  .rank {{ display:inline-block; min-width:26px; font-weight:700; color:var(--muted); }}
  .bad-txt {{ color:var(--bad); font-weight:700; }}
  .warn-txt {{ color:var(--warn); font-weight:700; }}
  .pill {{ background:rgba(220,38,38,.12); color:var(--bad); font-weight:700; font-size:11.5px; padding:2px 7px; border-radius:999px; }}
  .list-item {{ display:flex; justify-content:space-between; align-items:center; gap:10px; padding:9px 0; border-bottom:1px solid var(--line); }}
  .list-item:last-child {{ border-bottom:none; }}
  .li-title {{ font-size:13px; font-weight:650; }}
  .tag-sm {{ font-size:11px; background:var(--soft); border:1px solid var(--line); padding:1px 6px; border-radius:6px; margin-left:4px; color:var(--muted); }}
  .btn-mini {{ border:1px solid var(--line); background:var(--soft); color:var(--text); padding:4px 9px; border-radius:7px; font-size:11.5px; cursor:pointer; white-space:nowrap; }}
  .btn-mini:hover {{ border-color:var(--brand); color:var(--brand); }}
  .empty {{ padding:18px 12px; color:var(--muted); font-size:13px; text-align:center; background:var(--soft); border-radius:10px; }}
  .toast {{ position:fixed; bottom:22px; right:22px; background:#0f172a; color:#fff; padding:9px 14px; border-radius:10px; font-size:13px; opacity:0; pointer-events:none; transition:opacity .2s; }}
  .toast.show {{ opacity:1; }}
  code {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12px; background:var(--soft); padding:1px 5px; border-radius:5px; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>🏛️ 公考备考驾驶舱 · 广东省考 + 国考双线</h1>
      <div class="meta-line">快照生成：{e(snap['generated_at'])} ｜ 网站同步：{e(snap['wall_updated_at'] or '未同步')} ｜ 刷新请向教练发送 <code>/desk</code></div>
    </div>
    <div class="actions">
      <a class="btn primary" href="{e(SITE_URL)}" target="_blank">🚀 打开公考真题墙</a>
      <button class="btn" onclick="copyCmd('/load')">📋 /load 诊断</button>
      <button class="btn" onclick="copyCmd('/wrong queue')">📥 /wrong queue ({kpi['wrong_queue_count']})</button>
      <button class="btn" onclick="copyCmd('/plan 今日')">📅 /plan 今日</button>
      <button class="btn" onclick="toggleTheme()">🌗 主题</button>
    </div>
  </header>

  <section class="kpi-grid">
    <div class="kpi">
      <div class="kpi-label">累计刷题 / 去重</div>
      <div class="kpi-val">{kpi['total_attempts']} <small style="font-size:14px;color:var(--muted)">/ {kpi['unique_done']}题</small></div>
      <div class="kpi-cap">今日已刷 {kpi['today_attempts']} 次（正确率 {kpi['today_accuracy']}%）</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">综合正确率</div>
      <div class="kpi-val">{kpi['overall_accuracy']}%</div>
      <div class="kpi-cap">连续打卡 {kpi['streak_days']} 天</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">三连绿稳固</div>
      <div class="kpi-val" style="color:var(--ok)">{kpi['mastered_count']}</div>
      <div class="kpi-cap">Obsidian 错题卡 {kpi['wrong_cards_total']} 张</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">待讲错题队列</div>
      <div class="kpi-val" style="color:var(--brand)">{kpi['wrong_queue_count']}</div>
      <div class="kpi-cap">点网站「📥 送教练」自动入队</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">今日到期复刷</div>
      <div class="kpi-val" style="color:{'var(--bad)' if kpi['due_count'] > 0 else 'var(--ok)'}">{kpi['due_count']}</div>
      <div class="kpi-cap">红1天 → 黄3天 → 绿7/15天</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">套卷 & 申论</div>
      <div class="kpi-val">{kpi['site_sessions_count'] + kpi['score_records_count']} <small style="font-size:14px;color:var(--muted)">卷 / {kpi['shenlun_records_count']}篇</small></div>
      <div class="kpi-cap">申论草稿箱待批改 {kpi['shenlun_drafts_count']} 篇</div>
    </div>
  </section>

  <section class="section">
    <div class="sec-head">
      <h2>🎯 行测七大模块水平 × 控速红线体检</h2>
      <span class="sub">竖线代表目标正确率 / 官方单题控速红线（国考 120m · 广东 90m）</span>
    </div>
    <div class="mod-grid">
      {''.join(mod_cards_html)}
    </div>
  </section>

  <div class="two-col">
    <section class="section">
      <div class="sec-head">
        <h2>🔥 薄弱细分考点 Top 15（错误率 × 超速 × 近5年考频）</h2>
        <span class="sub">优先攻克排在最前面的高频短板</span>
      </div>
      {weak_table_html}
    </section>

    <div>
      <section class="section">
        <div class="sec-head">
          <h2>📈 套卷估分趋势</h2>
          <button class="btn-mini" onclick="copyCmd('/paper latest')">📋 /paper latest</button>
        </div>
        {score_svg}
      </section>

      <section class="section">
        <div class="sec-head">
          <h2>📥 网站待讲错题队列（{kpi['wrong_queue_count']}）</h2>
          <button class="btn-mini" onclick="copyCmd('/wrong queue')">复制批量精讲指令</button>
        </div>
        {queue_html}
      </section>

      <section class="section">
        <div class="sec-head">
          <h2>⏰ 今日到期复刷（{kpi['due_count']}）</h2>
          <button class="btn-mini" onclick="copyCmd('/review')">复制 /review</button>
        </div>
        {due_html}
      </section>
    </div>
  </div>
</div>
<div id="toast" class="toast"></div>
<script>
  const savedTheme = localStorage.getItem('gwy_cockpit_theme');
  if (savedTheme === 'dark') document.documentElement.setAttribute('data-theme', 'dark');
  function toggleTheme() {{
    const cur = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', cur);
    localStorage.setItem('gwy_cockpit_theme', cur);
  }}
  function copyCmd(text) {{
    navigator.clipboard?.writeText(text).then(() => showToast('已复制指令：' + text + '（贴到教练对话即可）')).catch(() => showToast('请手动输入：' + text));
  }}
  function showToast(msg) {{
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(window.__tt);
    window.__tt = setTimeout(() => t.classList.remove('show'), 2200);
  }}
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="生成/刷新公考双面板（Obsidian 看板 + 本地 HTML 驾驶舱）")
    parser.add_argument("obsidian_root", nargs="?", default=None)
    parser.add_argument("--site-root", default=None)
    parser.add_argument("--today", default=None)
    parser.add_argument("--open", action="store_true", help="生成后自动打开 HTML 驾驶舱")
    args = parser.parse_args()

    obs_root = resolve_obsidian_root(args.obsidian_root)
    site_root = resolve_site_root(args.site_root)
    today = parse_today(args.today)

    init_workspace(obs_root)
    snap = analyze_workspace(obs_root, site_root, today)

    md_path = obs_root / "备考看板.md"
    html_path = obs_root / "可视化面板/index.html"
    atomic_write(md_path, render_obsidian_dashboard(snap))
    atomic_write(html_path, render_html_cockpit(snap))

    opened = False
    if args.open and sys.platform == "darwin":
        try:
            subprocess.run(["open", str(html_path)], check=False)
            opened = True
        except Exception:
            opened = False

    print(
        json.dumps(
            {
                "ok": True,
                "obsidian_dashboard": str(md_path),
                "html_cockpit": str(html_path),
                "opened": opened,
                "kpi": snap["kpi"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
