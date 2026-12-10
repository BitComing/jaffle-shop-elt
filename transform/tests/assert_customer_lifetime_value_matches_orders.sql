-- dim_customers.lifetime_value_cents must reconcile to completed fct_orders.
with dim as (

    select customer_id, lifetime_value_cents from {{ ref('dim_customers') }}

),

expected as (

    select
        customer_id,
        sum(total_paid_cents) as lifetime_value_cents
    from {{ ref('fct_orders') }}
    where is_completed
    group by 1

)

select
    d.customer_id,
    d.lifetime_value_cents as dim_value_cents,
    coalesce(e.lifetime_value_cents, 0) as expected_value_cents
from dim d
left join expected e using (customer_id)
where d.lifetime_value_cents <> coalesce(e.lifetime_value_cents, 0)
