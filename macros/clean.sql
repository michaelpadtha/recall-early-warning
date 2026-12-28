{# Harmonise make/model names and NHTSA component labels across the three source files #}
{% macro clean_make(c) %}case trim({{c}}) when 'MERCEDES BENZ' then 'MERCEDES-BENZ' else trim({{c}}) end{% endmacro %}

{% macro model_family(c) %}
case regexp_replace(regexp_replace(trim({{c}}), '^redundant ', ''), '( HATCHBACK| HYBRID| SD)+$', '')
  when 'F150' then 'F-150' when 'F250' then 'F-250' when '4 RUNNER' then '4RUNNER'
  else regexp_replace(regexp_replace(trim({{c}}), '^redundant ', ''), '( HATCHBACK| HYBRID| SD)+$', '') end
{% endmacro %}

{% macro component_group(c) %}
case
  when {{c}} like 'STEERING%' then 'Steering'
  when {{c}} like 'SERVICE BRAKES%' then 'Brakes'
  when {{c}} like 'FUEL SYSTEM%' or {{c}} like 'FUEL/PROPULSION%' then 'Fuel system'
  when {{c}} like 'ENGINE%' then 'Engine'
  when {{c}} like 'POWER TRAIN%' then 'Powertrain'
  when {{c}} like 'SUSPENSION%' then 'Suspension'
end
{% endmacro %}

{% macro ymd(c) %}try_strptime(nullif({{c}}, ''), '%Y%m%d')::date{% endmacro %}
