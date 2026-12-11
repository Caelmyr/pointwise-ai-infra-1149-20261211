# 计数台、配额卡与实体印台

`specimen` 冻结滤色位置与见证条的顺序，`meters` 把运输页恢复为按实物条和罩片索引的读数，`overlap` 检查校准证据并报告源色额度。罩片读数是包含计数，`overlap/census.exact_buckets` 用 Möbius 反演还原每个恰好源色组合（含无色组）；负组合把条目标为 `inconsistent` 并阻止签发，`Analysis.reconciliation/fit_check` 对账原始计数与重建分组。`permit` 生成可搬运许可，在另一账房独立安装。

`rack` 管玻璃登记、遮片与当前余量。`press` 写成品或者未交原因，耗用、成品标识和回执同事务生效。实物源色来自本站扫码且不随后续遮光改变；实际落印为 `source & shutter`，只有与订件掩码完全相等才签出。源色额度按扫码源色扣 `spent[source]`，工位额度按实际透出色位数扣 `charge`；挂起不移动任何账。透光颜色可随一次收窄的现场遮片变化，状态持久化，新进程续印同一账房。

`shop` 让演练跨过真实文件交接点。`shop/shift.py` 固定本班双需求输入与两种值班策略（`composite-first` 为选定值班策略，`pure-first` 为对照），`Shop.run_shift/shift_compare/witness_contrast/exact_guard_demo/continuation_demo/scenario_check` 在隔离子账房里实跑对照并自校验。普通样例可用 CLI 回读来源、当前库存和原回执；`scripts/verify_scenarios.sh` 串起全部回归与 CLI 场景，`scripts/check_verify_reports.py` 对账落盘回执。HTTP 共用同一生产服务。SQLite 在首次连接时事务建表，无第三方库及运行时下载。
