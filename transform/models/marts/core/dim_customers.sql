with customers as (

    select * from {{ ref('stg_customers') }}

),

history as (

    select * from {{ ref('int_customer_order_history') }}

),

as_of as (

    select max(order_date) as as_of_date from {{ ref('stg_orders') }}

),

joined as (

    select
        c.customer_id,
        c.first_name,
        c.last_name,
        c.full_name,
        c.loaded_at,
        h.first_order_date,
        h.most_recent_order_date,
        coalesce(h.number_of_orders, 0) as number_of_orders,
        coalesce(h.number_of_completed_orders, 0) as number_of_completed_orders,
        coalesce(h.number_of_returned_orders, 0) as number_of_returned_orders,
        coalesce(h.lifetime_value_cents, 0) as lifetime_value_cents,
        coalesce(h.lifetime_value, 0) as lifetime_value,
        case
            when h.number_of_completed_orders > 0
                then cast(h.lifetime_value / h.number_of_completed_orders as decimal(18, 2))
            else null
        end as average_order_value,
        a.as_of_date,
        date_diff('day', h.first_order_date, a.as_of_date) as customer_tenure_days,
        date_diff('day', h.most_recent_order_date, a.as_of_date) as days_since_last_order,
        case
            when h.number_of_orders is null then 'never_ordered'
            when h.number_of_orders = 1 then 'one_time'
            when h.number_of_orders < 4 then 'repeat'
            else 'loyal'
        end as customer_lifecycle_stage

    from customers c
    left join history h using (customer_id)
    cross join as_of a

)

select * from joined
