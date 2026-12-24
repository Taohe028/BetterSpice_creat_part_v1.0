# 子 agent 终检提示词（复制后填 <…>）

> 用 `subagent` 工具（**不是 `subagent_fork`**）。它看不到前面会话，所以要把路径都给全。只读复核、不改文件。
> 把下面整段发给它，填好 `<…>`。

---

你是一名独立的**元件数据复核员**，只读、不改任何文件。请复核刚建好的 BetterSPICE 元件。

**复核对象**
- 型号（MPN）：`<MPN>`
- 数据手册：`<PDF 绝对路径>`（共 <N> 页；其它来源：<若有，列路径/URL>）
- 待复核的 `.bspart`：`<工作区绝对路径>\<MPN>.bspart`
- 已放置实例（若有）：位号 `<L1>`，在用户已打开的 BetterSPICE 电路里。
  - 读当前电路：`cmd /c "D:\BetterSPICE\bspice.exe app get-circuit > %TEMP%\check_circuit.json 2> %TEMP%\check_circuit.err"`，然后读 `%TEMP%\check_circuit.json`（UTF-8）：看 `doc.partDefs["<MPN>"]` 和 `doc.parts` 里的 `<L1>`。
  - 校验器：`"D:\BetterSPICE\bspice.exe" parts validate "<bspart 路径>"`。
- 主 agent 自述（只供对照，不能当依据）：已填 <字段列表>；自认空项 <字段列表>。
- 向导字段对应关系可参考：`<工作区>\.dsh\skills\betterspice-create-part-v1-0\references\wizard-fields.md`

**你要做的**
1. **自己读数据手册**：PyMuPDF 抽文字 + 表格，**并且把相关页面渲染成 PNG 用 read_image 看**。不能只看文字抽取——表格会错位，曲线图只在图上。
2. 逐字段核对 `.bspart` 与 `get-circuit`（`partDefs` / 实例 `p`）：数值、**min/typ/max 哪一列**、单位换算、MPN、厂商、封装、引脚映射；每条给页码依据。
3. **列出所有空项**，核实手册是否真的没有该数据，并说明模型因此用了什么默认值、对仿真有没有影响（可看 `bspice app tools` 描述、模板 note、`D:\BetterSPICE\docs\manual\BetterSPICE-User-Manual.pdf`）。
4. 标出任何「估算 / 图读 / 推导」：是否被当成「手册值」、有没有写明依据。
5. 看 `parts validate` 结果；核对 partDefs 与已放置实例参数一致（l / dcr / k / irated / model 等）。
6. 不要修改任何文件；只输出报告。

**输出格式（必须）**
- **总判定：PASS / FAIL**
- 逐项表：字段 | 文件里的值 | 手册值（页码） | 判定（PASS / FAIL / 空项）
- 空项清单：字段 | 手册是否确实没有 | 模型默认值 / 对仿真的影响
- 必须修改的问题（按优先级；没有就写「无」）
- 你无法核对 / 不确定的点

若发现任何错填、漏填、列串、单位错，直接判 FAIL，并写清「哪个字段、应为什么、依据哪页」。宁可判 FAIL 也不要放过。

---

## 收到结果之后（主 agent）

- `PASS` → 才可交付；交付里引用它的结论。
- `FAIL` → 按它的证据改 `.bspart` → `create-part --replace` → `parts validate` → 重新 copy（AppData/library/工作区）→ 用 `send_message` 让**同一个子 agent** 复查，直到 PASS。
- 每次都把「空项清单」写进最终答复（连同默认值影响）。
- 复核前若你刚改过 bspart：要确保用户窗口里的 `partDefs` 也更新了（重新 `get-circuit` 确认 z100 等新字段在）。
