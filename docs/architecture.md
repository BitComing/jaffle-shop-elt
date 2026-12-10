# 架构与约定

## 1. 分层职责

| 层 | Schema | 物化 | 允许做的事 | 禁止做的事 |
| --- | --- | --- | --- | --- |
| Landing | `data/landing` | CSV | 原样保存源文件 | 手工改数 |
| Raw | `raw` | 表（每次覆盖） | 加 `_loaded_at` / `_source_file` / `_ingest_run_id` | 业务清洗、类型猜测 |
| Staging | `staging` | 视图 | 重命名、类型转换、trim、状态标记 | join 多表、聚合 |
| Intermediate | `intermediate` | 视图 | 可复用聚合、口径计算 | 直接被 BI 消费 |
| Marts | `marts` | 表（`fct_orders` 增量） | 维度/事实/主题宽表、面向分析 | 读取未声明的 source |
| Snapshots | `snapshots` | 快照表 | SCD2 历史 | 参与主链路事实计算 |

`staging` 与 `intermediate` 用视图：数据量小时零存储成本，且能保证「改一行 SQL 立即生效」；`marts` 用表，保证 BI 查询稳定。

## 2. 命名

- 模型前缀表达层级与类型：`stg_` / `int_` / `dim_` / `fct_` / `mart_`。
- 主键统一叫 `<entity>_id`，金额字段统一带单位后缀：`*_cents`（整数分）或裸列名（美元 `decimal(18,2)`）。
- 布尔字段用 `is_` / `has_` 前缀。
- 每个模型必须有 `description`，关键列必须写列注释 —— 这些文字会进入 `docs/data_dictionary.md`。

## 3. 幂等与增量

- Raw：`create or replace table`，同一份 CSV 重复装载结果一致；`raw._load_audit` 记录每次 run 的行数，便于追溯。
- `fct_orders`：`delete+insert` + `unique_key=order_id`，回看最近 3 天；`--full-refresh` 可全量重建。
- Snapshot：`check` 策略（源表无 `updated_at`），字段变化时写新版本，`dbt_valid_from/to` 标记有效期。

## 4. 测试策略

1. 源层契约：唯一、非空、外键、枚举、装载时效。
2. 模型契约：主键唯一、金额非空、比率/分段合法值。
3. 跨模型对账：订单 ↔ 支付、维度 ↔ 事实、日汇总 ↔ 事实。

原则：对账测试用「聚合后比较」，避免逐行比较在增量表上误报。

## 5. 运行顺序

```
extract → dbt snapshot → dbt build → export
```

`dbt build` 自带「模型 + 测试」拓扑排序；快照单独先跑，因为快照不参与 `build` 的 DAG。

## 6. 失败处理

- 抽取失败：不写 raw，直接返回非零，避免用半份数据覆盖。
- dbt 失败：保留 `transform/target/run_results.json`，`jaffle-etl` 汇总 `success/warn/error` 数量。
- 导出失败：已在 marts 的数据不受影响，可单独重跑 `jaffle-etl export`。

## 7. 生产化路线

| 关注点 | 当前骨架 | 生产建议 |
| --- | --- | --- |
| 数仓 | 本地 DuckDB | Snowflake / BigQuery / Postgres，改 profile 即可 |
| 抽取 | 固定 commit 的 CSV | Fivetran / Airbyte / Kafka + 落地到 raw schema |
| 调度 | CLI 串行 | Dagster / Airflow / dbt Cloud Job，按层设置重试 |
| 权限 | 无 | raw 只读给 dbt role；marts 只读给 BI role |
| 监控 | 日志 + 测试 | 加 freshness / volume 告警，接入 PagerDuty |
| 成本 | 忽略 | 大表改分区 + 增量模型，marts 按需聚簇 |
