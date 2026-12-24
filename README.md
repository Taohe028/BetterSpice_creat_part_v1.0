# BetterSpice_creat_part_v1.1

**一个 DeepSeek Harness（DSH）技能：在 BetterSPICE 1.2.0 里查参数、新建或放置元件（`.bspart`）。默认 ≤3 分钟快线。**

> 版本：v1.1 · 2026-12-24
> DSH 技能名（frontmatter `name`）：`betterspice-create-part-v1-0`（目录名与技能名保持兼容；内容版本为 v1.1）

## 它改了什么（v1.1）

- **参数优先从 [`datasheet.eeworld.com.cn`](https://datasheet.eeworld.com.cn/) 的「规格参数」网页读取，不下载 PDF、不逐页渲染。** 网页直接有 额定电流、冷电阻、I²t、工作温度、封装等行；查法、URL 规律、WAF 处理和 `JFC0603-1500FS` 例子见 `references/eeworld-lookup.md`。
- **硬性 3 分钟时间盒**：目标 2:30 完成、3:00 停止。流程压缩为：查重 → eeworld 查参（≤35 秒）→ 模板填表 → 一次 validate/create → 一次放置/回读 → 固定自检清单 → 简短交付。
- **不再默认起独立子 agent 深检**：v1.0 的逐页 PDF + 独立复核可使一轮耗时 ~30 分钟；v1.1 的默认流程用固定自检清单（SKILL §6），独立复核模板仅作遗留/另行要求，不属于 3 分钟快线。
- **已有同型号直接放置**：`parts-list --query <MPN>` 查到后不再重建/重检，<30 秒。
- **补充 `electromech.relay` 完整字段表**：含 `identity.variant`、模型参数映射、列位陷阱、空项与默认值，以及已验证的 `JZC-11FH 012-1H1L` 示例。
- 仍保留 CMC / 保险丝 / 压敏电阻字段表与 PDF 回退方法（只在 eeworld 缺值/冲突时用）。

## 怎么用

对 agent 说，例如：

- “在 BetterSPICE 里放一个 JZC-11FH 012-1H1L 继电器”
- “查 JFC0603-1500FS 参数，新建保险丝模型并放进电路”
- “在 BetterSPICE 里新建这个共模电感模型，数据手册在 `D:\...\PDSQAT-series.pdf`，型号 PDSQAT1918-103MLB”
- 或直接点名技能 `/betterspice-create-part-v1-0`。

默认流程只用 eeworld 网页查参；只有 eeworld 找不到/缺必填/冲突时，才回退 LCSC/厂商网页或 PDF（见 `references/datasheet-verification.md`）。

## 前提 / 环境

- Windows 上的 **BetterSPICE 1.2.0**（默认安装在 `D:\BetterSPICE`，同目录有 `bspice.exe`），且已打开 BetterSPICE 窗口；
- 工作区技能位于 `<workspace>/.dsh/skills/betterspice-create-part-v1-0/`；
- 元件落点：`%APPDATA%\BetterSPICE\parts\`、`D:\BetterSPICE\parts\library\`、工作区副本、当前电路 `doc.partDefs`。

## 文件结构

| 文件 | 内容 |
|---|---|
| `SKILL.md` | 主流程：3 分钟时间盒 → §A 已有件直放 / §B 新建（0–7）→ 易错点 → 办成标准 → 停车条件 |
| `references/eeworld-lookup.md` | **首选**：eeworld 搜索 URL、`web_search site:` 配方、WAF 处理、规格参数抄录、JFC0603-1500FS 示例、35 秒超时 |
| `references/wizard-fields.md` | 字段 key ↔ 模型参数：CMC / 保险丝 / 压敏 / **继电器**；空项、推导、已验证示例 |
| `references/cli-workflow.md` | `bspice` 快速命令、抓 JSON 的坑、`--part-ref`、模板 kind |
| `references/datasheet-verification.md` | PDF **回退**方法（扫描件渲染、图读曲线、来源冲突、单位/列位坑） |
| `references/subagent-check-template.md` | 独立复核模板（v1.0 遗留；默认不用，不算 3 分钟快线） |

## 环境路径（本机）

- Python：`C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`
- PyMuPDF/Pillow：设 `PYTHONPATH=C:\Users\admin\Desktop\工作区\pylibs`
- BetterSPICE 手册：`D:\BetterSPICE\docs\manual\BetterSPICE-User-Manual.pdf`（仅查模型默认值时用，不用通读）

## 说明

- 本技能是操作流程/检查清单，不包含厂商受版权保护的数据手册内容；参数以用户选定来源页面为准，并要记录 URL/行名，不编造 PDF 页码。
- 目标是速度与可复核的平衡：默认 3 分钟内完成；关键在于不下载 PDF、不逐页看图、不做源码/二进制考古、不生成大报告、不默认起子 agent。来源不完整/冲突时停下来如实说明，不能为了赶时间编值。
- License：未指定（默认保留所有权利）。如需开源许可请自行添加。
