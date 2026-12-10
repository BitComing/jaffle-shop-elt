with bounds as (

    select min(order_date) as start_date, max(order_date) as end_date
    from {{ ref('fct_orders') }}

),

spine as (

    -- DuckDB: gap-free calendar so BI charts do not skip zero-revenue days.
    select cast(day as date) as order_date
    from bounds b,
    unnest(generate_series(b.start_date, b.end_date, interval 1 day)) as t(day)

),

orders as (

    select * from {{ ref('fct_orders') }}

),

daily as (

    select
        order_date,
        count(*) as orders,
        count(*) filter (where is_completed) as completed_orders,
        count(*) filter (where is_returned) as returned_orders,
        count(distinct customer_id) as active_customers,
        sum(total_paid_cents) filter (where is_completed) as revenue_cents,
        sum(total_paid) filter (where is_completed) as revenue

    from orders
    group by 1

),

first_orders as (

    select customer_id, min(order_date) as first_order_date
    from orders
    where customer_id is not null
    group by 1

),

new_customers as (

    select first_order_date as order_date, count(*) as new_customers
    from first_orders
    group by 1

),

final as (

    select
        s.order_date,
        coalesce(d.orders, 0) as orders,
        coalesce(d.completed_orders, 0) as completed_orders,
        coalesce(d.returned_orders, 0) as returned_orders,
        coalesce(d.revenue_cents, 0) as revenue_cents,
        coalesce(d.revenue, 0) as revenue,
        coalesce(d.active_customers, 0) as active_customers,
        coalesce(n.new_customers, 0) as new_customers,
        coalesce(d.active_customers, 0) - coalesce(n.new_customers, 0) as returning_customers,
        case
            when coalesce(d.completed_orders, 0) > 0
                then cast(coalesce(d.revenue_cents, 0) / 100.0 / d.completed_orders as decimal(18, 2))
            else 0
        end as average_order_value,
        sum(coalesce(d.revenue, 0)) over (
            order by s.order_date
            rows between 6 preceding and current row
        ) as revenue_7d_rolling

    from spine s
    left join daily d using (order_date)
    left join new_customers n using (order_date)

)

select * from final
