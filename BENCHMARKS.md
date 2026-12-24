# v1.2 计时与测试记录

日期：2026-12-24（UTC 15:38–15:39）  
环境：Windows；BetterSPICE 1.2.0 `app` 模式；用户电路 `untitled 2`（14 元件 / 26 线，dirty）；源模型 `JZC-11FH 012-1H1L` 已在用户库/库副本；当前窗口由用户自行移动过 K1。

## 1. 实机一轮：已有型号直接放置（临时 K2，已清理）

命令：

```powershell
& $py tests\run_timing_test.py
```

- 在 `at (28,1)` 临时放置 **K2**；执行完整脚本链：`status` → `get-circuit` 前 → `place-part` → `view-focus` → `select` → `screenshot` → `get-circuit` 后 → 语义校验 → 清理。
- **实测：`1.442 s`**（预算 30 s，`within_budget:true`）。
- 报告：`tests/results/place_existing_20261224T153846Z.json`。

| 阶段 | 秒 |
|---|---:|
| status | 0.185 |
| get-circuit before | 0.186 |
| place-part | 0.283 |
| focus + select + screenshot | 0.584 |
| get-circuit + verify | 0.204 |
| **脚本合计** | **1.442** |

校验结果：
- `verification.ok:true`，`failures:[]`。
- K2 `type=relay`、`variant=spst_no`；`p` 与 `expected_p` 逐项相等（vcoil 12、rcoil 720、vpick 9、vdrop 1.2、t_op/t_rel 0.01、ron 0.1、imax 20、vmax 277、diode 0），`model=JZC-11FH 012-1H1L`。
- K2 pins `[[26,-2],[26,4],[30,4],[30,-2]]`；selection=`['K2']`；截图成功。
- 原 14 个元件、26 条线未变。
- **清理/恢复**：只删除临时 K2；恢复用户原视图 `center=[34.17467446032037,4.341214290394675], zoom=1.1189203693525742`、selection=[]；`doc_equal_before:true`、`view_matches_before:true`、`selection_matches_before:true`。最终仍是原来的 14 元件 / 26 线 / dirty。

> 说明：第一轮清理时发现 `view-set --center` 只接受整数网格，无法恢复用户的小数中心；改为 `app call view_set --json @restore_view.json`（可用原始浮点值）后重跑得到上面这次干净结果。`run_timing_test.py` 已固化该恢复方式。

## 2. `install` 命令实测（已有继电器，`--replace`）

- 命令：`fastpath.py install --bspart ...\JZC-11FH_012-1H1L.bspart --workspace-copy ...\JZC-11FH_012-1H1L.bspart --replace --source-level pdf --report ...`
- **实测：`0.768 s`**（预算 60 s，`within_budget:true`）：assess+validate 0.040 s / create-part 0.317 s / locate+copy 0.192 s / readback 0.214 s。
- `apply_result.applied:true`；AppData/library/workspace 三份哈希相同（`c620d6cb…dfa8060`）；`partdefs_match_appdata:true`。
- 安装前后 `get-circuit` 的整个 `doc` 对象相等（K1 的位置、p、原有元件均未变）。
- 报告：`tests/results/install_existing_20261224T153902Z.json`。

## 3. `build`：从 eeworld fixture spec 生成保险丝（不含查参/落库）

- 命令：`fastpath.py build --spec tests/fixtures/jfc0603-1500fs.spec.json --out <temp>.bspart`
- **实测：`0.077 s`**（预算 60 s）。
- 数据来源：用户截图中的 eeworld「JFC0603-1500FS规格参数」页；`source.level:search_snippet`；fixture 把 `熔断 I²t=1.2`、`分断能力=50A`、`工作温度=-55..125°C`、`额定电压 DC=32V`、`额定电流=5A`、`标称冷电阻=14mΩ→0.014Ω` 映射为保险丝字段；`110mV 标称电压降` 无对应模板字段，未硬塞。
- `validate: 0 error(s), 0 warning(s)`；`sanity.ok:true`；`risk.level:high`，flags `["high_risk_kind","source_search_snippet"]` → `requires_quick_review:true`（符合预期：保险丝属高风险/来源为摘要）。
- 本项**只测**模板→spec→构建→validate→sanity→risk；**不含** eeworld 网页搜索等待、安装、放置，也不替代高风险窄快检。

## 4. 自动测试

- `python -m unittest discover -s tests -p 'test_*.py'`：**20 项全部通过**（本机一次运行 1.018 s；纯 Python 逻辑 + 本机 BetterSPICE build/assess）。日志：`tests/results/unittest_run.txt`。
- 覆盖：`units.py` 的 mΩ/mV/ms/A²s/°C 与区间、未知单位报错；继电器 sanity 正例/单位错/列错/variant/pin/U+2212/必填/p_coil 负例；risk flags；`_copy_checked` 幂等与保护；`jfc0603-1500fs.spec.json` 构建；JZC fixture 的 validate/assess。

## 5. 本轮计时说明了什么、没说明什么

- **说明**：一旦进入脚本部分（查参之后的构建、安装、放置、回读、清理），自动化链在 **<2 秒**内完成，远低于 30 s 的快放预算；`place` 的 `p` 映射、旧元件不变、selection/view/截图检查全部通过；清理能恢复用户原状态。
- **没说明**：这轮没有测**真实新器件从零开始的 3 分钟端到端**（eeworld 搜索/模型阅读/写 spec/窄快检的耗时）。这部分取决于网络和 agent 推理，需单独在无副作用的临时环境里做一次全流程试跑；当前 fixture build 只是其中的本地片段。
- **结论**：快线的时间和正确性瓶颈已从“手工命令往返”转移到“查参/判断”。v1.2 的脚本化与计时报告已把可控部分压到秒级；是否实际 ≤180 s 仍需在下一轮全新器件实测中确认。
