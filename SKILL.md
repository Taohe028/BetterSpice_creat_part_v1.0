---
name: betterspice-create-part-v1-0
description: 在 BetterSPICE 1.2.0 里查参数、新建或放置元件（.bspart）时用，默认 ≤3 分钟。优先在 datasheet.eeworld.com.cn 查「规格参数」网页，不下载 PDF；含网页查参、继电器/共模电感/保险丝/压敏字段映射、bspice 落地与快速自检。用户说“新建元件模型 / 建个模型 / 元件向导 / 数据手册填表 / 没有这个模型 / 放一个共模电感、保险丝、继电器…”时也用。
---

# BetterSPICE 新建元件模型（v1.1 · 3 分钟快线）

> **v1.1（2026-12-24）按用户要求重写**：参数优先查 **`https://datasheet.eeworld.com.cn/` 的「规格参数」网页**，**不下载 PDF、不逐页渲染**；整轮从用户发话到最终答复 **硬上限 3 分钟**。v1.0 的“全页 PDF 渲染 + 必须独立子 agent 深检”曾耗时约 30 分钟，已从本 skill 流程移除；会超过 3 分钟的独立深检不属于本 skill。

## 3 分钟时间盒（先计时，再动手）

目标 **2:30 完成**，**3:00 硬停**。耗时主要靠：网页查参 + 一份模板 + 一次校验 + 一次放置；**不做** PDF 下载、二进制/源码考古、长篇报告、开放式终检。

| 累计时间 | 必须做完 | 达标线 |
|---|---|---|
| 0:00–0:15 | `bspice app status`、`parts-list --query <MPN>`；需要时抓一次 `get-circuit` | 已有同型号就跳 §A，直接放置 |
| 0:15–0:45 | eeworld 查参：`web_search` 的 site 查询 → 读规格参数表 | 拿到准确 MPN 的必填值 + 来源 URL；最多 2 次搜索 |
| 0:45–1:10 | 取模板 → 写 `.bspart` → `parts validate` | 0 error(s), 0 warning(s) |
| 1:10–1:25 | `create-part` → 复制 library/工作区 → 回读 `partDefs` | `applied:true`；字段进 `doc.partDefs` |
| 1:25–1:45 | `place-part` → `view-focus` → `select` → `screenshot` → 回读 `K?` | 实例在、`p` 对、截图能看到 |
| 1:45–2:20 | 固定自检清单（§6）；不合格只修一次 | 数值/列/单位/空项/实例一致 |
| 2:20–2:50 | 给最终答复（短平快） | ≥2:50 不再开新调查；3:00 前发完 |
| 异常时 | 来源缺必填/冲突/工具拒绝：**在 0:50 前换回退或停下问** | 不把一轮拖过 3 分钟；不把缺失写成 PASS |

- 每次查资料设 **≤35 秒**：30 秒拿不到关键字段就换来源或停下说明；不要把“再核实一下”变成又一轮 PDF 下载。
- 只做一次 `create-part`；不要先建档再用别的来源 `--replace`。来源先定好（见 §1）。
- 不生成 `验收报告.md`、不建大证据包、不跑 `tools.json`/源码/手册全集，除非用户明确要求；截图 + 最终答复就够。
- 本 skill 不启动独立子 agent、不等待独立复核；完成固定自检即交付。若用户另行点名要求完整复核，那是另一次任务，不纳入本 skill 的 3 分钟承诺。
- 如果确实无法在 3 分钟内得到完整结果：如实报 **已完成到哪一步、缺什么**，不要为赶时间编造或把未完成说成 PASS。

## 工具与数据源

- BetterSPICE 1.2.0（Windows）：`D:\BetterSPICE\bspice.exe`（下称 `bspice`）。用 `bspice app …` 控制已打开窗口；**不要**重试 CUA。
- 查参数：**首选 `https://datasheet.eeworld.com.cn/`**。页面直接有「概述」「规格参数」「熔断 I²t / 额定电流 / 冷电阻」等行；**不点“下载文档/下载 PDF”**。操作方法、URL 规律、WAF 处理与例子见 `references/eeworld-lookup.md`。
- 字段对照：`references/wizard-fields.md`（CMC / 保险丝 / 压敏 / **继电器**；含模型映射和已验证示例）。
- 命令与 PowerShell 坑：`references/cli-workflow.md`。
- **PDF 只是回退**：仅当 eeworld 无此型号 / 缺必填项 / 数值冲突且时间允许（或用户主动给了 PDF）才用；方法见 `references/datasheet-verification.md`。不要再“每页必须渲染”。
- `references/subagent-check-template.md` 是旧版遗留的独立复核模板，**不用于默认流程**。

## A. 已有此型号：直接放置（最快 < 30 秒）

用户说「放一个 X」而 `parts-list --query <MPN>` 已能查到准确 MPN 时：

1. `bspice app status` 确认窗口已开；`get-circuit` 看现有占位。
2. `place-part --part-ref '<MPN>' --at x,y --id K1`（MPN 有空格时用 `--part-ref`，不要用位置参数；见 cli-workflow）。
3. `view-focus --ids K1` → `select --ids K1` → `screenshot -o <工作区>\<...>_placed.png`。
4. `get-circuit` 核对 `K1` 的 `type/variant/p` 和 pins；原有元件/导线未变。
5. 交付：位号/位置/文件路径/实例 `p`/截图；未要求接线则说明 `OPEN_PIN` 属正常，不保存未要求保存的电路。
6. 不再重复查手册、不再 `create-part`、不再终检；除非用户要求“重新建”或发现现有件不匹配。

## B. 新建型号

### 0. 先看现场（≤15 秒）

1. `bspice app status` → 必须 `"mode":"app"`、`"reachable":true`；记下当前电路名/元件数。
2. `bspice app parts-list --query <MPN>` 查重：已有同型号就改走 §A（或按用户要求 `--replace`；不要重复建）。
3. 需要放置时抓一次 `get-circuit`（**用 `cmd /c` 重定向**，见 references）并看 `screenshot`；后面够用就不再反复抓。
4. 不跑 `tools.json`、不查源码/二进制；需要命令用法可看现成 references。

### 1. 快速查参数（0:15–0:45，eeworld 优先）

1. **先查 eeworld**：按 `references/eeworld-lookup.md`，用 `web_search` 搜  
   `site:datasheet.eeworld.com.cn "<MPN>" 规格参数`（必要时加 `site:datasheet.eeworld.com.cn "<MPN>"`）。
2. 只要**准确型号那一行/那一页**：记下 数值、单位、列别（Typ/Max/Min/范围）、测试条件、页面的 MPN/厂商/封装。页面标题或参数表的“型号”必须等于目标 MPN，不能拿相邻型号/同系列值。
3. eeworld 页面常有「概述」「规格参数」两处：**以具体规格参数表的行值为准**；概述用于补缺/核对，不覆盖表值。把 **eeworld URL + 行名 + 原值** 记在草稿。
4. **不下载 PDF、不渲染页面。** 若 `web_fetch` 遇 WAF/验证码：直接用 `web_search` 结果中已经出现的参数表摘要；最多重试一次，别耗在验证码上（见 eeworld 参考）。
5. eeworld 搜不到/缺必填/明显冲突：25 秒内换回退（用户给的 PDF、LCSC/厂商网页）；仍不行就停，告诉用户缺哪个字段，**不要猜**。
6. **只有网页无此参数**才写「页面无/手册无」；不要从别的型号或经验补。

### 2. 定字段

- 需要新件时，取一次模板：`bspice parts new --template <kind> -o <file>.bspart`。只取所需 kind；不要读模板以外的内部文件。
- 按 `references/wizard-fields.md` 填 `electrical.<key> = {min|typ|max, unit, note}`：**Max 放 max，Typ 放 typ，Min 放 min**；单位换 SI（mΩ→Ω：14 mΩ=0.014；pF→F；mH→H；mV→V）。
- `identity`：mpn、manufacturer、family、description；继电器还要 `identity.variant`（如 `spst_no`）。`package`：mounting、name、pins（number/name/function）。
- 只有要覆盖模型默认值才写 `model.live.p`（如 CMC 的 `k`）；不要重复抄所有派生值。
- 网页来源写进 `note` 和 `provenance`（`datasheet.url`、访问日期），**不要编造 PDF 页码**；若用 PDF 回退才写页/表。简短备注即可，别写成小作文。
- 不支持/没把握的 kind：不要造 key；停下问或只用模板已有字段。

### 3. 空项与推导（硬性）

- 来源没有的字段：**留空**，并在交付里列：字段 →「eeworld 页面无/手册无」→ 模型默认值 → 对仿真影响。
- 必填（`*`）不能空；空着会被 validate 拦。
- 派生值（例：pickup=75%×Vcoil、fuse `itrip`、MOV `alpha`）写公式并标「推导」；网页/图读/估算也标依据，绝不冒充手册原值。
- 不偷偷留空、不拿估值当手册值；每次交付主动列空项清单。

### 4. 建元件、校验、落盘（0:45–1:25）

1. 用 Python 写 UTF-8 JSON（不要用 PowerShell 默认编码写中文）。`bspice parts validate <file>.bspart` → 必须 **0 error(s), 0 warning(s)**（提示文字在 stderr，退出码 0；用 `cmd /c … >out 2>err` 抓）。
2. `bspice app create-part --bspart @<file>.bspart`；已有同名件按用户意图才加 `--replace`。应回 `"applied":true`。
3. `get-circuit` 回读 `doc.partDefs[<MPN>].electrical` 有全部字段；`parts-list --query <MPN>` 看到该 user 件。`--replace` 后必须确认原实例 `p` 和位置没丢/没被改（用户刚拖过的不纠正）。
4. 把 AppData 里的 `<slug>.bspart` 原样复制到 `D:\BetterSPICE\parts\library\` 和工作区 `<工作区>\<MPN>.bspart`（只复制一次；不等待多个校验往返）。
5. 注意 `parts-list` vs `list-parts`：`parts-list` 查用户/库内 `.bspart`；`bspice app list-parts --query` 查库列表。别把它们当 16 万内置模型搜索；模型库搜索只作参考，不影响本流程。

### 5. 放置（1:25–1:45）

1. 从 `get-circuit` 的 pins 算空位（或看截图右侧空白），选不压线/不压元件的网格 `at`。
2. `bspice app place-part --part-ref '<MPN>' --at x,y [--rot 0|90|180|270] [--id K1]`。MPN 含空格/标点时用 `--part-ref`；不要先传下划线文件名（会拒绝）。
3. `view-focus --ids K1` → `select --ids K1` → `screenshot -o <工作区>\<MPN>_placed.png`。
4. `get-circuit` 核对实例：`type`、`variant`、pins、`p`（继电器核对 `vcoil/rcoil/vpick/vdrop/t_op/t_rel/ron/imax/vmax/diode/model`）。
5. `drawingTodo` 的 `OPEN_PIN` 只表示引脚未接，用户只让放置时交付说明即可；**不要擅自 wire**。用户要求才 `save-circuit`；untitled 电路不要乱存。

### 6. 快速自检（1:45–2:20；固定清单，不扩题）

- [ ] `bspice parts validate`：**0 error / 0 warning**（三份副本的哈希一致）。
- [ ] `partDefs[MPN].electrical`：每个值 = eeworld 规格表的准确行；typ/min/max 列没串；单位已换算；不把 110 mV 当 110 V、14 mΩ 当 14 Ω。
- [ ] 型号/厂牌/家族/封装/引脚/variant 完全对（继电器 `identity.variant` 与 `package.pins` 的函数集合一致；`coil−` 用模板的 U+2212）。
- [ ] 空项清单：真的页面无；默认值/影响已写；推导已标注。
- [ ] 实例 `p` 与 electrical 绑定一致；`p.model` = MPN；放置坐标空位，不压线；截图标签正确。
- [ ] 现有元件、导线、原 partDef 没被改（新增/替换之外逐项相等）；电路未擅自保存。
- [ ] 来源 URL/行名已记录。
- 任一项 FAIL：只改必要的一项，再 `create-part --replace`（如已创建）+ 复查；还能在时间盒内就续，否则如实报未通过。

### 7. 交付（≤3:00）

用 1 屏内说清：
- **放好了什么**：位号、网格位置、截图、是否已接线/仍 `OPEN_PIN`、是否保存。
- **文件落点**：AppData、library、工作区、当前 `doc.partDefs`/实例。
- **参数来源**：eeworld 链接/表行（或回退 PDF 页）；关键值 + 公共列。
- **空项清单 + 原因 + 模型默认值影响**；推导/图读标注。
- **validate 结果**；若走了独立复核，写其结论。
- 没有额外要求时不写独立报告文件、不批量生成证据；有截图 + bspart + 回复即可。

## 容易出错的地方（快线版）

- **来源选错**：eeworld 上型号必须逐字符匹配（含空格/后缀/封装）；看中的是 `JFC0603-1500FS` 就绝不能抄成 1800FS。
- **只看网页摘要没看表**：概述可能写的是别的测试条件；具体 `规格参数` 行优先；两者冲突要报告。
- **列串了、单位没换**：Max→max、Typ→typ、Min→min；mΩ→Ω、pF→F、mH→H、mV→V、A²s→A2s。
- **空项不报/估价冒充**：空项必须列原因+默认值；推导/图读必须标注。
- **把网页无当手册无**：eeworld 没有时先快速回退；仍无才写“页面无/手册无”，并说明用户可能需自核。
- **继电器专坑**：`electrical.t_op` 是环境温度（−40/+85 °C），不是模型时间；模型 `t_op` 来自 `electrical.t_operate`（本件 10 ms Max）。`v_contact_max` 名字像电压但实际是“Maximum switching current”A；`v_contact` 是最大切换电压 V。`coil−` 是 U+2212，不是 ASCII `-`。SPST-NO 是 4 脚，`identity.variant:"spst_no"`，别套模板默认的 5 脚 SPDT。
- **PDF 回退坑**（只有回退才看）：扫描件无文字层要渲染；表格文字顺序会错乱；曲线只在图上。详见 `references/datasheet-verification.md`。
- **PowerShell 抓 CLI**：用 `cmd /c` 重定向到文件；Python `print` 中文/`−` 可能 GBK 报错，设 `PYTHONIOENCODING=utf-8`。别让工具输出处理占掉一半时间。
- **擅自 wire/save**：用户只说放置就只放置；未要保存不保存。
- **用户刚拖过布局**：只读；不恢复位置/缩放；`--replace` 只确保 p 还在，不纠正位置。
- **CUA 超时**：不重试，走 `bspice app`。
- **查重**：`parts-list`（用户/库 `.bspart`）与 `list-parts`（`bspice app list-parts --query`）分工见 cli 参考。

## 怎样算办成（快线）

- 在 **3 分钟内**完成并答复（目标 2:30；本 skill 不从默认流程起子 agent；超时先如实报阶段，不编 PASS）。
- `.bspart` 在 AppData、`D:\BetterSPICE\parts\library\` 和工作区三处一致；`parts validate` **0 error/0 warning**。
- `doc.partDefs[MPN]` 有完整字段；若已放置，`doc.parts` 有实例，`p`/pins/variant/标签和截图对；未要求接线则保持 `OPEN_PIN`。
- 交付含来源 URL/行、空项+默认值影响、validate、截图；不把未完成说成 PASS。

## 什么时候停下交给用户

- 来源 25–35 秒内找不到/被 WAF 挡住且回退也无必填值：停，说明缺哪个字段；不要猜。
- 来源之间关键数值冲突且影响选型/安全：报告冲突，按更具体的规格表填并注明；不确定先问。
- 没有 kind/模板或必须自定义符号（`create-part --justify`）；字段列别/估值没把握；用户只让放置却要接线方案；覆盖已有件/保存/改名/删除——先问（或只做已授权部分）。
- 时间盒到了仍有未修 FAIL：如实报「未完成/未 PASS」，不满足“已完成”口径。

## 独立深检（不属于本 skill 的 3 分钟快线）

- 本 skill 的正常执行不含独立子 agent 终检，也不逐页看 PDF；不要因为“务必复核”的旧习惯拖过 3 分钟。
- 若用户另行明确要求“完整独立终检 / 重新逐页查 PDF”，按另一项独立任务处理，不在本 skill 的 3 分钟承诺内；不要把它偷偷加回默认流程。
