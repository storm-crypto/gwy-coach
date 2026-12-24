# 公考真题墙网站联动规范

本参考描述 `gwy-coach` 与本地 **公考真题墙** 刷题网站（`~/Documents/公考做题网站/`，`http://127.0.0.1:8791`）的数据契约。

## 1. 共享数据路径（`GWY_OBSIDIAN_ROOT/学习数据/`）

| 路径 | 写入方 | 消费方 | 说明 |
|---|---|---|---|
| `学习数据/wall_store/gwy_wall_v1_state.json` | 网站 `server.py` | `gwy_lib.py`、`coach_ops.py`、`build_panels.py` | 实时刷题标记 `marks`、逐次记录 `logs`（含单题耗时 `sec`）、整卷会话 `sessions`（含分模块得分与用时 `modStats`）、申论草稿 `slDrafts`、AI 笔记 `notes` |
| `学习数据/wrong_queue.json` | 网站「📥 送教练」按钮 (`POST /api/queue/wrong`) | `coach_ops.py queue-list/pop`、`/wrong queue`、`/load` | 一键送入的待讲错题队列，无需复制粘贴 |
| `学习数据/daily_summary/YYYY-MM-DD.{json,md}` | 网站每日战报 | 参考快照 | 当日刷题汇总 |
| `学习数据/错题本/*.md` | 网站一键导出错题本 | 参考查阅 | 网站侧批量导出的错题 Markdown |

## 2. 网站真题元数据复用（零重复存储）

- 网站 `~/Documents/公考做题网站/data/index-meta.js` 内含全库 96 套行测 / 351 个细分考点 (`topics`) 的 `qIds` 映射。
- `gwy_lib.py` 直接读取 `index-meta.js` 构建 `qId -> {mod, group, topic, region, year, ptype}` 索引，因此**只要用户在网站刷了题，教练就能自动算出每个模块和每个细分考点的正确率、实测均时、超速情况与薄弱度排行**。
- 需要查阅具体题目原文、选项、给定材料和官方解析时，调用 `scripts/lookup_question.py --qid <qid>` 从 `data/shards/*.js` 精确提取。

## 3. 网站侧新增轻量 API（`http://127.0.0.1:8791`）

- `GET /api/queue/wrong`：返回当前待讲错题队列 `{ok, count, items}`。
- `POST /api/queue/wrong`：将单道行测题加入待讲队列（按 `qid` 去重更新），自动持久化到 `学习数据/wrong_queue.json`。
- `POST /api/queue/wrong/remove`：传 `{"qid": "..."}` 或 `{"qids": [...]}` 将已精讲归档的题目移出队列。
