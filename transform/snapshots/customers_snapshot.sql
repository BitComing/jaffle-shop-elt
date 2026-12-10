{% snapshot customers_snapshot %}

{{
    config(
        target_schema='snapshots',
        unique_key='customer_id',
        strategy='check',
        check_cols=['first_name', 'last_name'],
        tags=['snapshot']
    )
}}

-- The classic Jaffle Shop source has no updated_at column, so we use the
-- `check` strategy. A production source should switch to `timestamp`.
select
    cast(id as bigint) as customer_id,
    trim(first_name) as first_name,
    trim(last_name) as last_name
from {{ source('jaffle_shop', 'customers') }}

{% endsnapshot %}
