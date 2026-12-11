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

## 可选 Docker Compose

```sh
docker compose up -d --build
docker compose logs app
docker compose down
```
