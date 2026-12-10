with source as (

    select * from {{ source('jaffle_shop', 'orders') }}

),

renamed as (

    select
        cast(id as bigint) as order_id,
        cast(user_id as bigint) as customer_id,
        cast(order_date as date) as order_date,
        lower(trim(source.status)) as status,
        lower(trim(source.status)) = 'completed' as is_completed,
        lower(trim(source.status)) = 'returned' as is_returned,
        _loaded_at as loaded_at

    from source

)

select * from renamed
