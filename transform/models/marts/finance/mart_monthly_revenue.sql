with monthly as (

    select
        cast(date_trunc('month', order_date) as date) as month,
        count(*) filter (where is_completed) as completed_orders,
        coalesce(sum(total_paid_cents) filter (where is_completed), 0) as revenue_cents,
        coalesce(sum(total_paid) filter (where is_completed), 0) as revenue

    from {{ ref('fct_orders') }}
    group by 1

),

with_previous as (

    select
        month,
        completed_orders,
        revenue_cents,
        revenue,
        lag(revenue) over (order by month) as previous_month_revenue

    from monthly

)

select
    month,
    completed_orders,
    revenue_cents,
    revenue,
    previous_month_revenue,
    case
        when previous_month_revenue is null or previous_month_revenue = 0 then null
        else round((revenue - previous_month_revenue) / previous_month_revenue, 4)
    end as mom_growth
from with_previous
