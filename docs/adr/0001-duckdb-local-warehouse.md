# ADR 0001：本地数仓选用 DuckDB

- 状态：已接受
- 日期：2026-12-10

## 背景

需要一个开箱即用、零运维的 ETL 骨架，让同事在 Windows/macOS 上 `uv sync` 后即可跑通「提取 → dbt → 交付」全流程，同时不把技术选型锁死。

## 决策

用 DuckDB 单文件作为本地数仓（`data/warehouse.duckdb`），通过 `dbt-duckdb` 适配器接入 dbt。

## 理由

- 无服务、无账号、无网络依赖，单文件即数据库，便于复现与分享。
- 列存 + 向量化执行，百万级数据在笔记本上秒级完成。
- dbt 支持完善（表/视图/增量/快照/测试），SQL 与 Snowflake/BigQuery 高度接近。
- 可直接 `COPY ... TO parquet`，天然适合向 BI 交付。

## 代价与缓解

- 单写者：Python 装载与 dbt 必须串行 —— 编排层已按顺序执行，且每步结束即关闭连接。
- 方言差异：日期轴用了 DuckDB 的 `generate_series`，迁移时替换为 `dbt_utils.date_spine`。
- 不适合多人并发写：生产环境切到云数仓，本骨架仅作为开发与 CI 环境。

## 备选方案

- Postgres（Docker）：更接近生产，但需要容器与连接配置，增加上手成本。
- SQLite：SQL 能力弱，缺窗口/半结构化支持。
- 直接上 Snowflake：最贴近生产，但引入账号、费用与网络依赖，不适合作为骨架默认值。
