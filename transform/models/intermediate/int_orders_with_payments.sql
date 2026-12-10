with payments as (

    select * from {{ ref('stg_payments') }}

),

aggregated as (

    select
        order_id,
        count(*) as payment_count,
        count(distinct payment_method) as distinct_payment_methods,
        sum(amount_cents) as total_paid_cents,
        cast(sum(amount_cents) / 100.0 as decimal(18, 2)) as total_paid,
        max(loaded_at) as payments_loaded_at

    from payments
    group by 1

),

methods as (

    select
        order_id,
        string_agg(payment_method, ', ' order by payment_method) as payment_methods

    from (select distinct order_id, payment_method from payments)
    group by 1

)

select
    a.order_id,
    a.payment_count,
    a.distinct_payment_methods,
    a.total_paid_cents,
    a.total_paid,
    m.payment_methods,
    a.payments_loaded_at
from aggregated a
left join methods m using (order_id)
