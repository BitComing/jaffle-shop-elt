{{ config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='delete+insert',
    on_schema_change='append_new_columns'
) }}

with orders as (

    select * from {{ ref('stg_orders') }}

),

payments as (

    select * from {{ ref('int_orders_with_payments') }}

),

joined as (

    select
        o.order_id,
        o.customer_id,
        o.order_date,
        o.status,
        o.is_completed,
        o.is_returned,
        coalesce(p.payment_count, 0) as payment_count,
        coalesce(p.distinct_payment_methods, 0) as distinct_payment_methods,
        p.payment_methods,
        coalesce(p.total_paid_cents, 0) as total_paid_cents,
        cast(coalesce(p.total_paid_cents, 0) / 100.0 as decimal(18, 2)) as total_paid,
        coalesce(p.total_paid_cents, 0) > 0 as is_paid,
        o.loaded_at

    from orders o
    left join payments p using (order_id)

)

select * from joined

{% if is_incremental() %}
-- Re-scan a small trailing window so late-arriving payments are picked up.
where order_date >= (
    select coalesce(max(order_date), date '1900-01-01') from {{ this }}
) - interval 3 day
{% endif %}
