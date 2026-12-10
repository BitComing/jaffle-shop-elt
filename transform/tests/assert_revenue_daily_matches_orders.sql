-- The daily revenue mart must not drift from the order fact table.
with mart as (

    select sum(revenue_cents) as revenue_cents from {{ ref('mart_revenue_daily') }}

),

orders as (

    select coalesce(sum(total_paid_cents), 0) as revenue_cents
    from {{ ref('fct_orders') }}
    where is_completed

)

select mart.revenue_cents as mart_cents, orders.revenue_cents as order_cents
from mart, orders
where mart.revenue_cents <> orders.revenue_cents
