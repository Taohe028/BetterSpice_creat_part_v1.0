# BetterSPICE 1.2.0 向导字段 ↔ .bspart key（实测）

> **参数来源（v1.2）**：默认先查 `https://datasheet.eeworld.com.cn/` 的「规格参数」网页（不下载 PDF），方法见 `eeworld-lookup.md`。下面的「手册」通称只要页面/PDF 任一处给出的值即可；网页来源写 URL+行名+`source.level`，不编 PDF 页码。v1.2 起可用 `scripts/units.py` 换单位，`scripts/fastpath.py build --spec ...` 按 compact spec 生成并校验 `.bspart`；不要手写所有 JSON 字段。

## .bspart 骨架

```json
{
  "bspart": "1.0",
  "kind": "passives.cmc",
  "identity": {"mpn": "...", "manufacturer": "...", "family": "...", "description": "..."},
  "package": {
    "mounting": "tht",
    "name": "PDSQAT1918 TH D24×14.5mm",
    "pins": [
      {"number": "1", "name": "A1", "function": "a1"},
      {"number": "2", "name": "B1", "function": "b1"},
      {"number": "3", "name": "A2", "function": "a2"},
      {"number": "4", "name": "B2", "function": "b2"}
    ]
  },
  "electrical": {
    "l":       {"typ": 0.01,  "unit": "H"},
    "dcr":     {"max": 0.05,  "unit": "Ohm"},
    "irated":  {"max": 5,     "unit": "A"},
    "t_op":    {"min": -40, "max": 105, "unit": "C"},
    "z100":    {"typ": 230, "unit": "Ohm", "note": "图读，典型，p.8 共模曲线"}
  },
  "model": {"live": {"p": {"k": 0.995}}},
  "provenance": {"author": "BetterSPICE Part Wizard", "tool": "BetterSPICE Part Wizard"}
}
```

- 每个 `electrical.<key>` 是一格：`{min, typ, max, unit, note}`，**哪个列有值就放哪个键**；`unit` 字符串见各表。
- `model.live.p` 只放**要覆盖模型默认值**的参数（例如 `k`）。
- 内置 kind（`passives.cmc` / `protection.fuse` / `protection.mov` / `electromech.relay` 等）不必写 `symbol`，`create-part` 会用内置符号；自定义符号才要 `symbol` 且会被要求 `--justify`。
- 可用 `bspice parts new --template <kind> -o <file>` 拿当前版本的模板与提示（note）。
- 只读/仅保存字段（向导里写「仅保存」）不进仿真，但仍要按手册填对。

---

## 共模电感 `passives.cmc`

| 向导字段（图 5「Electrical」） | bspart key | 单位 | 放哪列 | 说明 |
|---|---|---|---|---|
| Inductance per winding · L（* 必填） | `l` | H | typ | 数据手册 感值/Inductance（常 @1kHz） |
| DC resistance per line · R_DC | `dcr` | Ω | max（手册给 Max 时） | mΩ→Ω：50 mΩ = 0.05 |
| 额定电流 I_R | `irated` | A | max | |
| 漏感 L_leak | `l_leak` | H | typ | 可选；手册常没有 → 留空 |
| 共模阻抗于 100 MHz · Z_CM | `z100` | Ω | typ | 「仅保存」；常要从 CM 阻抗曲线**图读** |
| Operating temperature range · T_op | `t_op` | °C | min / max | 「仅保存」 |

**模型和验证页的参数**：电感（每绕组）`l`、直流电阻（每绕组）`dcr`、**耦合 `k`**。
- 没填 `l_leak` 时 `k` 用默认（例如 0.995 → 等效漏感 `(1−k)·L` = 50 µH for 10 mH）。
- 填了 `l_leak` 时向导提示 `k = 1 − L_leak/L`。

**引脚**：4 脚；常用 `1=A1(a1), 2=B1(b1), 3=A2(a2), 4=B2(b2)`，两绕组分别是 1–2 和 3–4（看手册底视图）。安装 `tht`（插件）或 `smd` 按实物。

**实例（PDSQAT1918-103MLB，PROD Tech，PDSQAT-series 规格书 p.8）：**
`l=10mH(typ)`, `dcr=50mΩ(max)`, `irated=5A`, `t_op=−40~105°C`, `z100≈230Ω(typ,图读)`, `l_leak` 手册无（留空→k=0.995）。
手册中另有 `精度 8mH Min`、`耐压 AC 1kV`、`IR 100MΩ Min`、`测试 1kHz/0.3V@25°C`——向导无对应字段，记录备查。

---

## 保险丝 `protection.fuse`

**电气特性页（来自图 5 / 保险丝向导）**

| 向导字段 | bspart key | 单位 | 放哪列 |
|---|---|---|---|
| 额定电流 I_N | `i_rated` | A | typ |
| 电压额定值 V_N | `v_rated` | V | max |
| 冷态电阻 R_cold | `r_cold` | **Ω** | typ（mΩ→Ω: 11 mΩ=0.011） |
| Nominal melting I²t | `i2t` | A2s | typ |
| 分断能力 I_break（仅保存） | `i_break` | A | min |
| Operating temperature range T_op（仅保存） | `t_op` | °C | min / max |

**模型参数页（「所有参数」12 项，对应 `model.live.p`）**

| 向导/参数名 | key | 单位 | 怎么取 |
|---|---|---|---|
| 额定电流 | `irated` | A | 手册 |
| 触发电流 | `itrip` | A | **推导**：见下 |
| 熔化 I²t | `i2t` | A²s | 手册 Nominal Melting I²t |
| 冷态电阻 | `r` | Ω | 手册冷阻（11 mΩ→0.011） |
| 热/冷态电阻 | `r_hot` | — | 手册没给→默认 4（模型默认） |
| 额定电压 | `vrated` | V | 手册 |
| 本体在热路径中的占比 | `k_body` | — | 快断 0（默认） |
| 本体时间常数 | `tau_body` | s | 快断 0 |
| 分断能力 | `ibreak` | A | 手册（例 50A@250V→50） |
| 燃弧时间 | `t_arc` | s | 默认 0（手册没给） |
| 开路电阻 | `roff` | Ω | 默认 1 GΩ |
| 起始已熔断 | `blown` | 0/1 | 0 |
| （断路器才有）`imag`；温控 `t_open`/`t_close` | | | 保险丝不用 |

**itrip 推法**（BetterSPICE 模型：`τ = i2t/itrip²`，`t_blow = τ·ln[ I²/(I²−itrip²) ]`，`I≤itrip` 永不熔）：
- 手册通常只给：`100% In → 4 h Min`、`200% In → 5 s Max`。
- 取 Fast 默认 `itrip = 1.9×In`（例 6 A→11.4 A）：100% 永不熔 ✓；200% 时 t=τ·ln(144/(144−11.4²))≈**1.35 s ≤5 s** ✓。
- 一般检查：`itrip > In` 且 `t(2In) ≤ 手册 200% 的最大时间`。工具默认 1.6×（特快）/1.9×（快、慢）/1.3×（断路器）。
- 注意 `r_hot`、`t_arc` 等不是手册值，属模型默认，不要写成「来自手册」。

---

## 压敏电阻 `protection.mov`

| 向导字段 | bspart key | 单位 | 放哪列 |
|---|---|---|---|
| Varistor voltage at 1 mA · V_1mA（* 必填） | `v1ma` | V | min / typ / max（手册给范围与典型） |
| Max AC voltage · V_rms | `vac_max` | V | max |
| Clamping voltage · V_C | `vc` | V | max |
| Clamping test current · I_P | `ip` | A | typ |
| 能量额定值 · W_max | `energy` | J | max |
| 电容 · C | `c` | F | typ（pF→F: 360pF=3.6e-10） |
| Operating temperature range · T_op | `t_op` | °C | min / max |

**模型参数**（「所有参数」）：`v1ma`、`e_max`、`alpha`、`c`、`r_bulk`。

- `e_max` = 能量额定值（J），例 125 J。
- `alpha`、`r_bulk` 是模型拟合参数、手册没有直接给。要「对上手冊钳位点」可反推：
  `alpha = ln(I_P / 1 mA) / ln(V_C / v1ma)`；
  例 14D561K：`ln(50000)/ln(925/560) ≈ 21.6`（若保留 `r_bulk=1Ω` 则 ≈24.2）。
  当前默认 `alpha=30, r_bulk=1Ω` 会让 50 A 钳位只有 ~800 V（手册 925 V），偏乐观。
  改它必须写明「推导，非手册」。
- 手册的 `max AC` 是 `V_rms`；`V_DC`、浪涌电流、漏电流等向导无字段时记录备查。

---

## 继电器 `electromech.relay`（device `relay`；实测模板 1.2.0）

**先选对型号/线圈档**：同一系列常有多个线圈功率档（如 D=0.45W、L=0.2W），要拿订货码对应的那一行，不能取错表。

### 字段 ↔ 模型参数 ↔ 列

| 向导字段 | bspart key | 单位 | 允许的列 | 模型参数（`p`） |
|---|---|---|---|---|
| Nominal coil voltage * | `v_coil` | V | typ | `vcoil` |
| Coil resistance * | `r_coil` | Ω | typ | `rcoil` |
| Must-operate voltage | `v_pickup` | V | max | `vpick` |
| Must-release voltage | `v_dropout` | V | min | `vdrop` |
| Operate time | `t_operate` | s | typ, max | `t_op`（**时间**） |
| Release time | `t_release` | s | typ, max | `t_rel` |
| Contact resistance | `r_contact` | Ω | max | `ron` |
| Rated contact current | `i_contact` | A | max | `imax` |
| Max switching voltage | `v_contact` | V | max | `vmax` |
| Contact bounce time | `bounce` | s | max | `bounce` |
| Built-in coil diode | `coil_diode` | 0/1 | typ | `diode` |
| Coil power | `p_coil` | W | typ | — 仅保存 |
| Maximum switching current | `v_contact_max` | A | max | — 仅保存 |
| Mechanical life | `life_mech` | 次 | min | — 仅保存 |
| Electrical life | `life_elec` | 次 | min | — 仅保存 |
| Operating temperature range | `t_op` | °C | min, max | — 仅保存（**不是模型时间**） |
| Pin count | `package.fields.pin_count` | — | typ | — |

**必须注意的命名/列位陷阱**

- `electrical.t_op`（°C，仅保存）≠ 模型 `t_op`（s，来自 `electrical.t_operate`）。`t_operate`/`t_release` 手册写 “10 ms Max” 时填 `max:0.01`、typ 留空；应用取 max 进 `p.t_op`/`p.t_rel`。不要给时间为 min 或错放 temperature。
- `v_contact_max` 的名字像“电压”，实际是 **Maximum switching current（A）**；`v_contact` 才是最大切换电压（V）。
- `i_contact` 标称“额定触点电流”，可来自 Rated Load 或 Max Switching Current；数据手册可能按电压/认证给多个值（如 18A@277VAC、20A@125VAC、Max Switching Current 20A）。单值 `imax` 没法表达联合降额：选有依据的值（常用最大切换电流/订货码值），把各电压档写进 note。不要把它和 `vmax` 的组合当成能自动降额。
- `r_coil` 的 ±10% 是容差：模板只有 typ 列，typ 写标称阻值，把 ±% 和测试温度写在 note，别硬造 min/max。
- `coil_diode`：`1` 只用于订货码/接线图明确带二极管；`0` 表示无（p.3 接线图纯线圈、订货码无二极管后缀）。注意某些厂家的 `D` 是线圈功率档（0.45W）不是二极管。
- 模型还有未列在模板里的默认参数：`roff=1 GΩ`、`lcoil=50 mH`、`lcoil_closed=1.5×lcoil`、`polar=0`、`state=0`、温度相关默认 25°C/0；数据手册没给就不填，交付时列「模型默认值」并说明影响。
- `v_pickup`/`v_dropout` 常以“% of nominal”给：`0.75×Vnom` 进 `v_pickup.max`，`0.10×Vnom` 进 `v_dropout.min`；note 标 `DERIVED`，说明是 max/min 限值。不要把它当作典型值填 typ。
- `bounce` 多数继电器手册没有 → 留空（模型默认 0 s，不模拟弹跳）；不要从别的型号或经验补。

### variant 与引脚

- `identity.variant` 取 `spdt` / `spst_no` / `spst_nc` / `dpst_no` / `dpdt` / `4pdt` / `reed`；**模板默认 5 脚 SPDT，不是所有继电器**。如 SPST-NO 要写 4 个功能脚并设 `identity.variant:"spst_no"`。
- SPST-NO 的 `package.pins` 函数集合：`coil+`, `coil−`, `com`, `no`（4 个）。`coil−` 用模板的 **U+2212 `−`**，不是 ASCII `-`。名字可按数据手册 `COIL+`/`COIL−`/`NO`/`COM`。
- 引脚号必须来自证据（手动 pin 数字/官方图/EasyEDA/封装图）；数据手册若没有数字脚号，必须注明外部证据来源，不能冒充官方明示。线圈无极性时 `+`/`-` 是约定，要注明。
- 应用由 `identity.variant` 选符号；`electrical` 的值经上表映射自动生成实例 `p`，不用手写 `model.live.p`（只有要覆盖默认值才写）。
- 可用 `bspice app place-part --part-ref '<带空格的完整MPN>'`；不要用下划线文件名冒充分件号。

### 已验证实例：JZC-11FH 012-1H1L（QLRELAY，SPST-NO）

- 订货码：`012`=DC12V，`1H`=1 Form A/一组常开，`1`=20A 规格，`L`=0.2W 线圈（不是 D=0.45W 表）；无特殊脚宽选项（标准 1.3mm）。
- 值（来自规格书 L 档 12V 行 + p.1/p.3）：`v_coil=12 V`, `r_coil=720 Ω`（±10%）; `v_pickup=9 V max`（75%×12，推导）; `v_dropout=1.2 V min`（10%×12，推导）; `t_operate=0.01 s max`, `t_release=0.01 s max`（手册只给 Max，typ 空）; `r_contact=0.1 Ω max`; `i_contact=20 A max`（Max Switching Current；note 记 18A@277/20A@125）; `v_contact=277 V max`; `bounce` 空; `coil_diode=0`; `p_coil=0.2 W`; `v_contact_max=20 A`; `life_mech=1e7`, `life_elec=1e5`; `t_op=-40..85 C`; `pin_count=4`。
- `identity.variant:"spst_no"`；EasyEDA/LCSC 引脚号：`1=coil+`、`2=coil−`、`3=no`、`4=com`（官方 p.3 无数字脚号，非极性线圈 1/2 +/− 是约定）。
- 放置回读 `p` 示例：`vcoil12,rcoil720,vpick9,vdrop1.2,t_op0.01,t_rel0.01,ron0.1,imax20,vmax277,diode0`；无 `model` 键时引擎默认 `roff=1GΩ,lcoil=50mH,lcoil_closed=75mH,polar=0,state=0`。
- 页面/手册冲突：官方网页特点曾写 16A/277VAC、20A/250VAC，PDF p.1 为 18A 277VAC、20A 125VAC；以你选定的来源表格为准并注明冲突，别静默混用。

### fastpath.py 自动检查会覆盖的继电器规则

- `identity.variant` 的 pin 函数集合必须匹配（`spst_no`: coil+/coil−/com/no；`spdt` 加 nc …）。
- `p_coil ≈ v_coil² / r_coil`（差 >50% 报错，>20% 警告）；`v_dropout < v_pickup`；pickup 不应高于 nominal；`t_operate/t_release` 0..1 s；`coil−` 必须是 U+2212；`pin_count` 与 pins 数一致。
- `v_coil`/`r_coil` 必填；`v_pickup`/`v_dropout` 的 note 含 `DERIVED` 会被识别并输出到 `risk.derived_fields`（不会自动阻止，但交付要说明）。
- `fastpath.py place` 会把实例 `p` 与 `partDefs.electrical` 按 `v_coil→vcoil, r_coil→rcoil, v_pickup→vpick, v_dropout→vdrop, t_operate→t_op, t_release→t_rel, r_contact→ron, i_contact→imax, v_contact→vmax, bounce→bounce, coil_diode→diode` 逐项比对；不一致 `verification.ok=false`。
