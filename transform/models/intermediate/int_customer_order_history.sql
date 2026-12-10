with orders as (

    select * from {{ ref('stg_orders') }}

),

payments as (

    select * from {{ ref('int_orders_with_payments') }}

),

enriched as (

    select
        o.order_id,
        o.customer_id,
        o.order_date,
        o.status,
        o.is_completed,
        o.is_returned,
        coalesce(p.payment_count, 0) as payment_count,
        coalesce(p.total_paid_cents, 0) as total_paid_cents,
        cast(coalesce(p.total_paid_cents, 0) / 100.0 as decimal(18, 2)) as total_paid,
        p.payment_methods

    from orders o
    left join payments p using (order_id)

),

customer_history as (

    select
        customer_id,
        min(order_date) as first_order_date,
        max(order_date) as most_recent_order_date,
        count(*) as number_of_orders,
        count(*) filter (where is_completed) as number_of_completed_orders,
        count(*) filter (where is_returned) as number_of_returned_orders,
        coalesce(sum(total_paid_cents) filter (where is_completed), 0) as lifetime_value_cents,
        cast(coalesce(sum(total_paid_cents) filter (where is_completed), 0) / 100.0 as decimal(18, 2))
            as lifetime_value

    from enriched
    where customer_id is not null
    group by 1

)

select * from customer_history
