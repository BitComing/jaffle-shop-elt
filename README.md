# Jaffle Shop ELT 骨架

从 Jaffle Shop 原始业务数据到「可直接做业务分析」的数据集，包含提取、分层建模、数据质量测试、BI 导出与一键编排。

技术栈：Python（提取/装载/编排）+ DuckDB（本地数仓）+ dbt（转换）+ Parquet（交付给 BI）。

## 架构

```mermaid
flowchart LR
    subgraph Source["Source"]
        GH[("dbt-labs/jaffle-shop-classic<br/>pinned commit")]
    end

    subgraph Extract["Extract (Python)"]
        LZ[("data/landing<br/>*.csv")]
    end

    subgraph Warehouse["DuckDB: data/warehouse.duckdb"]
        RAW[("raw<br/>customers / orders / payments<br/>+ _load_audit")]
        STG[("staging<br/>stg_*")]
        INT[("intermediate<br/>int_*")]
        MART[("marts<br/>dim_* / fct_* / mart_*")]
        SNAP[("snapshots<br/>customers_snapshot")]
    end

    subgraph Serve["Serve"]
        PQ[("data/exports<br/>*.parquet + manifest.json")]
        DICT[["docs/data_dictionary.md"]]
    end

    GH --> LZ --> RAW
    RAW --> STG --> INT --> MART
    RAW --> SNAP
    MART --> PQ --> DICT
```

行业惯例：raw 只做落地（不改语义），staging 只做重命名/类型/清洗，intermediate 做可复用的业务聚合，marts 面向分析（维度、事实、主题宽表）。

## 目录

```
.
├─ src/etl/                     # Python：extract → load → export → orchestrate
│  ├─ extract/jaffle_shop.py    # 按 commit 下载或读取本地 CSV，校验表头/行数
│  ├─ load/warehouse.py         # 幂等写入 raw schema + 装载审计
│  ├─ load/export.py            # marts → Parquet / manifest / 数据字典
│  ├─ pipeline.py               # 步骤编排与 dbt 调用
│  └─ cli.py                    # jaffle-etl extract|transform|export|run
├─ transform/                   # dbt 项目
│  ├─ models/staging/jaffle_shop/
│  ├─ models/intermediate/
│  ├─ models/marts/{core,finance}/
│  ├─ snapshots/customers_snapshot.sql
│  ├─ tests/                    # 单模型断言 + tests/generic 自定义测试
│  ├─ macros/                   # cents_to_dollars / generate_schema_name
│  └─ profiles.yml              # DuckDB path 由 DUCKDB_PATH 注入
├─ tests/                       # pytest：提取校验、装载幂等、配置解析
├─ docs/architecture.md         # 设计说明与约定
├─ docs/adr/                    # 架构决策记录
├─ data/landing, data/exports   # 运行时生成（gitignore）
└─ .github/workflows/ci.yml     # lint + 单测 + 端到端
```

## 快速开始

```powershell
uv sync
Copy-Item .env.example .env
uv run jaffle-etl run
```

`run` 依次执行：extract → `dbt snapshot` → `dbt build`（含全部测试）→ export。

产物：

- `data/warehouse.duckdb`：`raw` / `staging` / `intermediate` / `marts` / `snapshots` 五个 schema
- `data/exports/*.parquet` + `manifest.json`（行数、列类型、git commit、生成时间）
- `docs/data_dictionary.md`：由 dbt manifest + 仓库元数据自动生成

## 每日命令

```powershell
uv run jaffle-etl extract                  # 只做落地 + 原始层装载
uv run jaffle-etl extract --source-dir .\seeds   # 改用本地 CSV（离线）
uv run jaffle-etl transform --select "path:models/marts"   # 只重建 marts
uv run jaffle-etl transform --full-refresh       # 全量重算增量表
uv run jaffle-etl export                   # 只重新导出 Parquet
uv run jaffle-etl run --skip-extract       # 复用已落地数据跑全链路
uv run pytest                              # 单测
uv run ruff check .                        # Python lint
```

直接使用 dbt（需在仓库根目录执行，保证 `DUCKDB_PATH` 相对路径正确）：

```powershell
uv run dbt build --project-dir transform --profiles-dir transform
uv run dbt docs generate --project-dir transform --profiles-dir transform
uv run dbt docs serve --project-dir transform --profiles-dir transform
uv run dbt source freshness --project-dir transform --profiles-dir transform
```

## 模型清单

| 层 | 模型 | 粒度 | 说明 |
| --- | --- | --- | --- |
| staging | `stg_customers` | 客户 | 去空格、拼 `full_name` |
| staging | `stg_orders` | 订单 | 类型规范、`is_completed` / `is_returned` |
| staging | `stg_payments` | 支付 | 分 → 美元（`decimal(18,2)`） |
| intermediate | `int_orders_with_payments` | 订单 | 支付笔数、支付方式列表、实收金额 |
| intermediate | `int_customer_order_history` | 客户 | 首单/末单、订单数、LTV |
| marts | `dim_customers` | 客户 | 含未下单客户、生命周期阶段、账龄 |
| marts | `fct_orders` | 订单 | 增量表，3 天回看窗口，含支付汇总 |
| marts | `mart_revenue_daily` | 日 | 无缺口日期轴、新客/复购、7 日滚动收入 |
| marts | `mart_customer_rfm` | 客户 | RFM 五分位打分 + 营销分层 |
| marts | `mart_payment_method_mix` | 月 × 支付方式 | 支付方式金额占比 |
| marts | `mart_monthly_revenue` | 月 | 完成收入 + 环比增长 |

## 业务口径

- 收入（revenue）只统计 `status = 'completed'` 的订单实收金额，单位为美元。
- 源数据金额以「分」存储，staging 统一转成 `decimal(18,2)` 美元，避免浮点误差。
- `dim_customers.as_of_date` 取数据集内最新订单日，保证历史数据可复现（不随运行日期漂移）。
- RFM 只基于已完成订单；`r_score` 越近越高，`f_score` / `m_score` 越高越好。
- `fct_orders` 增量策略为 `delete+insert`，并回看 3 天，覆盖迟到支付。

## 数据质量

- 源层：主键唯一/非空、外键关系、状态与支付方式枚举、`_loaded_at` 时效（`dbt source freshness`）。
- 中间层与 marts：主键唯一、金额非空非负、自定义 `positive_value` / `non_negative_value` 测试。
- 对账测试：订单金额 = 支付合计；`dim_customers` LTV = 完成订单合计；日收入总和 = 订单事实合计。
- 任一步失败，`jaffle-etl run` 以非零退出码结束，并在 `logs/pipeline_*.log` 留痕。

## 扩展建议

- 新增数据源：在 `src/etl/extract/` 加抽取器，在 `warehouse.py` 注册 `COLUMN_TYPES`，再在 `_sources.yml` 声明 source。
- 接生产数仓：替换 `transform/profiles.yml` 的 adapter（Snowflake/BigQuery/Postgres），`raw` 层改由 Fivetran/Airbyte 等工具落地；模型与测试基本无需改动，注意 `mart_revenue_daily` 的日期轴函数需换成 `dbt_utils.date_spine`。
- 调度：当前编排是单机 CLI；生产可把 `jaffle-etl run` 注册为 Dagster/Airflow 的一个 job（或用 dbt Cloud job）。
- 增量表上线前建议同时监控 `fct_orders` 与源表的行数差异，避免回看窗口漏数据。

更多设计取舍见 `docs/architecture.md` 与 `docs/adr/0001-duckdb-local-warehouse.md`。
