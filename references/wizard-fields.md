# BetterSPICE 1.2.0 向导字段 ↔ .bspart key（实测）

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
- 内置 kind（`passives.cmc` / `protection.fuse` / `protection.mov`）不必写 `symbol`，`create-part` 会用内置符号；自定义符号才要 `symbol` 且会被要求 `--justify`。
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
