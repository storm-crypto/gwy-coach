<div align="center">

# 🏛️ gwy-coach · 公务员备考 AI 教练 Skill

**广东省考（含广深）+ 国考双线备考 · Obsidian 原生双面板 · 与「公考真题墙」全自动数据联动**

[![配套刷题网站 kaogong_zhenti](https://img.shields.io/badge/配套刷题网站-kaogong__zhenti-2563eb?style=for-the-badge&logo=github)](https://github.com/storm-crypto/kaogong_zhenti)
[![在线体验真题墙](https://img.shields.io/badge/在线刷题-GitHub%20Pages-0f172a?style=for-the-badge&logo=githubpages)](https://storm-crypto.github.io/kaogong_zhenti/)
[![零外部依赖](https://img.shields.io/badge/Python%203.9%2B-零外部依赖-059669?style=for-the-badge)](scripts/)
[![双面板](https://img.shields.io/badge/可视化-Obsidian%20Bases%20%2B%20HTML驾驶舱-ea580c?style=for-the-badge)](#双面板可视化一览)

> **轻量、够用、不臃肿**：7 个核心指令 + 5 个零依赖 Python 脚本，自动接管刷题数据统计、薄弱考点诊断、错题归档与双面板渲染，把所有备考记录沉淀在你自己的 Obsidian 知识库里。

</div>

---

## 🔗 与「公考真题墙」生态闭环

本 Skill 是离线刷题网站 **[storm-crypto/kaogong_zhenti（公考真题墙）](https://github.com/storm-crypto/kaogong_zhenti)** 的官方后台教练搭档，两者通过本地 Obsidian `学习数据/` 目录全自动联动：

```mermaid
flowchart LR
    W["公考真题墙 (kaogong_zhenti)<br/>127.0.0.1:8791<br/>高频刷题 · 分板块计时 · 📥 送教练"] -->|"自动落盘 wall_store / wrong_queue"| O["Obsidian 公务员备考库<br/>错题本 · 成绩记录 · 申论练笔 · 学习数据"]
    W -.->|"复用 index-meta.js (351 细分考点)"| C["gwy-coach Skill<br/>讲题 · 控速体检 · 申论批改 · 计划"]
    O -->|"读取状态、耗时、错题队列与申论草稿"| C
    C -->|"脚本原子写入"| O
    O -->|"/desk 一键刷新"| D["双工作面板<br/>Obsidian 备考看板 (Markdown + Bases)<br/>+ 本地 HTML 可视化驾驶舱"]
    D -->|"一键复制教练指令"| C
```

- **前台刷题（[kaogong_zhenti](https://github.com/storm-crypto/kaogong_zhenti)）**：负责 96 套行测（10,635 题）/ 106 套申论高频刷题、国省考官方倒计时、分板块实时计时，遇到卡壳错题点 **`📥 送教练`** 一键入队。
- **后台教练（本仓库 `gwy-coach`）**：自动读取网站落盘的 `gwy_wall_v1_state.json`、`wrong_queue.json`、`sessions` 与申论草稿箱 `slDrafts`，无需手工搬运即可精准诊断**七大模块正确率 × 控速红线**与 **Top 薄弱细分考点**。

---

## ✨ 核心特性

- **广东省考（含广深）+ 国考双线定制**：
  - 完整覆盖 **7 大模块**：政治理论（国考 20 题单列）、常识判断、言语理解、判断推理（含地市一拖五）、**科学推理（广东专属）**、资料分析、数量关系（含**粤/深特色数字推理**）。
  - 区分「不会做」与「做得慢」：内置官方单题控速红线（政治 `≤25s` · 常识 `≤30s` · 言语/判断 `≤55s` · 科推 `≤60s` · 资料/数量 `≤75s`）。
- **零重复存储的细分考点雷达**：直接复用 `kaogong_zhenti/data/index-meta.js` 的 351 个细分考点与近 5 年考频，结合你的错误率与单题均时自动排出最值得优先攻克的薄弱考点。
- **三连绿抗遗忘 SRS（与真题墙完全同口径）**：`不会(1天) → 半会(3天) → 绿1(7天) → 绿2(15天) → 连续 3 绿稳固通关 ✓`。
- **防幻觉真题核验**：通过 `scripts/lookup_question.py` 直接从本地分片提取真题原题与材料，支持 `--no-answer` 无泄题间隔复习。

---

## 🖥️ 双面板可视化一览

运行 `/desk`（或 `python3 scripts/build_panels.py --open`）即可同时刷新两套互补面板：

1. **Obsidian 原生总控看板（`备考看板.md`）** — 完全留在 Obsidian 内浏览：
   - 顶部 Callout 实时同步状态（累计刷题、综合正确率、三连绿稳固数、待讲队列、到期复刷、申论草稿箱）
   - 七大模块水平 & 控速红线体检表 + Mermaid `xychart-beta` 正确率 vs 目标线对比图
   - 薄弱细分考点 Top 12 雷达表
   - 底部直接内嵌两张 **Obsidian 官方 Bases 交互筛选表**：`错题本.base`（未过关 / 按模块分组 / 三连绿稳固）与 `套卷成绩.base`（全部套卷 / 按考区分组）
2. **本地 HTML 可视化驾驶舱（`可视化面板/index.html`）** — 浏览器秒开，零外网依赖：
   - 深浅色主题切换、顶部 6 项核心 KPI 卡
   - 七大模块「正确率进度条 + 单题均时 vs 红线进度条」双维度体检卡
   - 薄弱细分考点 Top 15 排行 + 套卷估分趋势 SVG 折线图
   - 待讲队列 / 到期复刷清单 + 一键复制教练指令按钮 & 直达公考真题墙链接

---

## 🧭 7 个核心指令（够用不冗余）

| 指令 | 职责与产出 |
| :--- | :--- |
| `/load` | 首次自动初始化 Obsidian 工作区与 `.base` 视图；输出 5 槽位诊断快照（进度 / 模块体检 / 薄弱点 / 待办 / 建议） |
| `/desk` | 一键刷新并打开 Obsidian 原生看板 (`备考看板.md`) + 本地 HTML 驾驶舱 (`可视化面板/index.html`) |
| `/wrong [题面\|queue]` | 精讲行测错题并归档至 `错题本/[模块]/`；传 `queue` 批量处理网站「📥 送教练」队列并自动出队 |
| `/review [qid\|模块]` | 无泄题间隔复习（先出纯净题干，作答后给解析并记录耗时与红/黄/绿结果，重算三连绿排期） |
| `/paper [latest\|卷名]` | 自动导入网站 `sessions` 整卷记录（或手工录入模考分），生成分模块得分与控速超红线深复盘卡 |
| `/shenlun` | 直读网站申论草稿箱 `slDrafts` 或粘贴作答，按国考/广东省考采分点逐条批改并沉淀至 `申论练笔/` |
| `/plan [今日\|本周]` | 结合薄弱考点与到期队列生成精炼可执行计划，落盘至 `学习计划/今日计划.md` |

---

## 🚀 快速开始

### 1. 安装 Skill 与配套刷题网站

准备 **Python 3.9+**、**Obsidian**（建议开启内置核心插件 `Bases`）以及支持 `SKILL.md` 的 AI 助手（Antigravity / Claude Code / Codex 等）：

```bash
# 1) 克隆本 Skill 到全局 skills 目录（以 ~/.gemini/config/skills 为例）
git clone https://github.com/storm-crypto/gwy-coach.git ~/.gemini/config/skills/gwy-coach

# 2) （推荐）克隆配套刷题网站「公考真题墙」以开启全自动刷题与控时联动
git clone https://github.com/storm-crypto/kaogong_zhenti.git ~/Documents/公考做题网站
```

### 2. 配置环境变量（可选，默认已适配常见目录）

在 `~/.zshrc` 或 `~/.bashrc` 中设置：

```bash
export GWY_OBSIDIAN_ROOT="/path/to/your/obsidian/vault/公务员备考"
export GWY_SITE_ROOT="$HOME/Documents/公考做题网站"
```

### 3. 日常备考闭环

```text
# 1. 启动本地真题墙（双击 启动公考刷题.command 或运行 python3 server.py），在 http://127.0.0.1:8791 刷题
# 2. 遇到卡壳错题点「📥 送教练」，刷完回到 AI 教练对话：
/load          # 查看最新模块正确率、控速体检与薄弱考点
/wrong queue   # 批量精讲网站送来的错题并自动归档建卡
/paper latest  # 对刚交卷的整卷做分模块控时深复盘
/desk          # 刷新 Obsidian 备考看板与本地 HTML 驾驶舱
```

---

## 📁 仓库结构

```text
gwy-coach/
├── SKILL.md                      # Skill 主入口（全局口径、控速红线、7 指令路由）
├── references/                   # 按需加载的专项参考
│   ├── xingce-coaching.md        # 行测七大模块精讲与控速方法论（广东+国考双线）
│   ├── shenlun-coaching.md       # 申论五大题型踩分批改标准（国考180m / 广东150m）
│   └── site-bridge.md            # 公考真题墙 (127.0.0.1:8791) 共享数据与 API 契约
└── scripts/                      # 5 个零依赖 Python 3.9+ 确定性脚本
    ├── gwy_lib.py                # 共享核心库（wall_store + index-meta 聚合诊断 & 三连绿 SRS）
    ├── init_workspace.py         # 幂等初始化 Obsidian 目录、档案与 .base 数据库视图
    ├── coach_ops.py              # 统一数据读写 CLI（load/queue/wrong/review/paper/shenlun/plan）
    ├── build_panels.py           # 双面板生成器（Obsidian 备考看板.md + 本地 HTML 驾驶舱）
    └── lookup_question.py        # 本地真题分片精准检索引擎（支持 --no-answer 防泄题）
```

---

## 🌟 关联项目

- **前台刷题工作台**：[storm-crypto/kaogong_zhenti](https://github.com/storm-crypto/kaogong_zhenti) — 公考真题墙（国考 · 广东 · 深圳 · 广州 202 份真题 · 实时控时 · 申论双栏 · Obsidian 自动落盘）
- **姐妹项目（考研版）**：[storm-crypto/kaoyan-2027-coach](https://github.com/storm-crypto/kaoyan-2027-coach) — 考研 2027 全科 AI 备考教练 Skill
