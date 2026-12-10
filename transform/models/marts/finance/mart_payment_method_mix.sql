with payments as (

    select
        p.payment_method,
        p.amount_cents,
        p.amount,
        o.order_date
    from {{ ref('stg_payments') }} p
    inner join {{ ref('fct_orders') }} o using (order_id)
    where o.is_completed

),

monthly as (

    select
        cast(date_trunc('month', order_date) as date) as month,
        payment_method,
        count(*) as payments,
        sum(amount_cents) as amount_cents,
        sum(amount) as amount

    from payments
    group by 1, 2

)

select
    month,
    payment_method,
    payments,
    amount_cents,
    amount,
    round(amount / sum(amount) over (partition by month), 4) as amount_share,
    cast(amount / sum(amount) over (partition by month) * 100 as decimal(9, 2)) as amount_share_pct
from monthly
