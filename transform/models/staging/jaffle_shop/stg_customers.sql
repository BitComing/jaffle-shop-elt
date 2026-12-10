with source as (

    select * from {{ source('jaffle_shop', 'customers') }}

),

renamed as (

    select
        cast(id as bigint) as customer_id,
        nullif(trim(first_name), '') as first_name,
        nullif(trim(last_name), '') as last_name,
        trim(concat_ws(' ', nullif(trim(first_name), ''), nullif(trim(last_name), ''))) as full_name,
        _loaded_at as loaded_at

    from source

)

select * from renamed
