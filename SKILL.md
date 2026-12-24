---
name: betterspice-create-part-v1-0
description: 在 BetterSPICE 1.2.0 里按数据手册新建元件模型并放进电路时用——库（160,807 个模型）里没有这个型号、要填「新建元件」向导、要写或改 .bspart、要放一个共模电感/保险丝/压敏电阻等自定义元件时，也用于核对已建好的 .bspart 是否正确。含元件向导各字段取值、数据手册核对（必须看渲染图）、bspice 控制接口落地、以及交付前必须交给子 agent 的独立终检。用户说“新建元件模型 / 建个模型 / 元件向导 / 数据手册填表 / 没有这个模型 / 放一个共模电感”时也用。
---

# BetterSPICE 新建元件模型（v1.0）

把数据手册里的一个型号做成 BetterSPICE 的元件（`.bspart`），放进用户已打开的电路里，最后**必须**让一个独立子 agent 复核后再交付。

## 入口

- 用户说「在 BetterSPICE 里建一个 X 的模型 / 放一个 X / 没有这个模型 / 按这份数据手册填 / 元件向导帮我填」时走这里。
- 适用：BetterSPICE 1.2.0（Windows）。本机安装在 `D:\BetterSPICE`，命令行 `D:\BetterSPICE\bspice.exe`（下简称 `bspice`），已打开的窗口由它可以驱动。
- 两条腿：
  - **控制接口** `bspice app …`：直接改用户当前窗口里的电路、元件库；不需要点界面。**CUA 访问 BetterSPICE 被拒或超时（APP_ACCESS_TIMED_OUT）时不要重试 CUA，改用这条。**
  - **数据手册**：PyMuPDF 读文字 + **渲染页面看图**。详细方法在 `references/datasheet-verification.md`。
- 先看 `references/wizard-fields.md`（各 kind 的字段 key 与向导中文标签）、`references/cli-workflow.md`（命令与 PowerShell 抓输出的坑）、`references/subagent-check-template.md`（终检提示词）。
- 产物落点（交付时逐一确认）：
  - 用户元件库：`%APPDATA%\BetterSPICE\parts\<slug>.bspart`（`create-part` 自动写，会进「我的元件」）
  - 用户要求的库副本：`D:\BetterSPICE\parts\library\<slug>.bspart`
  - 工作区副本：`<工作区>\<MPN>.bspart`（复核用）
  - 若已经放置：当前打开电路的 `doc.partDefs` 里有该元件定义，`doc.parts` 里有它的实例

## 步骤

### 0. 先看现场

1. `bspice app status` → 要看到 `"mode":"app"`、`"reachable":true`，并记下当前电路名 / 元件数。够不到窗口就请用户先打开 BetterSPICE，别改用 headless 冒充。
2. `bspice app tools > tools.json` 看当前版本的工具和参数 schema；每个命令都能 `bspice app <command> --help`。
3. 查重：`bspice app parts-list --query <MPN>`，已有就改它（`--replace`），别重复建。
4. 把当前电路抓下来存成文件（**用 `cmd /c` 重定向**，见 references）：看已有元件的坐标、空位、当前 view；`bspice app screenshot -o <png>` 看一眼。
5. 数据手册：用户给路径就用它；没给就找厂商官网/LCSC 的官方 PDF，下到 `<工作区>\datasheets\`，保留原文件名。

### 1. 把手册读透（动笔前）

1. PyMuPDF：`page.get_text()` 拿文字，`page.find_tables()` 拿表格；**每一页都要 `get_pixmap(dpi=150~220)` 渲染成 PNG 看图**——文字抽取会把表格按列拆乱、也会完全漏掉曲线图。
2. 找**准确型号那一行**（不是相邻行），把每个参数的 **最小/典型/最大、单位、测试条件、脚注** 抄下来，记下页码（填「在数据手册中的位置」）。
3. 有曲线/图的（例如 MOV 的钳位、共模电感的 CM/DM 阻抗）：**图是数据**。要读就按坐标轴刻度校准后读，交付时标「**图读，典型**」，不要写成表格值。
4. 核对版本：旧网页表、旧 PDF、新 PDF 可能打架（例：JFC2410 旧 18 mΩ/67.245 A²s，06-16-25 版 11.0 mΩ/75.245 A²s）→ **以最新官方 PDF 为准**，有出入就报告。
5. 手册没有的：**记成「手册无」**，不要从别的型号/经验补。

### 2. 定字段（wizard 字段 ↔ bspart key）

- 用 `bspice parts new --template <kind> -o <file>.bspart` 拿模板（kind 例：`passives.cmc`、`protection.fuse`、`protection.mov`）。模板 `note` 就是字段的取值提示。
- 逐个把手册值放进对应的 `{min|typ|max, unit}`；**Max 值放 `max`，Typ 放 `typ`，别串列**。单位严格：`mΩ→Ω`（50mΩ=0.05）、`pF→F`（360pF=3.6e-10）、`mH→H`（10mH=0.01）。
- 常用 kind 的完整字段表见 `references/wizard-fields.md`（CMC / 保险丝 / 压敏电阻，含模型参数默认与推导）。
- `identity`：mpn、manufacturer、family、description；`package`：mounting（`smd`/`tht`）、name、pins（number/name/function，要与符号的 a1/b1/a2/b2 或 a/b 对应）。
- 只有需要覆盖模型默认时才写 `model.live.p`（如 `k=0.995`）。
- **不支持/没把握的 kind**：不要臆造 key；停下问用户或只做模板里有的字段。

### 3. 空项与估值（硬性）

- 手册没有的字段：**留空**，并在交付里写清：字段 → 「手册无」→ 模型于是用什么默认值（从模板 note、`bspice app tools` 描述、用户手册里查）→ 对仿真有没有影响。
- 必须填的（带 `*`）不能空；空着会被检查拦下（例：`Inductance per winding` required）。
- 估算/图读：值里或 `note` 里写明依据（页码+曲线名+「图读」），不要放进「来自数据手册」的口径；能问就先问。
- **禁止偷偷留空或把估值当真值。** 每次填完都要主动列出「空项清单」。

### 4. 建元件、校验、落盘

1. 写 UTF-8 JSON（用 Python 写，别用 PowerShell 默认编码写中文）。`bspice parts validate <file>.bspart` → 必须 `0 error(s), 0 warning(s)`。
2. 进应用：`bspice app create-part --bspart @<file>.bspart`；已存在则加 `--replace`。
   - 成功回 `{"applied":true,"summary":"Part <MPN> (<type>)"}`；写进 `doc.partDefs` 与 `%APPDATA%\BetterSPICE\parts\`。
3. 回读确认：`bspice app parts-list --query <MPN>`（应出现 user 来源）；`bspice app get-circuit` 里 `doc.partDefs[<MPN>].electrical` 有你填的全部字段。
4. 把同一份 `.bspart` 复制到 `D:\BetterSPICE\parts\library\`，并在工作区留一份。
5. `--replace` 后要再看 `get-circuit`：**已放置实例的 `p`（l/dcr/k/irated/model…）还在，没有被改掉或挪位**（用户可能刚拖过位置，别“纠正”回去）。

### 5. 放置

1. 从 `get-circuit` 的 pins 算出现有元件占的范围，挑一块**空位**的网格点 `at`（先 `screenshot` 确认）；不要压线/压元件。
2. `bspice app place-part <MPN> --at x,y [--rot 0|90|180|270] [--id L1]` → 回 `"added":["L1"]`。
   - 回里的 `drawingTodo` 有 `OPEN_PIN …` 是**未接线**的提示；只要用户没要求接线，属正常，交付时说明「引脚待接」。别擅自 wire 改电路。
3. 让用户看见：`bspice app view-focus --ids L1` + `bspice app select --ids L1`；`screenshot -o ...png` 自查：符号对、标签显示正确 MPN。
4. `get-circuit` 核对实例参数：`p.l`、`p.dcr`、`p.k`、`p.irated`、`p.model`；`partDefs` 的 `z100` 等“仅保存”字段在。
5. 保存：用户要求才 `bspice app save-circuit [path]`；未保存的 untitled 电路不要乱存成别人的文件。

### 6. 交付前：子 agent 独立终检（**必须**）

1. **不要自己说“检查过了”就交**。用 `subagent` 起一个独立复核（用 `subagent`，不要 `subagent_fork`），提示词用 `references/subagent-check-template.md`，填好：MPN、数据手册 PDF 绝对路径、`.bspart` 路径、`get-circuit` 快照路径、以及你要的判定输出格式。
2. 提示词要求它：**自己渲染手册页面看图**、逐字段对（值 / min-typ-max 列 / 单位 / 型号 / 封装引脚 / 空项是否真缺 / 图读是否标注 / `bspice parts validate` / 放置实例的 `p`）；只读不改文件。
3. 等它回：`PASS` 才可交付。有 `FAIL` / 疑点 → 按它的证据改（改 bspart → `create-part --replace` → 校 validate → 重新 copy）→ 用 `send_message` 让**同一个子 agent** 复核到你拿回 PASS。
4. 交付里写上子 agent 的结论（PASS 或未通过的问题），以及它指出的空项。

### 7. 交付给用户

一段话说清：放好的位号/位置（截图）、元件文件路径（4 处）、逐字段来源（页码）、**空项清单 + 原因 + 默认值影响**、validate 结果、子 agent 的终检结论。对方若问“为什么空着”，直接引用清单，不要等被问。

## 容易出错的地方

- **只看文字抽取**：表格会错位/散列，曲线图会不见。必须渲染页面用眼睛看；「手册没有」这句话只能在看过页面后说。
- **列串了**：Max 值填到典型、Typ 当最大；「仅保存」字段（`z100`、`t_op`）不参与仿真但仍要填对。
- **单位没换**：Ω/ mΩ、F/ pF、H/ mH、A2s。R_cold=11mΩ 要写 `0.011`，C=360pF 要写 `3.6e-10`。
- **版本冲突**：旧网页和最新 PDF 数字不同（JFC2410 的 18→11 mΩ、67.245→75.245）→ 用最新 PDF 并报告差异。
- **空项不报 / 拿估值当手册值**：这是用户明确发过火的点。空项必须列原因+默认值；估算/图读必须标注。
- **`--replace` 之后不复核**：会不知道 partDefs 更新了没有、实例参数是否还完整。
- **擅自 wire / 保存**：用户只说“放置”就只放置；`OPEN_PIN` 是正常提示。
- **PowerShell 抓 CLI 输出**：`bspice app get-circuit` 的输出直接捕获会丢/乱码 → 用 `cmd /c "bspice.exe app get-circuit > out.json 2> err.txt"`，再用 Python 读 UTF-8；控制台中文 print 可能 UnicodeEncodeError → 写 UTF-8 文件再用 read 看。读文件用 `Get-Content -Encoding UTF8`。
- **CUA 超时反复重试**：`cua.getApp` 报 `APP_ACCESS_TIMED_OUT` 后不要重试，走 `bspice app`。
- **改到用户刚动过的布局**：位置/缩放变了（用户拖过元件）不要还原；只读现状。
- **模型默认值不是手册值**：如 MOV 的 `alpha`/`r_bulk`、保险丝的 `r_hot`/`t_arc`、cmc 的 `k`。要改必须写依据（例如把 MOV 的 alpha 按钳位点 925V@50A 反推 ≈21.6）并标「推导/图读」。
- **元件库查重**：`parts-list`（用户 .bspart）和 `list-parts`（模型库）是两条命令，别弄反；`parts-list --query` 用来找人建过的元件。

## 怎样算办成

- `.bspart` 在 `%APPDATA%\BetterSPICE\parts\` 与 `D:\BetterSPICE\parts\library\`（+工作区副本）；`bspice parts validate` 0 error / 0 warning。
- `bspice app parts-list --query <MPN>` 能看到；`get-circuit` 的 `doc.partDefs` 有完整字段；若已放置，`doc.parts` 有实例且 `p` 对、标签与符号对（截图作证）。
- **子 agent 终检回 PASS**（逐字段表有页码依据；空项清单已列；没有未解决的 FAIL）。
- 最终答复含：文件位置、字段来源、**空项 + 原因 + 默认值影响**、validate 与子 agent 结论。

## 什么时候停下交给用户

- 手册前后版本/多来源数字打架，或关键数值（如 L、DCR）手册查不到：先问。
- 字段没把握该放 min/typ/max 哪列、或不清楚一个估计值是否该填：问。
- 没有对应的 kind/模板，或必须自定义符号（`create-part` 要 `--justify`）：说明后问。
- 用户只让“放置”却要求接到电路某个点：接线方案先确认。
- 子 agent 复核有无法修的 FAIL：如实报告，不交付为“已完成”。
- 要覆盖用户已有的元件/文件、或保存/改名/删除：先问。
