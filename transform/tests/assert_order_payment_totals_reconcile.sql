-- Every order total must equal the sum of its payments.
with orders as (

    select order_id, total_paid_cents from {{ ref('fct_orders') }}

),

payments as (

    select order_id, sum(amount_cents) as paid_cents
    from {{ ref('stg_payments') }}
    group by 1

)

select
    o.order_id,
    o.total_paid_cents,
    p.paid_cents
from orders o
inner join payments p using (order_id)
where o.total_paid_cents <> p.paid_cents
