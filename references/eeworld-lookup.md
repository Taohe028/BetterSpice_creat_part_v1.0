# eeworld 网页查参（首选；不下载 PDF）

用户指定（2026-12-24）：**以后优先在 `https://datasheet.eeworld.com.cn/` 搜元器件参数；网页上就有参数，不下载 PDF。**  
目标：**≤35 秒**拿到准确 MPN 的必填参数，然后直接进 `wizard-fields.md` 填表。

## 0. 先定 source level（v1.2 必填，别把摘要写成页面）

`fastpath.py build/assess` 会读取 spec 的 `source.level`，决定风险分级：

| level | 含义 |
|---|---|
| `page` | **真的打开了 eeworld 详情页**，看到了「规格参数」表（浏览器/真实页面） |
| `search_snippet` | 只拿到搜索结果摘要/缓存里的参数表，没真正打开页面 |
| `pdf` | 回退看了用户给的/下载的 PDF 页 |
| `manual` | 用户口述/手填提供的参数 |
| `unknown` | 来源不明 |

高风险器件（熔断器、MOV、TVS、继电器等）或来源为 `search_snippet`/`unknown` 会触发 `requires_quick_review=true`。不要为了降低风险把摘要硬写成 `page`。若需要升级为 `page`：用浏览器打开搜索结果里的 eeworld 详情页看「规格参数」；或者关键安全值再用第二种来源核一次并记录差异。

## 1. 最快查询配方

用 `web_search`（比抓站更快：搜索摘要经常已经把「规格参数」表带出来，还能绕开站内 WAF）：

```text
site:datasheet.eeworld.com.cn "<MPN>" 规格参数
site:datasheet.eeworld.com.cn "<MPN>"
```

- 型号含空格、连字符、后缀：**加引号精确搜**。两轮还不够就改用系列名/厂牌搜，再在结果里筛准确 MPN。
- 结果标题/URL 指向 `datasheet.eeworld.com.cn/new_part/<MPN>,<厂商>,<id>.html` 或 `/view/<id>.html` 的，就是详情页；点开 `web_fetch` 读表。
- 结果只有分类/搜索页时，先看摘要里列出的 **概述**；不够的行再考虑 `web_fetch` 详情页或回退，别在站内反复翻页。
- 站内搜索地址（浏览器/能直连时）：`https://datasheet.eeworld.com.cn/so,<关键词>,_,1.html`（逗号分隔）。  
  首页：`https://datasheet.eeworld.com.cn/`。
- **WAF/验证码**：`web_fetch` 直连可能返回 `403 Security Verification`；不重试超过一次，不折腾验证码。直接用搜索摘要里的数据（`source.level:"search_snippet"`），或换回退来源；别把 35 秒全花在等页面上。若用户已经用浏览器打开该页，可直接请其确认/读取表格；拿到的页面级数据才标 `page`。

## 2. 从页面抄什么

典型详情页（用户截图 `JFC0603-1500FS` 即此结构）：

- 标题：`JFC0603-1500FS`；面包屑：`Datasheet > 器件分类 > …`；
- **产品描述 / 概述**：一句话参数汇总；
- **规格参数** 表，两列：`参数名称 | 属性值`；
- 下面可能还有 `文档预览`、`下载文档`、`下载PDF`——**不要点下载**，本流程不读 PDF。

逐项规则：

1. **先确认型号**：页面标题/参数行 MPN 与用户请求逐字符一致；不能拿相邻行（如 `JFC0603-1800FS` 不是 `JFC0603-1500FS`）。
2. 从 `规格参数` 表逐行抄：**参数名 + 原值 + 单位 + 条件**。例如 `工作温度 -55°C ~ 125°C`、`额定电压 DC 32V`、`标称冷电阻 14mΩ`。
3. 区分 `typ` / `max` / `min` / 范围：网页写 `标称/典型` 通常进 `typ`；写 `最大 Max` 进 `max`；写 `最小 Min` 进 `min`；范围进 `min/max`。若表只给单一数值、模板有多个列，按模板的列语义放入并在 note 写原词。
4. 单位换算成 SI：`14mΩ = 0.014 Ω`、`110mV = 0.11 V`、`1.2 A²s` 原样 `A2s`；`-55~125°C` 进 `min/max`。
5. **来源记录**：`note` 写 `eeworld 规格参数: <参数名>=<原值>`；spec 里写
   ```json
   "source": {"level": "page|search_snippet", "url": "<详情页/结果URL>", "accessed": "YYYY-MM-DD", "table": "规格参数"}
   ```
   `fastpath.py build` 会写进 `provenance.source` 和 `provenance.datasheet.url`。**不要编造 PDF 页码**；有 PDF 回退才用页码。
6. 表里没有、但模板需要的字段：先看概述/产品描述是否给了；仍无 → 留空并按「页面无 + 模型默认值影响」写。不要从相邻型号/经验补。
7. eeworld 同名系列/别家的同名料很多：核对厂牌（如 QLRELAY、集电通 JDTfuse）与型号一并匹配。

## 2.5 单位换算（用脚本，不靠心算）

```powershell
$py = 'C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py '<skill>\scripts\units.py' --json "14mΩ" "110mV" "−55°C ~ 125°C" "1.2 A²s" "10ms"
```

得到 `0.014 Ohm`、`0.11 V`、`-55..125 C`、`1.2 A2s`、`0.01 s`。遇到 `about / 约 / ≤` 等文字前缀时先人工取数；不要把它当普通数字硬塞。`units.py` 也会拒绝不认识单位，而不是静默丢单位。

## 3. 已核实例子：JFC0603-1500FS（用户截图）

| eeworld 参数行 | 原值 | 对应向导字段 | 写入值 / 说明 |
|---|---|---|---|
| 熔断 I²t | 1.2 | `protection.fuse` → `i2t` | typ 1.2 A2s |
| 分断能力 | 50A | `i_break` | min 50 A（仅保存） |
| 工作温度 | -55°C ~ 125°C | `t_op` | min -55, max 125 C |
| 额定电压 DC | 32V | `v_rated` | max 32 V（note 注明 DC） |
| 额定电流 | 5A | `i_rated` | typ 5 A |
| 标称冷电阻 | 14mΩ | `r_cold` | typ **0.014 Ω** |
| 保险丝类型 | 快速熔断 | `identity.variant`/选型 | `fast`（快断） |
| 标称电压降 | 110mV | 向导无对应字段 | 记 note/备查；**不要**误塞进 `v_rated` 或 `r_cold` |
| 产品 | 贴片式保险丝 | package | 0603 SMD，mounting=`smd`（封装名从页面/料号确认） |

> 这个例子说明：网页可直接替代 PDF 查参数；`概述` 只有汇总（如没有列出 `额定电压 DC/工作温度` 等全部行）时，详情页的 `规格参数` 表更完整。

## 4. 找不到 / 不完整时（不超过 35 秒）

1. 先换关键词：去掉厂牌、只搜型号主体、用系列名（如 `JFC0603`）；最多再 1 次搜索。
2. 仍缺关键必填（如 `i_rated`、`v_coil`）：换 **LCSC/厂商网页** 的 HTML 参数；或用户已给的 PDF / 官方数据手册。  
   用户明确“不用下载 PDF”时，**能网页解决就不下载**；不得把下载 PDF 当默认步骤。
3. 回退 PDF 才看 `datasheet-verification.md`；只渲染**缺值相关页**，不逐页全量，除非用户明确要求严谨核对。
4. 仍无：停下告诉用户「哪一项找不到、需要哪份资料」，不要猜或从别型号补。3 分钟时间盒优先。

## 5. 快速查参记录模板（草稿即可，不用交文件）

```text
MPN: <准确型号>      厂牌: <页面厂牌>
URL: <eeworld 详情页/搜索结果 URL>
规格参数:
  额定电流 = 5A              -> i_rated typ 5 A
  标称冷电阻 = 14mΩ          -> r_cold typ 0.014 Ω
  ...
页面无 -> <模板字段>（模型默认值/影响）
推导 -> <字段> = <公式/取值>
```
