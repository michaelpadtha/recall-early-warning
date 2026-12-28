-- One row per complaint x vehicle x component label. Dated by NHTSA receipt, never by failure date.
select
  odino, {{ clean_make('make') }} as make, {{ model_family('model') }} as model_family,
  try_cast(model_year as int) as model_year,
  {{ component_group('component') }} as component_group, component,
  {{ ymd('date_received') }} as received_date, {{ ymd('fail_date') }} as failure_date,
  crash = 'Y' as is_crash, fire = 'Y' as is_fire,
  coalesce(try_cast(injured as int), 0) as injured, coalesce(try_cast(deaths as int), 0) as deaths,
  nullif(try_cast(miles as int), 0) as miles, narrative
from read_parquet('{{ var("raw_dir") }}/complaints.parquet')
where source_code <> 'RC'                      -- complaints about a recall itself
  and try_cast(model_year as int) between 1990 and 2027
  and {{ ymd('date_received') }} is not null and make <> 'UNKNOWN'
