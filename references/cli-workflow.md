# `bspice` 控制接口速查（BetterSPICE 1.2.0，Windows）

`bspice.exe` 在安装目录（本机 `D:\BetterSPICE\bspice.exe`）。窗口打开时 `bspice app …` 直接作用于用户窗口（`mode: app`）。它官方、可靠 —— **CUA 被拒/超时（APP_ACCESS_TIMED_OUT）时不要重试 CUA，改走这里**。

## 抓输出（PowerShell 的坑）

PowerShell 直接 `$x = & bspice app get-circuit` 会截断/乱码；统一用：

```powershell
cmd /c "D:\BetterSPICE\bspice.exe app get-circuit > %TEMP%\circ.json 2> %TEMP%\circ.err"
# 再用 python 读 UTF-8 JSON（别用 Get-Content 默认编码读中文）
```

`bspice app … 2>err` 里有一行 `bspice app: connected ...` 通知，属于正常。`--json` 参数只用于 `call <tool> --json …`，普通子命令用 `--选项`（`bspice app <cmd> --help` 可查）。

**快线省时**：这些命令和参数已经实测好，直接按本文调用；不需要每次跑 `tools.json`、逐条 `--help` 或读源码。唯一需要抓的是 `status`、`parts-list --query`、`get-circuit` 和模板。

## v1.2：优先用 `scripts/fastpath.py`（自动计时/校验/回读）

```powershell
$py = 'C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
$fp = '<skill>\scripts\fastpath.py'
& $py $fp place --mpn '<MPN>' --at 28,1 --id K2 --screenshot '<out.png>' --report '<timing.json>' --budget 30
& $py $fp build --spec '<spec.json>' --out '<file>.bspart' --report '<timing.json>'
& $py $fp install --bspart '<file>.bspart' --workspace-copy '<workspace>\<MPN>.bspart'
& $py $fp assess --bspart '<file>.bspart' --source-level page
```

- `place` 的 `--report` JSON 自带 `total_s`、`phases`、`within_budget`、`verification.ok/failures`；不用再逐条手工跑然后拼报告。
- 它直接传 argv，所以 MPN 含空格（`--mpn 'JZC-11FH 012-1H1L'`）不需要 shell 引号技巧；`--part-ref` 问题在脚本内部处理。
- 手工命令（下面）保留给排障/自定义步骤；不要两种方式重复做。

## 发现

```powershell
& "D:\BetterSPICE\bspice.exe" app status
# {"app":"BetterSPICE desktop","appVersion":"1.2.0","mode":"app","reachable":true,
#  "circuit":{"name":"untitled 2","parts":11,"wires":24,"dirty":true,"path":null}, ...}
& "D:\BetterSPICE\bspice.exe" app tools > tools.json        # 仅在需要新工具/schema 时（快线可跳过）
& "D:\BetterSPICE\bspice.exe" app <command> --help          # 单个命令的参数
```

常用：
- `bspice app parts-list [--query <text>] [--kind part|symbol|all] [--source user|library]`
  → 用户 `.bspart` + `<install>\parts\library`；输出 `{"docParts":[...],"location":"...\\AppData\\Roaming\\BetterSPICE\\parts","parts":[{id,file,name,type,source,...}]}`
  - `bspice app list-parts --query <text>` 查 `.bspart` 库（含新复制进 `parts\library` 的件）；`bspice list-parts` 不是子命令，别写错。`parts-list` 查用户件/库内件，`list-parts` 只列库。快线查重/放置前两者都别反复跑。
- `bspice app get-circuit` → `{mode, path, dirty, doc, selection, view}`；`doc` 有 `name, parts[], wires, labels, probes, sim, partDefs`。
  - `parts[i]`：`{id, type, pins:[[x,y],...], p:{...}}`（`p.model` 为 MPN）
  - `partDefs[<MPN>]`：完整 bspart（含 `electrical`）
- `bspice app screenshot -o out.png` → 用户当前视图 PNG（canvas）。用于自查放置效果/空位。
- `bspice app view-focus --ids L1`；`bspice app select --ids L1`。

## 建 part

```powershell
& "D:\BetterSPICE\bspice.exe" parts new --template passives.cmc -o x.bspart   # 取模板（字段提示在 note）
& "D:\BetterSPICE\bspice.exe" parts validate x.bspart                        # 必须 0 error, 0 warning
& "D:\BetterSPICE\bspice.exe" app create-part --bspart @x.bspart [--replace]  # 进 doc.partDefs + %APPDATA%\BetterSPICE\parts\
```

- 新件：回 `{"added":[],"applied":true,"mode":"app","summary":"Part <MPN> (cmc)"}`；已有件要更新就 `--replace`。
- 文件写在 `C:\Users\admin\AppData\Roaming\BetterSPICE\parts\<mpn小写>.bspart`；按用户要求再复制到 `D:\BetterSPICE\parts\library\<...>.bspart`，并在工作区留一份。
- 模板 kind：`passives.cmc`、`protection.fuse`、`protection.mov`、`electromech.relay` 等；字段表在 `wizard-fields.md`。不要为找 kind 去反编译/读二进制。
- `bspice parts list <dir> --query`、`bspice parts show <file>` 可看现成。
- `validate` 的成功文字走 stderr（`validated 1 part file(s): 0 error(s), 0 warning(s)`），退出码 0；`cmd /c "… >out 2>err"` 后读 err。

## 放置

```powershell
& "D:\BetterSPICE\bspice.exe" app place-part --part-ref 'JZC-11FH 012-1H1L' --at 28,1 --id K1
# {"added":["K1"],"applied":true,"drawingTodo":["todo OPEN_PIN: K1 pin coil+ at (26, -2) is not connected. ..."],"mode":"app","summary":"Placed JZC-11FH 012-1H1L as K1"}
& "D:\BetterSPICE\bspice.exe" app view-focus --ids K1
& "D:\BetterSPICE\bspice.exe" app select --ids K1
& "D:\BetterSPICE\bspice.exe" app screenshot -o after.png
& "D:\BetterSPICE\bspice.exe" app save-circuit [path]     # 用户要求时才存
```

- **MPN 含空格/标点时**用 `--part-ref '<完整 MPN>'`（PowerShell 直接调用 `& bspice app …` 最稳；`cmd /c` 里再嵌引号易被拆词）。不要把文件名 `<MPN>.bspart` 或下划线版当 partRef，会报 `no part …`。
- `fastpath.py place` 会自动做 `place → view-focus → select → screenshot → get-circuit` 并校验已有元件不变、p 映射、选中态和截图；失败看 `verification.failures`。`fastpath.py build` 的 `risk.requires_quick_review` 为 true 时按 SKILL §3 走窄快检。
- `at` 是网格坐标（1 格 = 20 px @ zoom 1）。从 `get-circuit` 现有 `pins` 算空位；先 screenshot 看看。
- 放置响应里的 `drawingTodo` `OPEN_PIN` 表示**引脚还没接线** —— 用户只说「放置」时属正常，交付时说明；别擅自连线。
- 回读：`get-circuit` 里 `doc.parts` 新增 `L1`（`type:"cmc"`、`p:{l,dcr,irated,k,model,...}`），`doc.partDefs[MPN]` 在。
- 替换 partDef（`create-part --replace`）后要重新 `get-circuit` 确认实例 `p` 没丢、没被挪位。用户可能自己拖过/缩放过（`view` 会变）——不要去「恢复」。
- 快线放置通常用 `--at 28,1 --id K1` 这类已有空位；若窗口已有用户移动，直接读最新 `pins`/视图，不重排。
- 保存：`save-circuit` 不带 path 会存回当前文件；`untitled*` 没 path 时不要擅自起名存盘，先问。

## 其它

- `bspice app get-diags` / `check-drawing` 可查连通性/画图检查；`bspice parts validate` 只验 bspart 结构。
- `bspice app delete --ids ...`、`set-param`、`add-wire` 等存在，但「布置元件」任务默认不用。
- 用 `bspice app status` 的 `circuit.parts` 前后对比：11 → 12 说明放置成功。
- 关于模型默认参数（itrip、alpha、r_hot…）：用户手册 PDF 在 `<install>\docs\manual\BetterSPICE-User-Manual.pdf`（727 页，PyMuPDF 搜 "Fuses and circuit breakers" 等章节）；也可以 `bspice app tools` 里的描述看。
