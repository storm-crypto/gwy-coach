#!/usr/bin/env python3
"""幂等初始化公务员备考 Obsidian 工作区（不覆盖已有文件）。"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from gwy_lib import atomic_write, resolve_obsidian_root

PROFILE_TEMPLATE = """---
type: gwy-profile
updated: {today}
target_regions: [广东省考, 国考]
target_xingce: 75
target_shenlun: 72
---

# 我的公考备考档案（广东省考 + 国考双线）

## 基本信息
- **目标考区**：广东省考（含广深）+ 国考双线备考
- **目标分数**：行测 `75+` ｜ 申论 `72+`（双线动态校准）
- **当前阶段**：基线诊断 & 专项提速提准
- **最近更新**：{today}

## 双线考情备忘
- **广东省考（90 分钟 / 90 题行测 + 150 分钟申论）**：重点拿下 **科学推理（5 题）**、**数字推理（5 题）**、资料分析与判断推理；申论偏向实务策论。
- **国考（120 分钟 / 130–135 题行测 + 180 分钟申论）**：重点兼顾 **20 题政治理论**、副省篇章阅读 / 地市逻辑一拖五、以及 5 题申论小题精准踩点。

## 当前聚焦短板（手动确认 / 复盘更新）
- 待完成首套广东省考与国考限时诊断卷后填入真实短板。
"""

TODAY_PLAN_TEMPLATE = """---
type: gwy-plan
date: {today}
---

# 今日公考计划（{today}）

- [ ] 打开 [[备考看板]] 查看当前薄弱考点与到期复刷
- [ ] 在 [公考真题墙](http://127.0.0.1:8791/index.html) 完成 1 组限时专项刷题（建议：资料 20 题或判断 20 题）
- [ ] 把卡壳错题点「📥 送教练」，在对话发送 `/wrong queue` 精讲归档
"""

WRONG_BASE_YAML = """filters:
  and:
    - 'file.inFolder("10_Projects/公务员备考/错题本")'
    - 'type == "gwy-wrong"'

properties:
  qid:
    displayName: 题号
  module:
    displayName: 模块
  topic:
    displayName: 细分考点
  region:
    displayName: 考区
  status:
    displayName: 掌握度
  error_type:
    displayName: 错因类型
  green_streak:
    displayName: 连绿
  next_review:
    displayName: 下次复刷
  sec:
    displayName: 耗时(秒)

views:
  - type: table
    name: "🔴 未过关错题"
    filters:
      and:
        - 'mastered != true'
    order:
      - file.name
      - module
      - topic
      - status
      - error_type
      - green_streak
      - next_review
      - sec
  - type: table
    name: "📚 按模块分组"
    groupBy:
      property: note.module
      direction: ASC
    order:
      - file.name
      - topic
      - status
      - error_type
      - next_review
  - type: table
    name: "✅ 三连绿已稳固"
    filters:
      and:
        - 'mastered == true'
    order:
      - file.name
      - module
      - topic
      - last_review
"""

SCORE_BASE_YAML = """filters:
  and:
    - 'file.inFolder("10_Projects/公务员备考/成绩记录")'
    - 'type == "gwy-score"'

properties:
  date:
    displayName: 日期
  region:
    displayName: 考区
  paper:
    displayName: 试卷
  score:
    displayName: 估分
  rate:
    displayName: 正确率(%)
  done:
    displayName: 已答
  total:
    displayName: 总题数
  duration_min:
    displayName: 用时(分)
  weak_mod:
    displayName: 最弱/超时板块

views:
  - type: table
    name: "📈 全部套卷成绩"
    order:
      - date
      - region
      - paper
      - score
      - rate
      - duration_min
      - weak_mod
  - type: table
    name: "🏛️ 按考区分组"
    groupBy:
      property: note.region
      direction: ASC
    order:
      - date
      - paper
      - score
      - rate
      - weak_mod
"""


def init_workspace(obs_root: Path, force_bases: bool = False) -> dict:
    today = dt.date.today().isoformat()
    created = []
    dirs = [
        obs_root / "学习计划",
        obs_root / "错题本",
        obs_root / "成绩记录",
        obs_root / "申论练笔",
        obs_root / "可视化面板",
        obs_root / "学习数据",
    ]
    for d in dirs:
        if not d.exists():
            d.mkdir(parents=True, exist_ok=True)
            created.append(str(d.relative_to(obs_root)) + "/")

    files = [
        (obs_root / "我的备考档案.md", PROFILE_TEMPLATE.format(today=today), False),
        (obs_root / "学习计划/今日计划.md", TODAY_PLAN_TEMPLATE.format(today=today), False),
        (obs_root / "错题本.base", WRONG_BASE_YAML, force_bases),
        (obs_root / "套卷成绩.base", SCORE_BASE_YAML, force_bases),
    ]
    for path, content, overwrite in files:
        if overwrite or not path.exists():
            atomic_write(path, content)
            created.append(str(path.relative_to(obs_root)))

    return {"ok": True, "obsidian_root": str(obs_root), "created": created}


def main() -> None:
    parser = argparse.ArgumentParser(description="幂等初始化公务员备考 Obsidian 工作区")
    parser.add_argument("obsidian_root", nargs="?", default=None)
    parser.add_argument("--force-bases", action="store_true", help="强制重置 .base 视图文件")
    args = parser.parse_args()
    obs_root = resolve_obsidian_root(args.obsidian_root)
    res = init_workspace(obs_root, force_bases=args.force_bases)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
