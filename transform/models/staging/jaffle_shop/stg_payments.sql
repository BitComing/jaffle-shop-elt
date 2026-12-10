with source as (

    select * from {{ source('jaffle_shop', 'payments') }}

),

renamed as (

    select
        cast(id as bigint) as payment_id,
        cast(order_id as bigint) as order_id,
        lower(trim(payment_method)) as payment_method,
        cast(amount as bigint) as amount_cents,
        {{ cents_to_dollars('amount') }} as amount,
        _loaded_at as loaded_at

    from source

)

select * from renamed
