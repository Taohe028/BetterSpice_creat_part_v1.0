# BetterSpice_creat_part_v1.2

**一个 DeepSeek Harness（DSH）技能：在 BetterSPICE 1.2.0 里查参数、新建或放置元件（`.bspart`）。v1.2 默认走 ≤3 分钟快线，带计时脚本、合理性检查、风险分级与实机基准。**

> 版本：v1.2 · 2026-12-24
> DSH 技能名（frontmatter `name`）：`betterspice-create-part-v1-0`（目录名与技能名保持兼容；内容版本 v1.2）

## v1.2 新增

- **`scripts/fastpath.py`**：把快线落成可执行脚本，每个命令输出 `timing report`（`total_s` / `phases` / `within_budget`）：
  - `assess`：单位/列位/量级合理性检查 + `bspice parts validate` + 来源等级 + 风险分级；
  - `build`：compact spec + BetterSPICE 模板 → `.bspart`，自动写 `provenance.source`、跑 validate/sanity/risk；
  - `install`：`create-part` → AppData / library / 工作区同哈希 → `partDefs == AppData` 回读；
  - `place`：status / before → `place-part` → focus/select → screenshot → after → 旧元件/导线/name 不变、继电器 `p` 逐项映射、pins/variant、selection、截图全检查。
- **`scripts/units.py`**：把 eeworld/数据手册字符串转 SI：`14mΩ→0.014 Ohm`、`110mV→0.11 V`、`−55°C ~ 125°C→min/max`、`10ms→0.01 s`、`1.2 A²s→A2s`；未知单位报错。
- **合理性检查**：`min≤typ≤max`、已知 kind 的 unit、非温度负值、`pin_count`、继电器 variant 引脚集合、`coil−`(U+2212)、`p_coil≈V²/R`、`v_dropout<v_pickup`、pickup 不高于 nominal、`t_operate/t_release` 量级、保险丝 `r_cold` 量级、压敏 `vc>v1ma`、CMC `l_leak<l` 等。
- **来源等级与风险分级**：`source.level = page | search_snippet | pdf | manual | unknown`；`risk.flags` + `risk.requires_quick_review`（高风险器件/仅搜索摘要/来源未知/sanity warning）。高风险才做 ≤60s 窄快检，不再默认长终检。
- **测试**：`tests/` 20 个单元/文件检查；`tests/run_timing_test.py` 实机基准（临时放置 → 读回 → 清理 → 恢复视图）。
- **`BENCHMARKS.md`**：2026-12-24 实机计时结果。
- **`CHANGELOG.md`**：v1.0 → v1.2 变更。

## 数据源（自 v1.1 起）

- **首选 [`datasheet.eeworld.com.cn`](https://datasheet.eeworld.com.cn/) 的「规格参数」网页**，不下载 PDF、不逐页渲染。
- 用 `web_search site:datasheet.eeworld.com.cn "<MPN>" 规格参数` 定位；详情页/摘要里的参数表都记录 `source.level`（`page` vs `search_snippet`），不把摘要冒充页面。
- 只有 eeworld 无此型号 / 缺必填 / 冲突时才回退 LCSC/厂商网页或用户给的 PDF（见 `references/datasheet-verification.md`）。

## 快速开始

```powershell
$skill = '<workspace>\.dsh\skills\betterspice-create-part-v1-0'
$py = 'C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
$fp = "$skill\scripts\fastpath.py"

# 已有型号：直接放置（自动 before/after 回读、focus/select、截图、p 检查）
& $py $fp place --mpn 'JZC-11FH 012-1H1L' --at 28,1 --id K2 `
    --screenshot 'C:\...\JZC-11FH_012-1H1L_placed.png' --report 'C:\...\timing.json' --budget 30

# 新件：写 compact spec（例 tests/fixtures/jfc0603-1500fs.spec.json）
& $py "$skill\scripts\units.py" --json "14mΩ" "110mV" "−55°C ~ 125°C"
& $py $fp build --spec '<spec.json>' --out '<file>.bspart' --report '<build-timing.json>'
& $py $fp install --bspart '<file>.bspart' --workspace-copy '<workspace>\<MPN>.bspart' [--replace]
& $py $fp place --mpn '<MPN>' --at 28,1 --id K1 --screenshot '<workspace>\<name>_placed.png' --report '<timing.json>'
```

`build` 后若 `risk.requires_quick_review=true`，按 SKILL §3 在时间盒内做 ≤60s 的窄快检（可与 install/place 并行）；否则直接继续。

## 目录

| 文件 | 内容 |
|---|---|
| `SKILL.md` | v1.2 主流程：3 分钟时间盒 → §A 已有件 / §B 新建 → risk-gated 快检 → 交付 |
| `scripts/fastpath.py` | 计时 + validate/sanity/risk + build/install/place 脚本 |
| `scripts/units.py` | 单位/区间解析（mΩ、mV、ms、A²s、°C 范围） |
| `references/eeworld-lookup.md` | eeworld 搜索、规格表抄录、source level、WAF、35 秒回退 |
| `references/wizard-fields.md` | CMC / 保险丝 / 压敏 / 继电器字段 ↔ 模型 ↔ 列位 + JZC 示例 |
| `references/cli-workflow.md` | 手工 `bspice` 命令与排障（脚本优先） |
| `references/datasheet-verification.md` | PDF 回退、扫描件渲染、图读、来源冲突 |
| `references/subagent-check-template.md` | 高风险触发的 ≤60s 窄快检提示词 |
| `tests/test_fastpath.py`, `tests/test_skill_files.py` | 20 个单元/文件/构建测试 |
| `tests/fixtures/jfc0603-1500fs.spec.json` | eeworld JFC0603-1500FS 保险丝测试 spec |
| `tests/fixtures/jzc-11fh-012-1h1l.bspart` | 已验证继电器 bspart fixture |
| `tests/run_timing_test.py` | 实机一轮计时（临时 K2，自动清理/恢复） |
| `BENCHMARKS.md` | 实机结果摘要 |
| `CHANGELOG.md` | 版本变更 |

## 环境

- Windows，**BetterSPICE 1.2.0**（`D:\BetterSPICE\bspice.exe`），已打开窗口；
- Python：`C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（脚本只用标准库；PDF 回退另需 PyMuPDF，工作区 `pylibs\`）。
- 用户元件库：`%APPDATA%\BetterSPICE\parts\`；库副本：`D:\BetterSPICE\parts\library\`；工作区副本 + 当前 `doc.partDefs`。

## 说明

- 本技能是操作流程/检查清单，不包含厂商受版权保护的数据手册内容；参数以选定来源页面为准，记录 URL/行名与 source level，不编造 PDF 页码。
- 速度优先：3 分钟硬时间盒；不做 PDF 下载/逐页渲染、不做源码/二进制考古、不写长报告、不默认起子 agent。
- 正确性兜底：脚本 sanity/risk + 高风险窄快检；来源不完整或冲突时如实停下，不编值。
- License：未指定（默认保留所有权利）。
