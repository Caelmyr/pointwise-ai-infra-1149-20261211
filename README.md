# FilterFolio 叠色印台

## 本机 Python 3.11 标准库

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'
PYTHONPATH=src python3 -m filterfolio --room work/demo demo
./run --room work/fault fault-replay
./run --room work/bench bench 20
```

常规练习在两个 SQLite 账间分别跑计数页、许可、现场扫码、实际印刷及回执。同一账间重复练习会读取既有操作记录，尝试新场景请用新目录。

## 从校准台送到滤台

```sh
./run --room work/scan register examples/exhibit.json
./run --room work/scan ingest lantern examples/witness.json
./run --room work/scan analysis lantern
./run --room work/scan issue lantern 4
./run --room work/scan export lantern work/permit.json
./run --room work/press install work/permit.json
./run --room work/press mount lantern
./run --room work/press scan lantern glass-a 1
./run --room work/press scan lantern glass-ab 3
./run --room work/press print examples/pure-a.json
./run --room work/press receipt lantern amber
./run --room work/press serve --port 23400
```

`POST /scan` 接收 `exhibit, panel, source`，`POST /print` 和 `POST /shutter` 接收例子中的负载。`GET /panel/lantern/glass-a` 看现场扫码，`GET /rack/lantern` 看滤台及额度账，`GET /receipt/lantern/amber` 读第一次成品回执。更多字段见[契约](docs/SPEC.md)和[工程结构](docs/DESIGN.md)。

## 合批归约、策略对照与遮片续印复跑

罩片读数是“至少含所列颜色”的包含计数，许可需要每个**恰好源色组合**（含无色组）的整数份数；系统按布尔格 Möbius 反演归约并对账原始计数。两色对照 `[4,2,2,1] → [1,1,1,1]` 与 `[4,2,2,2] → [2,0,0,2]`，`[4,3,3,2] → [0,1,1,2]`；完整网格反出负数时点具体样条并暂停签发。实际落印色为 `source & shutter`，只有与订件 `wanted` 完全一致才签出；源色额度按扫码源色扣、工位额度按实际透出色位扣。

一键复跑（全部边界回归 + 独立目录的 CLI 端到端场景 + 回执对账）：

```sh
./scripts/verify_scenarios.sh
```

该脚本依次验证：

- `witness-contrast`：两个独立工位分别用 `[4,2,2,1]`、`[4,2,2,2]` 许可各试印一张源色 A 玻璃——前者签出纯 A，后者因恰好纯 A 份额为 0 而 `source-exhausted`。
- `shift-compare` / `shift-run composite-first|pure-first`：第一组见证 `[4,2,2,1]`、A/B/AB 各扫一张、遮片全开、整班两个工位色位额度。值班选定 **`composite-first`（展柜单次对版 AB 优先）**：签出一张 AB 复色样，两张 A/B 纯色订单 `charge-short` 留下；对照 `pure-first` 签出 A、B 两件纯色，AB 留下。两策略均真实记账并通过 `usage-check`。
- `exact-guard`：无遮挡用 AB 原片请求纯 A 被 `wrong-color` 挂起，原片与两本额度不动；换真实 A 原片以新请求签出；重送原请求号与复用已用玻璃保持原回执和防重。
- `continuation`：`[4,3,3,2]`、额度 3，先印 A；装只透 A 遮片后结束进程再开站，用先前扫入的 AB 源片请求第二件纯 A，实际落印 `3 & 1 = 1` 签出，扣 AB 源色额度与一个工位色位（终态 `charge=1, spent=[0,1,0,1]`），重送各原请求结果不变。
- 另有两条原始 `print`/`shutter` CLI 链（账房分离、每命令新进程）由 `scripts/check_verify_reports.py` 核对。

单独跑回归：

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py' -v
```

常用场景路由：

```sh
./run --room work/duty reconcile lantern
./run --room work/duty witness-contrast
./run --room work/duty shift-compare
./run --room work/duty shift-duty
./run --room work/duty shift-run pure-first
./run --room work/duty exact-guard
./run --room work/duty continuation
./run --room work/duty scenario-check
```

## 可选 Docker Compose

```sh
docker compose up -d --build
docker compose logs app
docker compose down
```
