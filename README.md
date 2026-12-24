# BetterSpice_create_part_v1_0

**一个 DeepSeek Harness（DSH）技能：在 BetterSPICE 1.2.0 里按数据手册新建元件模型（`.bspart`）并放进电路。**

> 版本：v1.0 · 2026-12-24
> DSH 技能名（frontmatter `name`）：`betterspice-create-part-v1-0`
> （DSH 要求技能名只能用小写字母、数字、连字符，所以技能名用 kebab-case；仓库名/版本名保留 `BetterSpice_creat_part_v1.0` 写法。）

---

## 它是干什么的

BetterSPICE 自带 16 万个模型，但经常遇到库里没有的新型号。这个技能把“从一份 PDF 数据手册 → 建一个 `.bspart` 元件 → 在已打开的 BetterSPICE 窗口里放置 → 交付前复核”的整套流程固定下来，包含：

- **数据手册怎么读**：PyMuPDF 文字 + 表格 + **必须逐页渲染看图**（表格会错位、阻抗曲线等只在图上）；
- **向导字段 ↔ `.bspart` key 的对照**：共模电感 `passives.cmc`、保险丝 `protection.fuse`、压敏电阻 `protection.mov`，含 min/typ/max 列位、单位换算、模型默认值与推导（保险丝 `itrip`、压敏 `alpha` 等）；
- **`bspice app` 控制接口**：`status / get-circuit / parts-list / create-part / place-part / view-focus / screenshot / save-circuit` 的用法与 PowerShell 抓 JSON 的坑；
- **空项与估值规则**：手册没有的必须留空并**主动报告**「空项 + 原因 + 模型默认值影响」；图读/推导必须标注；
- **交付前必须的子 agent 独立终检**：用 `subagent` 复核逐字段（值/列/单位/页码）、空项、`parts validate`、放置实例参数；只有 PASS 才能交付，FAIL 就改完再复核。

## 安装

把本仓库放到 DSH 会话工作区的技能目录，目录名用技能名 `betterspice-create-part-v1-0`：

```
<workspace>/.dsh/skills/betterspice-create-part-v1-0/
    SKILL.md
    references/
        wizard-fields.md
        cli-workflow.md
        datasheet-verification.md
        subagent-check-template.md
```

（也可以 `git clone` 到该位置后把目录改名为 `betterspice-create-part-v1-0`。）
放好后，技能会出现在 DSH 的技能清单里（`/betterspice-create-part-v1-0`）。

## 怎么用

对 agent 说，例如：

- “在 BetterSPICE 里新建这个共模电感模型并放到电路里，数据手册在 `D:\...\PDSQAT-series.pdf`，型号 PDSQAT1918-103MLB”
- “按这份数据手册填元件向导，建好 `.bspart` 并验证。”
- 或直接点名技能 `/betterspice-create-part-v1-0`。

## 前提 / 环境

- Windows 上的 **BetterSPICE 1.2.0**（默认安装在 `D:\BetterSPICE`，同目录有 `bspice.exe`），且**已打开 BetterSPICE 窗口**（控制接口 `bspice app …` 才能驱动当前窗口）；
- 一台能跑 Python + PyMuPDF 的环境（`pymupdf`，可用工作区 `pylibs/`）；
- 元件落点：`%APPDATA%\BetterSPICE\parts\`、`D:\BetterSPICE\parts\library\`、工作区副本、当前电路 `doc.partDefs`。

## 文件结构

| 文件 | 内容 |
|---|---|
| `SKILL.md` | 主流程：入口 → 步骤 0–7 → 容易出错的地方 → 怎样算办成 → 什么时候停下交给用户 |
| `references/wizard-fields.md` | 三种 kind 的字段 key 对照表、单位、模型参数默认与推导 |
| `references/cli-workflow.md` | `bspice` 控制接口速查与 PowerShell 抓输出的坑 |
| `references/datasheet-verification.md` | 数据手册读法（渲染看图、图读曲线、版本冲突）与踩过的坑 |
| `references/subagent-check-template.md` | 交付前子 agent 终检的提示词模板 + PASS/FAIL 处理 |

## 说明

- 本技能是 **操作流程/检查清单**，不包含任何厂商的受版权保护的数据手册内容；数据手册由使用者自行提供。
- `bspice app` 是 BetterSPICE 自带 CLI 的官方控制接口；`cua` 访问被拒/超时时不要重试，改走它。
- 这个 v1.0 由一次真实建模会话总结而来（JFC2410-1600FS 保险丝、14D561K 压敏电阻、PDSQAT1918-103MLB 共模电感 → BetterSPICE 1.2.0 元件）。

## License

未指定（默认保留所有权利）。如需开源许可请自行添加。
