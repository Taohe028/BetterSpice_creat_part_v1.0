# Changelog — BetterSPICE create-part skill

## v1.2 — 2026-12-24

- **新增 `scripts/fastpath.py`**：把快线落成可执行脚本与计时报告。
  - `assess`：结构/值合理性检查 + `bspice parts validate` + 来源等级 + 风险分级。
  - `build`：从 compact spec + BetterSPICE 模板生成 `.bspart`，自动填 `provenance.source`，跑 validate/sanity/risk。
  - `install`：create-part → AppData/library/workspace 同哈希 → `partDefs == AppData` 回读。
  - `place`：status/get-circuit 前后快照 → place → focus/select → screenshot → 回读；校验旧元件不变、p 映射（继电器逐项）、pins/variant、选中态。
  - 每份报告带 `total_s` / `phases` / `budget_s` / `within_budget`。
- **新增 `scripts/units.py`**：eeworld/数据手册字符串 → SI 值（mΩ、mV、ms、A²s、−55~125°C 等）；未知单位报错，不静默丢单位。
- **新增合理性检查**：min≤typ≤max、已知 kind 的 unit、非温度负值、继电器 variant 引脚集合、U+2212 `coil−`、`p_coil≈V²/R`、`v_dropout<v_pickup`、pickup 不高于 nominal、`t_operate/t_release` 量级、保险丝 `r_cold` 量级、压敏 `vc>v1ma`、CMC `l_leak<l` 等。
- **来源等级 + 风险分级**：`source.level = page|search_snippet|pdf|manual|unknown`；`risk.flags` 与 `risk.requires_quick_review`（高风险器件 / 仅搜索摘要 / 来源未知 / sanity warning）。
- **可选窄快检**：高风险才触发，≤60 秒、并行；旧 v1.0 的逐页 PDF + 长报告终检不再是默认。
- **新增 tests/**：15 个单元测试（单位/区间解析、 sanity 负例、risk、copy、模板构建、已有继电器 assess）；`tests/run_timing_test.py` 实机计时基准（临时放置、回读、清理、恢复视图）。
- **新增 BENCHMARKS.md**：记录 2026-12-24 实测结果。
- **文档更新**：SKILL、eeworld-lookup、wizard-fields、cli-workflow、datasheet-verification、subagent-check-template、README。

## v1.1 — 2026-12-24

- 参数优先 `datasheet.eeworld.com.cn`「规格参数」网页，不下载 PDF、不逐页渲染。
- 3 分钟硬时间盒；已有同型号直接放置；移除默认独立子 agent 深检；新增 relay 字段表。

## v1.0 — 2026-12-24

- 初版：PyMuPDF 全页渲染 + 字段表（CMC/保险丝/压敏）+ bspice 控制接口 + 必须独立子 agent 终检。
