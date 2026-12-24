#!/usr/bin/env python3
"""从公考真题墙本地分片（data/shards/*.js）精准检索行测/申论原题，防幻觉。

用法：
  python3 lookup_question.py --qid 广东-2026-统考-001
  python3 lookup_question.py --search "改革开放精神" --region 广东 --limit 5
  python3 lookup_question.py --qid 广东-2026-统考-001 --no-answer   # 无泄题复习模式
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from gwy_lib import MODULE_META, resolve_site_root

REGION_SHARD = {
    "国考": "xc_guokao.js",
    "广东": "xc_guangdong.js",
    "深圳": "xc_shenzhen.js",
    "广州": "xc_guangzhou.js",
}


def load_shard(shard_path: Path) -> Dict[str, Any]:
    if not shard_path.exists():
        return {}
    txt = shard_path.read_text(encoding="utf-8")
    eq = txt.find("] = {")
    if eq < 0:
        eq = txt.find("= {")
    if eq < 0:
        return {}
    start = txt.find("{", eq)
    dec = json.JSONDecoder()
    obj, _ = dec.raw_decode(txt, start)
    return obj


def format_question(q: Dict[str, Any], mat_map: Dict[str, Any], hide_answer: bool = False) -> Dict[str, Any]:
    mat_id = q.get("matId") or ""
    mat = mat_map.get(mat_id) if mat_id else None
    mod_id = q.get("mod") or ""
    out: Dict[str, Any] = {
        "qid": q.get("id"),
        "paperId": q.get("paperId"),
        "region": q.get("region"),
        "year": q.get("year"),
        "ptype": q.get("ptype"),
        "qnum": q.get("qnum"),
        "mod": mod_id,
        "module_name": MODULE_META.get(mod_id, {}).get("name", mod_id),
        "rawTopics": q.get("rawTopics") or [],
        "source": q.get("source") or "",
        "stemMd": q.get("stemMd") or "",
        "options": q.get("options") or [],
        "materialMd": mat.get("md", "") if isinstance(mat, dict) else "",
    }
    if not hide_answer:
        out["ans"] = q.get("ans") or ""
        out["expMd"] = q.get("expMd") or ""
    return out


def lookup_by_qid(qid: str, site_root: Path, hide_answer: bool = False) -> Optional[Dict[str, Any]]:
    prefix = qid.split("-", 1)[0]
    candidates = [REGION_SHARD[prefix]] if prefix in REGION_SHARD else list(REGION_SHARD.values())
    shards_dir = site_root / "data/shards"
    for fname in candidates:
        shard = load_shard(shards_dir / fname)
        mat_map = {m["id"]: m for m in (shard.get("materials") or []) if isinstance(m, dict) and m.get("id")}
        for q in shard.get("questions") or []:
            if q.get("id") == qid:
                return format_question(q, mat_map, hide_answer=hide_answer)
    return None


def search_questions(
    keyword: str, site_root: Path, region: Optional[str] = None, limit: int = 5, hide_answer: bool = False
) -> List[Dict[str, Any]]:
    shards_dir = site_root / "data/shards"
    files = [REGION_SHARD[region]] if region in REGION_SHARD else list(REGION_SHARD.values())
    hits: List[Dict[str, Any]] = []
    kw = keyword.strip()
    if not kw:
        return hits
    for fname in files:
        shard = load_shard(shards_dir / fname)
        mat_map = {m["id"]: m for m in (shard.get("materials") or []) if isinstance(m, dict) and m.get("id")}
        for q in shard.get("questions") or []:
            hay = f"{q.get('id', '')} {q.get('stemMd', '')} {' '.join(q.get('rawTopics') or [])}"
            if kw in hay:
                hits.append(format_question(q, mat_map, hide_answer=hide_answer))
                if len(hits) >= limit:
                    return hits
    return hits


def main() -> None:
    parser = argparse.ArgumentParser(description="从公考真题墙本地分片检索真题")
    parser.add_argument("--qid", help="精确题号，如 广东-2026-统考-001")
    parser.add_argument("--search", help="按题干/考点关键词搜索")
    parser.add_argument("--region", choices=["国考", "广东", "深圳", "广州"], help="限定考区")
    parser.add_argument("--limit", type=int, default=5, help="最大返回条数")
    parser.add_argument("--no-answer", action="store_true", help="隐藏答案与解析（无泄题复习）")
    parser.add_argument("--site-root", help="公考做题网站根目录")
    args = parser.parse_args()

    site_root = resolve_site_root(args.site_root)
    if args.qid:
        q = lookup_by_qid(args.qid.strip(), site_root, hide_answer=args.no_answer)
        print(json.dumps({"ok": bool(q), "question": q}, ensure_ascii=False, indent=2))
        return
    if args.search:
        hits = search_questions(args.search, site_root, region=args.region, limit=args.limit, hide_answer=args.no_answer)
        print(json.dumps({"ok": True, "count": len(hits), "questions": hits}, ensure_ascii=False, indent=2))
        return
    print(json.dumps({"ok": False, "error": "请提供 --qid 或 --search"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
