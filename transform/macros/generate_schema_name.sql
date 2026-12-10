{% macro generate_schema_name(custom_schema_name, node) -%}
    {#- Use layer names verbatim (staging / intermediate / marts) instead of
        the default `<target_schema>_<custom_schema>` prefix. -#}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
