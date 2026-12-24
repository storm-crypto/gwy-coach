#!/usr/bin/env python3
"""公考备考教练共享核心库（零外部依赖，Python 3.9+）。"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_OBSIDIAN_ROOT = (
    Path.home()
    / "Library/Mobile Documents/iCloud~md~obsidian/Documents/second_brain/10_Projects/公务员备考"
)
DEFAULT_SITE_ROOT = Path.home() / "Documents/公考做题网站"
SITE_URL = "http://127.0.0.1:8791/index.html"

# 七大模块元数据：与公考真题墙完全对齐
MODULE_ORDER = ["zz", "cs", "yy", "pd", "kx", "zl", "sl"]
MODULE_META: Dict[str, Dict[str, Any]] = {
    "zz": {
        "id": "zz",
        "name": "政治理论",
        "short": "政治",
        "redline_sec": 25,
        "warn_sec": 35,
        "target_acc": 75,
        "color": "#dc2626",
        "note": "国考20题/广东10题，果断速答",
    },
    "cs": {
        "id": "cs",
        "name": "常识判断",
        "short": "常识",
        "redline_sec": 30,
        "warn_sec": 40,
        "target_acc": 60,
        "color": "#0891b2",
        "note": "控速不纠结，绝不挤占资料时间",
    },
    "yy": {
        "id": "yy",
        "name": "言语理解与表达",
        "short": "言语",
        "redline_sec": 55,
        "warn_sec": 70,
        "target_acc": 80,
        "color": "#2563eb",
        "note": "高分主战场：逻辑填空+中心理解",
    },
    "pd": {
        "id": "pd",
        "name": "判断推理",
        "short": "判断",
        "redline_sec": 55,
        "warn_sec": 70,
        "target_acc": 80,
        "color": "#059669",
        "note": "图推/定义/类比/削弱加强+一拖五",
    },
    "kx": {
        "id": "kx",
        "name": "科学推理",
        "short": "科推",
        "redline_sec": 60,
        "warn_sec": 75,
        "target_acc": 75,
        "color": "#d97706",
        "note": "广东省考专属（物理/化学生物）",
    },
    "zl": {
        "id": "zl",
        "name": "资料分析",
        "short": "资料",
        "redline_sec": 75,
        "warn_sec": 90,
        "target_acc": 85,
        "color": "#ea580c",
        "note": "行测压舱石，优先保证正确率",
    },
    "sl": {
        "id": "sl",
        "name": "数量关系",
        "short": "数量",
        "redline_sec": 75,
        "warn_sec": 95,
        "target_acc": 55,
        "color": "#7c3aed",
        "note": "广东数推必拿 + 数学运算战略挑题",
    },
}

MODULE_NAME_TO_ID: Dict[str, str] = {}
for _mid, _info in MODULE_META.items():
    MODULE_NAME_TO_ID[_mid] = _mid
    MODULE_NAME_TO_ID[_info["name"]] = _mid
    MODULE_NAME_TO_ID[_info["short"]] = _mid
MODULE_NAME_TO_ID["言语理解"] = "yy"
MODULE_NAME_TO_ID["数推"] = "sl"

STATUS_TO_RES = {"会": "ok", "半会": "half", "不会": "bad", "ok": "ok", "half": "half", "bad": "bad"}
RES_TO_STATUS = {"ok": "会", "half": "半会", "bad": "不会"}
RES_EMOJI = {"ok": "🟢", "half": "🟡", "bad": "🔴"}


def resolve_obsidian_root(cli_arg: Optional[str] = None) -> Path:
    if cli_arg:
        return Path(cli_arg).expanduser().resolve()
    env = os.environ.get("GWY_OBSIDIAN_ROOT", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    return DEFAULT_OBSIDIAN_ROOT


def resolve_site_root(cli_arg: Optional[str] = None) -> Path:
    if cli_arg:
        return Path(cli_arg).expanduser().resolve()
    env = os.environ.get("GWY_SITE_ROOT", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    return DEFAULT_SITE_ROOT


def parse_today(today_str: Optional[str] = None) -> dt.date:
    if today_str:
        return dt.date.fromisoformat(today_str[:10])
    return dt.date.today()


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp_name, str(path))
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def sanitize_filename(name: str, max_len: int = 80) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\r\n]+', "_", str(name or "")).strip(". ")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return (cleaned[:max_len].strip(". ") or "未命名")


def normalize_mod(mod_or_name: str) -> str:
    key = str(mod_or_name or "").strip()
    if key in MODULE_NAME_TO_ID:
        return MODULE_NAME_TO_ID[key]
    for k, v in MODULE_NAME_TO_ID.items():
        if k and k in key:
            return v
    return "cs"


def parse_iso_date(ts: str) -> Optional[dt.date]:
    if not ts:
        return None
    s = str(ts).strip()
    # Handle UTC ISO timestamps like 2026-12-24T09:33:12.907Z -> shift to local (+8) roughly or local tz
    try:
        if s.endswith("Z"):
            parsed = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
            return parsed.astimezone().date()
        if "T" in s:
            return dt.datetime.fromisoformat(s).date()
        return dt.date.fromisoformat(s[:10])
    except Exception:
        m = re.match(r"(\d{4}-\d{2}-\d{2})", s)
        if m:
            try:
                return dt.date.fromisoformat(m.group(1))
            except Exception:
                return None
    return None


def compute_srs_from_history(entries: List[Dict[str, Any]], today: dt.date) -> Dict[str, Any]:
    """统一三连绿 SRS 算法：红1天 -> 黄3天 -> 绿1(7天) -> 绿2(15天) -> 连续3绿稳固。"""
    if not entries:
        return {
            "status": "待测",
            "res": "",
            "green_streak": 0,
            "mastered": False,
            "last_date": "",
            "next_review": "",
            "due": False,
            "overdue_days": 0,
            "trajectory": "",
        }

    # Normalize & collapse same-day entries to last result of each day for streak stability
    # Wait: website counts consecutive ok logs; let's follow website rule: consecutive ok at tail
    cleaned = []
    for item in entries:
        res = STATUS_TO_RES.get(str(item.get("res") or item.get("status") or "").strip(), "")
        if not res:
            continue
        d = parse_iso_date(str(item.get("ts") or item.get("date") or ""))
        cleaned.append({"res": res, "date": d, "sec": item.get("sec")})

    if not cleaned:
        return {
            "status": "待测",
            "res": "",
            "green_streak": 0,
            "mastered": False,
            "last_date": "",
            "next_review": "",
            "due": False,
            "overdue_days": 0,
            "trajectory": "",
        }

    last = cleaned[-1]
    last_res = last["res"]
    last_date = last["date"] or today

    streak = 0
    for item in reversed(cleaned):
        if item["res"] == "ok":
            streak += 1
        else:
            break

    mastered = streak >= 3
    if mastered:
        next_review_date: Optional[dt.date] = None
    elif last_res == "bad":
        next_review_date = last_date + dt.timedelta(days=1)
    elif last_res == "half":
        next_review_date = last_date + dt.timedelta(days=3)
    elif streak == 1:
        next_review_date = last_date + dt.timedelta(days=7)
    else:  # streak == 2
        next_review_date = last_date + dt.timedelta(days=15)

    due = bool(next_review_date and next_review_date <= today)
    overdue_days = (today - next_review_date).days if due and next_review_date else 0
    traj = "".join(RES_EMOJI.get(x["res"], "⚪") for x in cleaned[-5:])

    return {
        "status": RES_TO_STATUS.get(last_res, "待测"),
        "res": last_res,
        "green_streak": streak,
        "mastered": mastered,
        "last_date": last_date.isoformat(),
        "next_review": next_review_date.isoformat() if next_review_date else "",
        "due": due,
        "overdue_days": overdue_days,
        "trajectory": traj,
    }


def load_site_meta(site_root: Optional[Path] = None) -> Dict[str, Any]:
    """解析 ~/Documents/公考做题网站/data/index-meta.js，构建 qid -> 元数据索引。"""
    sroot = site_root or resolve_site_root()
    meta_file = sroot / "data/index-meta.js"
    result: Dict[str, Any] = {
        "loaded": False,
        "meta_path": str(meta_file),
        "qid_map": {},
        "topic_map": {},
        "paper_map": {},
        "summary": {},
    }
    if not meta_file.exists():
        return result

    txt = meta_file.read_text(encoding="utf-8")
    marker = "window.GWY_META ="
    idx = txt.find(marker)
    if idx < 0:
        return result
    start = txt.find("{", idx)
    if start < 0:
        return result

    dec = json.JSONDecoder()
    obj, _ = dec.raw_decode(txt, start)

    paper_map = {p["id"]: p for p in obj.get("papers", []) if isinstance(p, dict) and p.get("id")}
    topic_map: Dict[str, Dict[str, Any]] = {}
    qid_map: Dict[str, Dict[str, Any]] = {}

    for t in obj.get("topics", []):
        if not isinstance(t, dict) or not t.get("id"):
            continue
        tid = t["id"]
        topic_map[tid] = {
            "id": tid,
            "name": t.get("name", ""),
            "mod": t.get("mod", ""),
            "group": t.get("group", ""),
            "uniqueCount": int(t.get("uniqueCount", 0) or 0),
            "recent5Unique": int(t.get("recent5Unique", 0) or 0),
            "totalCount": int(t.get("totalCount", 0) or 0),
        }
        for qid in t.get("qIds", []):
            info = qid_map.get(qid)
            if info is None:
                parts = str(qid).split("-")
                region = parts[0] if len(parts) >= 1 else ""
                year = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
                ptype = parts[2] if len(parts) >= 3 else ""
                qnum = int(parts[3]) if len(parts) >= 4 and parts[3].isdigit() else 0
                info = {
                    "qid": qid,
                    "mod": t.get("mod", ""),
                    "group": t.get("group", ""),
                    "topics": [],
                    "topic_ids": [],
                    "region": region,
                    "year": year,
                    "ptype": ptype,
                    "qnum": qnum,
                }
                qid_map[qid] = info
            if t.get("name") and t["name"] not in info["topics"]:
                info["topics"].append(t["name"])
            if tid not in info["topic_ids"]:
                info["topic_ids"].append(tid)

    result.update(
        {
            "loaded": True,
            "qid_map": qid_map,
            "topic_map": topic_map,
            "paper_map": paper_map,
            "summary": obj.get("meta", {}),
        }
    )
    return result


def load_wall_state(obs_root: Path) -> Dict[str, Any]:
    """读取网站自动落盘的 gwy_wall_v1_state.json。"""
    p = obs_root / "学习数据/wall_store/gwy_wall_v1_state.json"
    empty = {
        "exists": False,
        "updated_at": "",
        "marks": {},
        "logs": {},
        "favs": {},
        "notes": {},
        "answers": {},
        "slDrafts": {},
        "slDraftTimes": {},
        "sessions": [],
        "prefs": {},
    }
    if not p.exists():
        return empty
    try:
        outer = json.loads(p.read_text(encoding="utf-8"))
        raw = outer.get("value", "{}")
        inner = json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
        return {
            "exists": True,
            "updated_at": outer.get("updated_at", ""),
            "marks": inner.get("marks") or {},
            "logs": inner.get("logs") or {},
            "favs": inner.get("favs") or {},
            "notes": inner.get("notes") or {},
            "answers": inner.get("answers") or {},
            "slDrafts": inner.get("slDrafts") or {},
            "slDraftTimes": inner.get("slDraftTimes") or {},
            "sessions": inner.get("sessions") or [],
            "prefs": inner.get("prefs") or {},
        }
    except Exception:
        return empty


def load_wrong_queue(obs_root: Path) -> List[Dict[str, Any]]:
    p = obs_root / "学习数据/wrong_queue.json"
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            return data["items"]
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return []


def save_wrong_queue(obs_root: Path, items: List[Dict[str, Any]]) -> Path:
    p = obs_root / "学习数据/wrong_queue.json"
    payload = {
        "updated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "count": len(items),
        "items": items,
    }
    atomic_write(p, json.dumps(payload, ensure_ascii=False, indent=2))
    return p


def parse_frontmatter(text: str) -> Tuple[Dict[str, Any], str]:
    """轻量 YAML frontmatter 解析器（覆盖字符串、数字、布尔与单行列表）。"""
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end < 0:
        if text.endswith("\n---"):
            end = len(text) - 4
        else:
            return {}, text
    fm_raw = text[4:end]
    body = text[end + 5 :] if end + 5 <= len(text) else ""
    data: Dict[str, Any] = {}
    for line in fm_raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or ":" not in s:
            continue
        k, v = s.split(":", 1)
        k = k.strip()
        v = v.strip()
        if not v:
            data[k] = ""
        elif v.startswith("[") and v.endswith("]"):
            inner = v[1:-1].strip()
            if not inner:
                data[k] = []
            else:
                data[k] = [item.strip().strip('"').strip("'") for item in inner.split(",") if item.strip()]
        elif v.lower() in ("true", "false"):
            data[k] = v.lower() == "true"
        elif re.match(r"^-?\d+$", v):
            data[k] = int(v)
        elif re.match(r"^-?\d+\.\d+$", v):
            data[k] = float(v)
        else:
            data[k] = v.strip('"').strip("'")
    return data, body


def dump_frontmatter(data: Dict[str, Any]) -> str:
    lines = ["---"]
    for k, v in data.items():
        if isinstance(v, bool):
            lines.append(f"{k}: {'true' if v else 'false'}")
        elif isinstance(v, (int, float)):
            lines.append(f"{k}: {v}")
        elif isinstance(v, list):
            encoded = ", ".join(json.dumps(str(x), ensure_ascii=False) for x in v)
            lines.append(f"{k}: [{encoded}]")
        else:
            s = str(v if v is not None else "")
            if s == "" or any(ch in s for ch in [":", "#", "[", "]", "{", "}", ",", "\n", '"']):
                lines.append(f"{k}: {json.dumps(s, ensure_ascii=False)}")
            else:
                lines.append(f"{k}: {s}")
    lines.append("---")
    return "\n".join(lines)


def scan_wrong_cards(obs_root: Path, today: dt.date) -> List[Dict[str, Any]]:
    base = obs_root / "错题本"
    if not base.exists():
        return []
    cards = []
    for p in sorted(base.rglob("*.md")):
        if p.name.startswith("_"):
            continue
        try:
            text = p.read_text(encoding="utf-8")
            fm, _ = parse_frontmatter(text)
            if fm.get("type") != "gwy-wrong" and not fm.get("qid"):
                continue
            next_rev = str(fm.get("next_review") or "")
            mastered = bool(fm.get("mastered", False))
            due = False
            overdue_days = 0
            if not mastered and next_rev:
                nd = parse_iso_date(next_rev)
                if nd and nd <= today:
                    due = True
                    overdue_days = (today - nd).days
            cards.append(
                {
                    "path": str(p),
                    "rel_path": str(p.relative_to(obs_root)),
                    "title": p.stem,
                    "qid": str(fm.get("qid") or p.stem),
                    "region": str(fm.get("region") or ""),
                    "year": fm.get("year") or "",
                    "module": str(fm.get("module") or ""),
                    "mod_id": normalize_mod(str(fm.get("module") or "")),
                    "topic": str(fm.get("topic") or ""),
                    "status": str(fm.get("status") or "不会"),
                    "error_type": str(fm.get("error_type") or ""),
                    "green_streak": int(fm.get("green_streak") or 0),
                    "mastered": mastered,
                    "last_review": str(fm.get("last_review") or ""),
                    "next_review": next_rev,
                    "due": due,
                    "overdue_days": overdue_days,
                    "sec": fm.get("sec") or 0,
                }
            )
        except Exception:
            continue
    return cards


def scan_score_records(obs_root: Path) -> List[Dict[str, Any]]:
    base = obs_root / "成绩记录"
    if not base.exists():
        return []
    records = []
    for p in sorted(base.glob("*.md")):
        if p.name.startswith("_"):
            continue
        try:
            fm, _ = parse_frontmatter(p.read_text(encoding="utf-8"))
            if fm.get("type") != "gwy-score":
                continue
            records.append(
                {
                    "path": str(p),
                    "rel_path": str(p.relative_to(obs_root)),
                    "date": str(fm.get("date") or ""),
                    "paper": str(fm.get("paper") or p.stem),
                    "region": str(fm.get("region") or ""),
                    "mode": str(fm.get("mode") or "exam"),
                    "score": float(fm.get("score") or 0),
                    "rate": float(fm.get("rate") or 0),
                    "done": int(fm.get("done") or 0),
                    "total": int(fm.get("total") or 0),
                    "duration_min": float(fm.get("duration_min") or 0),
                    "session_id": str(fm.get("session_id") or ""),
                    "weak_mod": str(fm.get("weak_mod") or ""),
                }
            )
        except Exception:
            continue
    records.sort(key=lambda r: (r["date"], r["paper"]), reverse=True)
    return records


def scan_shenlun_records(obs_root: Path) -> List[Dict[str, Any]]:
    base = obs_root / "申论练笔"
    if not base.exists():
        return []
    items = []
    for p in sorted(base.glob("*.md")):
        if p.name.startswith("_"):
            continue
        try:
            fm, _ = parse_frontmatter(p.read_text(encoding="utf-8"))
            items.append(
                {
                    "path": str(p),
                    "rel_path": str(p.relative_to(obs_root)),
                    "date": str(fm.get("date") or ""),
                    "paper": str(fm.get("paper") or p.stem),
                    "region": str(fm.get("region") or ""),
                    "qtype": str(fm.get("qtype") or ""),
                    "score": fm.get("score") or "",
                    "full_score": fm.get("full_score") or "",
                    "word_count": int(fm.get("word_count") or 0),
                }
            )
        except Exception:
            continue
    items.sort(key=lambda r: (r["date"], r["paper"]), reverse=True)
    return items


def _mod_grade(done: int, acc: float, avg_sec: Optional[float], meta: Dict[str, Any]) -> Tuple[str, str]:
    if done == 0:
        return "未测", "neutral"
    acc_ok = acc >= meta["target_acc"]
    acc_bad = acc < meta["target_acc"] - 15
    speed_bad = avg_sec is not None and avg_sec > meta["warn_sec"]
    speed_warn = avg_sec is not None and avg_sec > meta["redline_sec"]

    if acc_bad and speed_bad:
        return "🔴 又慢又错", "bad"
    if acc_bad:
        return "🔴 正确率薄弱", "bad"
    if speed_bad:
        return "🔴 严重超时", "bad"
    if not acc_ok and speed_warn:
        return "🟡 偏弱且略慢", "warn"
    if not acc_ok:
        return "🟡 正确率待提", "warn"
    if speed_warn:
        return "🟡 略慢需提速", "warn"
    return "⚡ 达标稳健", "ok"


def analyze_workspace(
    obs_root: Path,
    site_root: Optional[Path] = None,
    today: Optional[dt.date] = None,
) -> Dict[str, Any]:
    """全量聚合网站刷题数据 + Obsidian 错题/成绩/申论，生成完整诊断快照。"""
    today = today or dt.date.today()
    today_iso = today.isoformat()
    sroot = site_root or resolve_site_root()

    site_meta = load_site_meta(sroot)
    qid_map = site_meta["qid_map"]
    topic_map = site_meta["topic_map"]
    wall = load_wall_state(obs_root)
    wrong_queue = load_wrong_queue(obs_root)
    wrong_cards = scan_wrong_cards(obs_root, today)
    score_records = scan_score_records(obs_root)
    shenlun_records = scan_shenlun_records(obs_root)

    logs = wall["logs"]
    marks = wall["marks"]

    total_attempts = 0
    today_attempts = 0
    today_ok = 0
    active_dates = set()
    mastered_site_qids = 0
    site_due_items: List[Dict[str, Any]] = []

    # Module & topic accumulators
    mod_stats: Dict[str, Dict[str, Any]] = {
        mid: {
            "id": mid,
            "name": MODULE_META[mid]["name"],
            "short": MODULE_META[mid]["short"],
            "color": MODULE_META[mid]["color"],
            "redline_sec": MODULE_META[mid]["redline_sec"],
            "warn_sec": MODULE_META[mid]["warn_sec"],
            "target_acc": MODULE_META[mid]["target_acc"],
            "note": MODULE_META[mid]["note"],
            "unique_done": 0,
            "attempts": 0,
            "ok_attempts": 0,
            "latest_ok": 0,
            "latest_half": 0,
            "latest_bad": 0,
            "mastered": 0,
            "sec_sum": 0.0,
            "sec_cnt": 0,
        }
        for mid in MODULE_ORDER
    }

    topic_stats: Dict[str, Dict[str, Any]] = {}

    all_qids = set(logs.keys()) | set(marks.keys())
    for qid in all_qids:
        q_logs = logs.get(qid) or []
        if not q_logs and qid in marks:
            q_logs = [{"ts": wall["updated_at"] or today_iso, "res": marks[qid]}]

        srs = compute_srs_from_history(q_logs, today)
        if srs["mastered"]:
            mastered_site_qids += 1

        meta_info = qid_map.get(qid)
        mod_id = meta_info["mod"] if meta_info and meta_info.get("mod") in mod_stats else None

        if srs["due"]:
            site_due_items.append(
                {
                    "qid": qid,
                    "source": "网站",
                    "mod_id": mod_id or "",
                    "module": MODULE_META[mod_id]["name"] if mod_id else "未分类",
                    "topic": " / ".join(meta_info["topics"][:2]) if meta_info and meta_info.get("topics") else "",
                    "status": srs["status"],
                    "green_streak": srs["green_streak"],
                    "next_review": srs["next_review"],
                    "overdue_days": srs["overdue_days"],
                    "trajectory": srs["trajectory"],
                }
            )

        q_sec_sum = 0.0
        q_sec_cnt = 0
        q_ok_cnt = 0
        q_att_cnt = 0

        for entry in q_logs:
            res = STATUS_TO_RES.get(str(entry.get("res") or "").strip(), "")
            if not res:
                continue
            total_attempts += 1
            q_att_cnt += 1
            if res == "ok":
                q_ok_cnt += 1
            d = parse_iso_date(str(entry.get("ts") or ""))
            if d:
                active_dates.add(d)
                if d == today:
                    today_attempts += 1
                    if res == "ok":
                        today_ok += 1
            sec = entry.get("sec")
            if isinstance(sec, (int, float)) and 0 < sec <= 600:
                q_sec_sum += float(sec)
                q_sec_cnt += 1

        if mod_id:
            ms = mod_stats[mod_id]
            ms["unique_done"] += 1
            ms["attempts"] += q_att_cnt
            ms["ok_attempts"] += q_ok_cnt
            ms["sec_sum"] += q_sec_sum
            ms["sec_cnt"] += q_sec_cnt
            if srs["res"] == "ok":
                ms["latest_ok"] += 1
            elif srs["res"] == "half":
                ms["latest_half"] += 1
            elif srs["res"] == "bad":
                ms["latest_bad"] += 1
            if srs["mastered"]:
                ms["mastered"] += 1

        if meta_info:
            for tid in meta_info.get("topic_ids", []):
                t_meta = topic_map.get(tid)
                if not t_meta:
                    continue
                ts = topic_stats.setdefault(
                    tid,
                    {
                        "id": tid,
                        "name": t_meta["name"],
                        "mod_id": t_meta["mod"],
                        "module": MODULE_META.get(t_meta["mod"], {}).get("name", t_meta["mod"]),
                        "group": t_meta["group"],
                        "recent5": t_meta["recent5Unique"],
                        "unique_total": t_meta["uniqueCount"],
                        "unique_done": 0,
                        "attempts": 0,
                        "ok_attempts": 0,
                        "latest_bad": 0,
                        "sec_sum": 0.0,
                        "sec_cnt": 0,
                    },
                )
                ts["unique_done"] += 1
                ts["attempts"] += q_att_cnt
                ts["ok_attempts"] += q_ok_cnt
                ts["sec_sum"] += q_sec_sum
                ts["sec_cnt"] += q_sec_cnt
                if srs["res"] in ("bad", "half"):
                    ts["latest_bad"] += 1

    # Also fold Obsidian wrong_cards into weak awareness if site logs are empty
    card_by_mod = defaultdict(int)
    for c in wrong_cards:
        if not c["mastered"]:
            card_by_mod[c["mod_id"]] += 1

    # Finalize module metrics
    modules_out = []
    for mid in MODULE_ORDER:
        ms = mod_stats[mid]
        meta = MODULE_META[mid]
        acc = round(ms["ok_attempts"] * 100.0 / ms["attempts"], 1) if ms["attempts"] else 0.0
        avg_sec = round(ms["sec_sum"] / ms["sec_cnt"], 1) if ms["sec_cnt"] else None
        grade_label, grade_tone = _mod_grade(ms["unique_done"], acc, avg_sec, meta)
        modules_out.append(
            {
                **ms,
                "accuracy": acc,
                "avg_sec": avg_sec,
                "grade": grade_label,
                "tone": grade_tone,
                "active_wrong_cards": card_by_mod.get(mid, 0),
            }
        )

    # Finalize weak topics ranked by composite priority (error rate + slowness + recent5 exam weight)
    weak_topics = []
    for tid, ts in topic_stats.items():
        if ts["attempts"] == 0:
            continue
        acc = round(ts["ok_attempts"] * 100.0 / ts["attempts"], 1)
        avg_sec = round(ts["sec_sum"] / ts["sec_cnt"], 1) if ts["sec_cnt"] else None
        redline = MODULE_META.get(ts["mod_id"], {}).get("redline_sec", 60)
        slow_penalty = max(0.0, ((avg_sec - redline) / redline) * 30.0) if avg_sec else 0.0
        err_rate = 100.0 - acc
        freq_boost = min(25.0, ts["recent5"] * 0.6)
        weakness_score = round(err_rate * 0.7 + slow_penalty + freq_boost + ts["latest_bad"] * 4.0, 1)
        if acc < 80.0 or (avg_sec is not None and avg_sec > redline * 1.2) or ts["latest_bad"] > 0:
            weak_topics.append(
                {
                    **ts,
                    "accuracy": acc,
                    "avg_sec": avg_sec,
                    "redline_sec": redline,
                    "weakness_score": weakness_score,
                }
            )
    weak_topics.sort(key=lambda x: (-x["weakness_score"], x["accuracy"], -x["recent5"]))

    # Compute streak days
    streak = 0
    cursor = today
    if cursor not in active_dates and (cursor - dt.timedelta(days=1)) in active_dates:
        cursor = cursor - dt.timedelta(days=1)
    while cursor in active_dates:
        streak += 1
        cursor -= dt.timedelta(days=1)

    # Merge SRS due list (Obsidian cards + site due)
    card_due = [
        {
            "qid": c["qid"],
            "source": "错题本",
            "mod_id": c["mod_id"],
            "module": c["module"],
            "topic": c["topic"],
            "status": c["status"],
            "green_streak": c["green_streak"],
            "next_review": c["next_review"],
            "overdue_days": c["overdue_days"],
            "rel_path": c["rel_path"],
        }
        for c in wrong_cards
        if c["due"]
    ]
    seen_due = {x["qid"] for x in card_due}
    merged_due = list(card_due) + [x for x in site_due_items if x["qid"] not in seen_due]
    merged_due.sort(key=lambda x: (-x["overdue_days"], 0 if x["status"] == "不会" else 1))

    # Shenlun drafts from website
    sl_drafts = []
    for k, content in (wall["slDrafts"] or {}).items():
        text = str(content or "").strip()
        if text:
            sl_drafts.append(
                {
                    "id": k,
                    "word_count": len(re.sub(r"\s+", "", text)),
                    "updated_at": (wall["slDraftTimes"] or {}).get(k, ""),
                    "preview": text[:80],
                }
            )

    # Sessions summary (most recent first)
    sessions = sorted(
        wall["sessions"] or [],
        key=lambda s: str(s.get("ts") or ""),
        reverse=True,
    )

    # Overall accuracy
    total_ok_all = sum(m["ok_attempts"] for m in modules_out)
    total_att_all = sum(m["attempts"] for m in modules_out)
    overall_acc = round(total_ok_all * 100.0 / total_att_all, 1) if total_att_all else 0.0

    # Read today plan snippet if exists
    plan_file = obs_root / "学习计划/今日计划.md"
    today_plan_text = plan_file.read_text(encoding="utf-8") if plan_file.exists() else ""

    return {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "today": today_iso,
        "obsidian_root": str(obs_root),
        "site_root": str(sroot),
        "site_url": SITE_URL,
        "wall_exists": wall["exists"],
        "wall_updated_at": wall["updated_at"],
        "meta_loaded": site_meta["loaded"],
        "kpi": {
            "unique_done": len(all_qids),
            "total_attempts": total_attempts,
            "overall_accuracy": overall_acc,
            "today_attempts": today_attempts,
            "today_accuracy": round(today_ok * 100.0 / today_attempts, 1) if today_attempts else 0.0,
            "streak_days": streak,
            "mastered_count": mastered_site_qids,
            "due_count": len(merged_due),
            "wrong_queue_count": len(wrong_queue),
            "wrong_cards_total": len(wrong_cards),
            "wrong_cards_active": sum(1 for c in wrong_cards if not c["mastered"]),
            "score_records_count": len(score_records),
            "site_sessions_count": len(sessions),
            "shenlun_records_count": len(shenlun_records),
            "shenlun_drafts_count": len(sl_drafts),
        },
        "modules": modules_out,
        "weak_topics": weak_topics[:20],
        "due_items": merged_due[:30],
        "wrong_queue": wrong_queue,
        "wrong_cards": wrong_cards,
        "score_records": score_records,
        "site_sessions": sessions[:20],
        "shenlun_records": shenlun_records[:20],
        "shenlun_drafts": sl_drafts,
        "today_plan_text": today_plan_text,
    }
