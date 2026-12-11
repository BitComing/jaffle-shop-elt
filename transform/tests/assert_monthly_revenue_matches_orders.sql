-- Monthly mart revenue must reconcile to completed orders in fct_orders.
with mart as (

    select sum(revenue_cents) as revenue_cents
    from {{ ref('mart_monthly_revenue') }}

),

orders as (

    select coalesce(sum(total_paid_cents), 0) as revenue_cents
    from {{ ref('fct_orders') }}
    where is_completed

)

select mart.revenue_cents as mart_cents, orders.revenue_cents as order_cents
from mart, orders
where mart.revenue_cents <> orders.revenue_cents
