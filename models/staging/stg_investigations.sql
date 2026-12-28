select action, {{ clean_make('make') }} as make, {{ model_family('model') }} as model_family,
  try_cast(model_year as int) as model_year, {{ component_group('component') }} as component_group,
  {{ ymd('open_date') }} as open_date, nullif(campaign, '') as campaign, subject
from read_parquet('{{ var("raw_dir") }}/investigations.parquet')
where try_cast(model_year as int) between 1990 and 2027
