---
name: betterspice-create-part-v1-0
description: 在 BetterSPICE 1.2.0 里查参数、新建或放置元件（.bspart）时用，默认 ≤3 分钟快线。优先查 datasheet.eeworld.com.cn 的「规格参数」网页，不下载 PDF；含快速脚本 fastpath.py（计时/合理性检查/风险分级/构建安装放置）、继电器/CMC/保险丝/压敏字段映射。用户说“新建元件模型 / 建个模型 / 元件向导 / 数据手册填表 / 没有这个模型 / 放一个共模电感、保险丝、继电器…”时也用。
---

# BetterSPICE 新建元件模型（v1.2 · 3 分钟快线 + 计时/合理性/风险分级）

> **v1.2（2026-12-24）**：把快线从“口头规则”落成脚本与测试——`scripts/fastpath.py` 负责计时、min/typ/max 与量级/单位合理性检查、风险分级、从 spec 构建、安装和回读；高风险才触发 30–60 秒的窄范围快检。数据仍先查 **`https://datasheet.eeworld.com.cn/` 的「规格参数」网页**，**不下载 PDF、不逐页渲染**。
>
> 时间目标 **2:30 完成、3:00 硬停**；`fastpath.py` 的每步报告里有 `total_s`、`phases`、`within_budget` 可直接验收。

## 3 分钟时间盒

| 累计 | 动作 | 达标线 |
|---|---|---|
| 0:00–0:10 | `bspice app status`、`parts-list --query <MPN>` | 已存在同型号 → 走 §A，直接放 |
| 0:10–0:45 | eeworld 查参（最多 2 次搜索）；`units.py` 换算 | 准确 MPN 的必填值 + URL + **source level** |
| 0:45–1:00 | 写 compact spec → `fastpath.py build` | 模板+validate 0/0+sanity OK+risk 输出 |
| 1:00–1:10 | `fastpath.py install` | `applied:true`、partDefs=AppData、三处哈希一致 |
| 1:10–1:30 | `fastpath.py place`（已含 focus/select/截图/回读/p 校验） | `verification.ok:true`、`within_budget:true` |
| 1:30–2:15 | 固定自检（§6）；如 risk=high → 并行窄复核 ≤60s | 数值/列/单位/空项/p 全过 |
| 2:15–2:50 | 最终答复（短平快） | 2:50 后不再调查；3:00 前发完 |

- 单个网页查询设 **≤35 秒**：30 秒拿不到关键字段就回退或停下；不为补资料下载 PDF。
- 只做一次 `create-part`；来源先定好，不先建档再换源 `--replace`。
- 不生成大报告/大证据包/逐页 PDF；有截图、`.bspart`、timing JSON（如需）即可。
- **不把旧 v1.0 的“必须逐页 PDF + 必须子 agent 终检”带回默认**：本 skill 默认不走；只有高风险或用户明确要求才做窄范围快检。

## 工具与数据源

- BetterSPICE 1.2.0：`D:\BetterSPICE\bspice.exe`（`bspice app …` 控制当前窗口；CUA 被拒/超时**不要重试**）。
- 查参：**首选 `https://datasheet.eeworld.com.cn/`** 的「概述 / 规格参数」；**不点下载 PDF**。方法/URL/WAF/示例见 `references/eeworld-lookup.md`。
- 字段表：`references/wizard-fields.md`（CMC / 保险丝 / 压敏 / **继电器**；含模型映射、列位、默认值、JZC 实例）。
- PDF 仅回退：见 `references/datasheet-verification.md`。
- **v1.2 脚本（都用 `C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe` 直接跑，无需设 PYTHONPATH）**：

```powershell
$skill = '<本 skill 目录>'
$py = 'C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
$fp = "$skill\scripts\fastpath.py"
& $py "$skill\scripts\units.py" --json "14mΩ" "−55°C ~ 125°C"
& $py $fp assess --bspart '<file>.bspart' --source-level page
& $py $fp build --spec '<spec>.json' --out '<file>.bspart' --report '<timing.json>'
& $py $fp install --bspart '<file>.bspart' --workspace-copy '<workspace>\<MPN>.bspart' [--replace]
& $py $fp place --mpn '<MPN>' --at 28,1 --id K2 --screenshot '<workspace>\<name>_placed.png' --report '<timing.json>' --budget 30
```

- 脚本都直接传 argv（无 shell 引号问题）；返回 JSON，退出码 0 表示本次命令通过。
- 时间/结果看 `report`：`total_s`、`phases`、`within_budget`；`place` 的 `verification.ok` 会检查 `p`（继电器逐项对 electrical 的映射）、pins/variant、旧元件/导线未变、选择态和截图。
- `tests/`：单元测试 + eeworld 保险丝 spec fixture；`tests/run_timing_test.py` 是实机计时基准。`BENCHMARKS.md` 记录实际结果。

## A. 已有型号：直接放置（目标 <30 秒）

`parts-list --query <MPN>` 已能查到准确 MPN 时，**不要再建/再查手册**：

1. `get-circuit` 看现有占位，选一个空网格点 `at`；别压线/压元件。可以先截图，但 `fastpath.py place` 会自动抓最终截图。
2. 运行 `fastpath.py place --mpn '<MPN>' --at x,y --id K2 --screenshot '<workspace>\<...>_placed.png' --report '<timing.json>' --budget 30`。
   - 它依次：status → get-circuit（前）→ `place-part --part-ref` → view-focus → select → screenshot → get-circuit（后）→ 验证。
   - `--part-ref` 才安全支持带空格的 MPN；不要用下划线文件名当 partRef。
3. 读回 JSON：`ok`、`verification.ok`、`verification.instance.p`、`drawing_todo`、`total_s`。若失败，按 `failures` 修，不要瞎试。
4. 交付：位号/网格位置/截图/实例 `p`/文件；四脚未接线时说明 `OPEN_PIN` 正常、未擅自 wire、未保存用户电路。

## B. 新建型号

### 0. 先看现场（≤10 秒）

- `bspice app status` → `"mode":"app"`、`"reachable":true`；`parts-list --query <MPN>` 查重。已有就走 §A。
- 需要放置时只抓一次 `get-circuit`（`fastpath.py place` 自己会抓；不要重复手工抓）。**不跑 `tools.json`/源码/二进制**。

### 1. 快速查参数（0:10–0:45，eeworld 优先）

1. 用 `web_search` 搜 `site:datasheet.eeworld.com.cn "<MPN>" 规格参数`；最多 2 次。核对准确 MPN/厂牌/型号行，别抄相邻型号（`JFC0603-1500FS` ≠ `1800FS`）。
2. 从「规格参数」表抄原值（`概述`只补缺）；用 `units.py --json '<value>' ...` 转 SI：`14mΩ→0.014 Ohm`、`110mV→0.11 V`、`-55°C ~ 125°C→min -55,max 125 C`、`1.2 A²s` 保留 `A2s`。
3. **记录 source level（必填）**：
   - `page`：真的打开了详情页看到规格表；
   - `search_snippet`：只拿到搜索摘要表；
   - `pdf`：看了实际 PDF 页（仅回退）；
   - `manual`：用户给的值；`unknown`：不明。
   `url`、`accessed`（UTC 日期）、必要行名/原值写进 spec `source`。**不要把 snippet 冒充 page。**
4. eeworld 无/缺必填/显著冲突：35 秒内换回退（用户 PDF、LCSC/厂商网页）；仍无则停并说明缺哪字段。**不下载 PDF**，除非用户要求/缺值回退。
5. 手册/网页没有的字段：留空列「页面无/手册无 + 默认值影响」；推导写公式标「推导」；不拿相邻型号或经验补。

### 2. 写 compact spec + build（0:45–1:00）

- spec 是 JSON（例：`tests/fixtures/jfc0603-1500fs.spec.json`）：`mpn/manufacturer/family/description/kind/variant/package/electrical/source/provenance_notes`。
- `electrical` 每个 key 仍是 `{typ|max|min, unit, note}`；`package.name`、`pins` 按模板/实际；`source.level` 必填；`variant`（继电器 `spst_no` 等）会被写入 `identity.variant`；`package.fields.pin_count` 未写时脚本按 pins 自动补。
- 运行 `fastpath.py build --spec <spec> --out <file>.bspart --report <timing.json>`：
  - 自动取模板、合并、写 UTF-8、跑 `parts validate`、`sanity_check`、`classify_risk`。
  - 看 JSON：`ok` 必须 true；`validate.errors/warnings` 必须 0；`sanity.errors` 为空；`risk` 见 §3。
  - 若失败：按 `sanity.errors`/validate 只修对应项一次，重跑 build；别靠猜瞎填。
- 需要手工看字段：`references/wizard-fields.md`；继电器 `electrical.t_op`（°C，仅保存）≠ 模型时间 `t_op`（来自 `t_operate`）；`coil−` 用 U+2212。

### 3. 合理性检查与风险分级（脚本自动；1:00）

`fastpath.py build` / `assess` 自动做：
- **通用**：min≤typ≤max；已知 kind 的单位严格匹配 SI；必填字段存在；非温度字段不能为负；`package.pins` 编号唯一、`pin_count`一致。
- **继电器**：variant 的引脚函数集合、`coil−` U+2212、`p_coil≈v_coil²/r_coil`、`v_dropout<v_pickup`、pickup 不高于 nominal、`t_operate/t_release` 在 0..1 s、线圈电阻/电压/电流为正。
- **保险丝**：i_rated/v_rated/r_cold/i2t>0；r_cold 过大报警（mΩ→Ω 忘换算）。**压敏**：v1ma/vc/…>0、vc>v1ma、c 过大报警。**CMC**：l/dcr/irated>0、l_leak<l。
- **风险 flags**：`high_risk_kind`（fuse/MOV/TVS/GDT/relay/SSR/offline PSU/charger 等）、`source_search_snippet`、`source_unknown`、`missing_source_url`、`sanity_warnings`、`derived_values_present`、`pin_numbers_external_evidence`。
  - `requires_quick_review=true`（high）：高风险器件 / 仅搜索摘要 / 来源未知 / sanity warning。
  - 中/低：无上述 critical flag；derived 本身不阻塞。
- **high 时**：先尝试把关键安全字段从`search_snippet`升级为`page`（打开详情页看表）；仍 high 就用 `references/subagent-check-template.md` 起 **≤60 秒、只核数值/列/单位/p 的窄复核**，**并行**跑 install/place；到 2:40 未回或 FAIL 就如实报未完全验证/未通过，不超 3 分钟硬撑。
- 不要为了“降风险”把 `search_snippet` 伪装成 `page`；也不要绕过 `requires_quick_review`。

### 4. 安装、落盘、回读（1:00–1:10）

`fastpath.py install --bspart <file>.bspart --workspace-copy '<工作区>\<MPN>.bspart' [--replace]`：
- 内部先 `assess`（validate+sanity），再 `create-part`；若同名件存在且修改/覆盖须用户授权/`--replace`。
- 定位 AppData 规范化后的 `.bspart`，原样复制到 `D:\BetterSPICE\parts\library\` 和 `--workspace-copy`；三处哈希一致。
- `get-circuit` 回读 `doc.partDefs[MPN] == AppData JSON`；报告 `ok:true`。`--replace` 后脚本会额外确认已有实例仍在（见 place/后续检查）。

### 5. 放置（1:10–1:30）

- 选空网格 `at`（基于当前 `get-circuit`/截图）。运行 `fastpath.py place --mpn '<MPN>' --at x,y --id K1 --screenshot '<工作区>\<...>_placed.png' --report '<timing.json>' --budget 30`。
- 它自动 `place-part --part-ref` / `view-focus` / `select` / `screenshot` / get-circuit 前后对比：
  - 唯一新增的 id==指定 id；已有元件/导线/labels/probes/sim/name 不变；
  - `p.model`=MPN；继电器逐项 `p` 与 partDefs 的 electrical 按映射一致；pins/variant 在；
  - `selection` 为新 id；截图写入成功。
- `drawingTodo` 有 `OPEN_PIN` 表示引脚未接；用户只让放置时正常，**别 wire**。用户要求才 `save-circuit`；untitled 不擅自保存。
- 若 `verification.ok=false`：按 `failures` 修；需要 `--replace` 时重新 install 后再放置，并确认旧实例 p 未丢。

### 6. 固定自检（脚本会自动打大半；1:30–2:15）

- [ ] `build` 报 `ok:true`、`validate` 0 error/0 warning、`sanity.errors=[]`。
- [ ] `assess.risk`：记录 `level/flags/requires_quick_review`；high 处理见 §3。
- [ ] 每值准确来自 eeworld 行；列位/单位换算对（14mΩ=0.014Ω、110mV=0.11V、10ms=0.01s）；不拿相邻型号。
- [ ] 空项清单：页面无 + 模型默认 + 影响；推导已标（`derived_fields`）；`source.level/url/accessed` 已写。
- [ ] `install.ok:true`；三处 .bspart 哈希同；partDefs=AppData。
- [ ] `place.verification.ok:true`；截图看得到、标签 MPN、没有压线/压元件；旧电路未变；未授权 wire/save。
- 任一项失败：只修必要项一次；不能在时间盒内解决就如实报，不编 PASS。

### 7. 交付（≤3:00）

简短 1 屏内：
- 位号/位置/截图/是否接线（OPEN_PIN）/是否保存；
- 文件三处 + 当前 partDefs/实例；`p`（关键值）；
- **来源 level + URL/行名**（或回退 PDF 页）+ 关键值/列；
- **空项 + 原因 + 默认值影响**；推导字段；
- `validate` 0/0；`timing`：`total_s`、是否 `within_budget`；
- 若 risk high：快检结论/是否并行完成。
- 不写独立验收报告/大证据包，除非用户要求；timing JSON 只留必要报告时用 `tests/results/`（基准）。

## 容易出错的地方 / 本次新坑

- **source 级别**：摘要不是详情页；高风险/关键安全值只用 snippet 会被 `requires_quick_review` 拦，不要伪装 `page`。
- **列串/单位**：`v_contact_max` 名字像电压，实为最大切换电流 A；`v_contact` 才是最大切换电压 V；`t_op` 是环境温度不映射；`t_operate` 才是模型时间；`coil−` 是 U+2212。
- **继电器 variant**：SPST-NO 4 脚，`identity.variant:"spst_no"`；模板默认是 5 脚 SPDT，直接照抄会 pins/variant 错。
- **eeworld**：型号逐字符；`概述`与`规格参数`冲突报告；WAF 时用搜索摘要并降级 source level；别折腾验证码/下载 PDF。
- **PDF 回退**：扫描件无文字层要渲染；表格文字顺序会错乱；曲线只图上有；见 `references/datasheet-verification.md`。
- **PowerShell**：别用默认编码写中文；脚本自身已用 UTF-8/argv；`bspice` 的输出重定向坑见 `references/cli-workflow.md`。
- **用户布局**：用户刚拖过/缩放过的 K1 不恢复；`--replace` 确认 p 还在即可。
- **`--replace` 后**：重新 `get-circuit` 确认原实例 `p`/位置未丢；脚本 place 会比对，install 单独时需手工看已存在实例。

## 怎样算办成（v1.2）

- 3 分钟内答复（目标 2:30），或如实报未完成阶段/FAIL；不把未完成说成 PASS。
- `build/assess` `ok:true`，validate 0/0，sanity errors 空；risk 已处理。
- `.bspart` 在 AppData、library、工作区一致；`doc.partDefs[MPN]` 完整。
- 若已放置：`fastpath.py place` 的 `verification.ok:true`（p/pins/variant/旧电路/截图）且截图可见。
- 交付含来源 level+URL/行、空项+默认值影响、validate、timing；不编造页码/来源。

## 什么时候停下交给用户

- 35 秒内 eeworld 没数据/缺必填/WAF 且回退也无值：停，说明缺哪项。
- 关键数值冲突且影响安全/选型：报告冲突；不确定先问。
- 无 kind/模板、需自定义符号、列别或估值没把握、用户只让放却要接线方案、覆盖已有件/保存/改名/删除：先问或只做已授权。
- 3:00/预算到了仍 FAIL 或快检未回：如实报；不超时硬撑，不只为了赶时间编值。

## 独立深检（非默认）

- v1.0 的逐页 PDF + 独立 subagent 终检已不在默认流程；`references/subagent-check-template.md` 保留作 v1.2 的 **risk-gated 窄快检**（≤60s），或用户明确另行要求完整终检时用（则不属 3 分钟承诺）。
