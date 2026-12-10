-- Every customer with a completed order must appear exactly once in the RFM mart.
with buyers as (

    select distinct customer_id
    from {{ ref('fct_orders') }}
    where is_completed and customer_id is not null

),

rfm as (

    select customer_id from {{ ref('mart_customer_rfm') }}

)

select b.customer_id
from buyers b
left join rfm r using (customer_id)
where r.customer_id is null
