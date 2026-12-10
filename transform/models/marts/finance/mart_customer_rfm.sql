with as_of as (

    select max(order_date) as as_of_date from {{ ref('fct_orders') }}

),

orders as (

    select *
    from {{ ref('fct_orders') }}
    where is_completed and customer_id is not null

),

metrics as (

    select
        customer_id,
        date_diff('day', max(order_date), (select as_of_date from as_of)) as recency_days,
        count(*) as frequency,
        sum(total_paid) as monetary,
        sum(total_paid_cents) as monetary_cents

    from orders
    group by 1

),

scored as (

    select
        *,
        6 - ntile(5) over (order by recency_days asc) as r_score,
        ntile(5) over (order by frequency asc) as f_score,
        ntile(5) over (order by monetary asc) as m_score

    from metrics

)

select
    customer_id,
    recency_days,
    frequency,
    monetary,
    monetary_cents,
    r_score,
    f_score,
    m_score,
    r_score + f_score + m_score as rfm_total,
    case
        when r_score >= 4 and f_score >= 4 and m_score >= 4 then 'champions'
        when r_score >= 3 and f_score >= 3 then 'loyal'
        when r_score <= 2 and f_score >= 3 then 'at_risk'
        when r_score >= 4 and f_score <= 2 then 'promising'
        when r_score <= 2 and f_score <= 2 then 'hibernating'
        else 'needs_attention'
    end as rfm_segment
from scored
