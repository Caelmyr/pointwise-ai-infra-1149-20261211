# 罩片计数、源片色和实际落印

- `filters` 数组的顺序决定色位，首个颜色的编号位为最低位。组合掩码 `0` 对应没有要求任何颜色的计数罩片，读数覆盖原条全部样片。`3` 代表同时要求头两个颜色。
- 校准页含 `page, readings`，单行由 `strip, mask, rev, visible, total` 表示。未遮挡的同一物理条同一罩片使用最高修订。最高修订的重复读数只贡献一次，冲突格等待补证。
- 罩片读数是**包含计数**：`r[m]` 表示至少含掩码 `m` 所列颜色的样本数，满足 `r[m] = Σ_{i⊇m} x[i]`；许可需要每个**恰好源色组合**的完整整数份数 `x[i]`，包括无色组 `x[0]`。归约用布尔格 Möbius 反演 `x[m] = Σ_{i⊇m} (-1)^{|i|-|m|} r[i]`（实现见 `filterfolio.overlap.census.exact_buckets`），再逐条对账 `rebuilt[m] = Σ_{i⊇m} x[i]` 与原始读数。两色对照（空、A、B、AB 顺序）：
  - `[4,2,2,1] → [1,1,1,1]`；
  - `[4,2,2,2] → [2,0,0,2]`（纯 A、纯 B 均为 0，A/B 读数全部来自 AB）；
  - `[4,3,3,2] → [0,1,1,2]`。
- 换序、拆页、重送等价证据必须得到同一 `evidence` 指纹与同一许可。缺格（`missing`）、遮挡（`visible:false` 不入读数）与最高修订冲突（`conflict`）的条目标记 `pending`，不得签发。完整网格反演出负整数时条目标记 `inconsistent` 并在 `contradictions` 中点名具体掩码；`Permits.issue` 经 `inventory` 抛出含样条名的 `Hold` 暂停签发，且该矛盾不能被其他就绪条的库存抵消。
- 便携许可绑定原工单及颜色位置，一个证据指纹、每种**扫码源色组合**的原片数量 `source_stock`、总透光工位额度 `charge`。现有许可不可静默替换，口袋文件可跨账房安装；卡片字段经 SHA-256 指纹自校验，篡改即拒装。
- `scan` 取得玻璃的独立可读源色（`panels.origin`）。同一面板重复扫码源色必须一致；玻璃后来被遮片改变透出颜色时，源色归属保持原扫码值。装台只取一次开班许可（`racks` 行幂等）。首件完成后允许一次收窄透光路径：新遮片必须是现遮片的严格子掩码（不得重开已闭色位、不得与现遮片相同），`step` 记录换片次数，状态落 SQLite，结束进程重开站后继续有效。
- `print` 接收 `exhibit, ref, panel, wanted`，`shutter` 接收 `exhibit, ref, passes`。实际落印色恒为 `output = source & shutter`；签出条件是 `output == wanted` **完全一致**（包含关系不算：无遮挡时 AB 原片请求纯 A 判 `wrong-color`）。
- 一笔真实印出同事务完成：面板标 `used=ref`、源色额度按**扫码源色掩码** `spent[source] += 1`（源片用一次，超额为 `source-exhausted`）、工位额度按实际透出色位数 `charge -= output.bit_count()`（不足为 `charge-short`），并写入回执。颜色不符或任一额度不足只写业务挂起回执，不扣额度、不标已印、不保存 rack 变化。
- 请求号 `(exhibit, ref)` 全局唯一且跨动作防重：重送原请求号返回原回执（动作与规范化请求体都必须一致，否则报 `different operation`）；已用玻璃换用新请求号返回 `already-used` 并带原回执号。业务挂起后允许用另一个请求号重新操作。
- HTTP（`filterfolio.http`）与 CLI（`filterfolio.__main__`）共用同一 `Station`/`Rack`/`Permits` 服务与 SQLite；`POST /print`、`POST /shutter`、`POST /scan` 的负载即例子文件，`GET /rack/<exhibit>`、`GET /panel/<exhibit>/<panel>`、`GET /receipt/<exhibit>/<ref>` 可对账。
- 值班策略工作流在 `filterfolio.shop.shift` 与 `Shop.run_shift/shift_compare`：固定输入第一组见证 `[4,2,2,1]`（归约 `[1,1,1,1]`）、扫 A/B/AB 各一张、遮片全开、`charge=2`。`composite-first`（选定值班策略，展柜单张对版 AB 先兑现，耗 2 色位）签出 `showcase-ab`，`frame-a/frame-b` 留 `charge-short`；`pure-first`（短色位优先）签出 `frame-a/frame-b`，`showcase-ab` 留 `charge-short`。复色样是一张不可拆分实物，分印不能替代；两个纯色件也不能从复色成品拆分。
- 复跑入口：`./scripts/verify_scenarios.sh`（先跑 `tests/test_*.py`，再经 CLI 实跑 `witness-contrast`、`shift-compare/shift-run`、`exact-guard`、`continuation`、`scenario-check` 及两条原始 `print/shutter` 链，最后由 `scripts/check_verify_reports.py` 对账落盘回执）。
