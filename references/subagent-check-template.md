# 独立快检提示词（可选；仅用户明确要求或慢线）

> v1.1 默认 **不自动起子 agent**：3 分钟快线用主 agent 的固定自检清单（SKILL §6）。只有用户明确要求“独立终检/完整复核”，或数据有 unresolved 冲突并愿意等，才用本模板。  
> 用 `subagent`（**不是 `subagent_fork`**），只读不改。给它的时间盒 **60–90 秒**；不要要求逐页 PDF（除非用户明确要慢线严谨复核）。只核关键字段和实例，不写长报告。

---

你是独立的**快检复核员**，只读、不改文件。**60–90 秒内返回结论**；不够时间就直接标 `UNVERIFIED` 并说明，不要继续深挖。

**输入**
- MPN：`<MPN>`；期望厂牌：`<manufacturer>`；kind/variant：`<kind / variant>`
- 主来源：`<eeworld URL>`（规格参数表）；主 agent 抄录的准确行：`<字段=原值；...>`
- 待复核 `.bspart`：`<工作区绝对路径>\<MPN>.bspart`
- 已放置实例：`<K1>`；`get-circuit` 快照：`<绝对路径>`（或自己只读取一次）
- 字段规则：`<工作区>\.dsh\skills\betterspice-create-part-v1-0\references\wizard-fields.md`
- 主 agent 自述：已填字段 <...>；空项 <...>；推导 <...>；实例 `p` <...>（只供对照，不能当依据）

**只做这些（限时）**
1. 用 `web_search` 查 `site:datasheet.eeworld.com.cn "<MPN>" 规格参数`（最多 1–2 次）；核对准确 MPN、厂牌、字段原值和列别。**不下载 PDF、不逐页渲染**。若 WAF/搜不到，明确写“只能用主 agent 的抄录”，不要编造。
2. 对照 `.bspart` 的 `electrical` 与实例 `p`：数值、min/typ/max 列、单位换算、推导标注；型号/封装/引脚/variant；`p` 与 electrical 的映射（继电器尤其 `t_operate→t_op`、温度 `t_op` 不映射、`coil_diode→diode`）。
3. 检查空项是否真缺、默认值影响是否写明；`bspice parts validate <bspart>` 是否 0 error/0 warning；`doc.partDefs[MPN]` 与文件一致；实例存在、pins/p 对；原有元件/导线未变。
4. 只输出报告，不修改任何文件；不要调用会改窗口的工具。

**输出（短）**
- **总判定：PASS / FAIL / UNVERIFIED**
- 逐项：字段 | 文件值 | 来源值（URL/行） | PASS/FAIL/空项/推导
- 空项：字段 | 真无？ | 模型默认/影响
- 实例：pins、variant、p、validate、旧元件是否动
- 必须修改的问题（无则「无」）；不确定点

发现错填/列串/单位错/实例不一致/未标注推导 → FAIL，写清字段、应为、来源。宁可 FAIL/UNVERIFIED 也不要放过，也不要超时。

---

## 收到结果（主 agent）

- 快线：把结论写进最终答复。FAIL → 按证据只修必要字段一次；若还来得及则再复核，否则如实报未通过。
- 这是可选加速项；默认 3 分钟循环不需要启动，也不因它延迟交付。慢线严谨复核才要求修到 PASS。
