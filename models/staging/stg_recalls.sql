select campaign, {{ clean_make('make') }} as make, {{ model_family('model') }} as model_family,
  try_cast(model_year as int) as model_year, {{ component_group('component') }} as component_group, component,
  try_cast(units_affected as bigint) as units_affected, initiated_by,
  {{ ymd('report_date') }} as report_date, defect_summary
from read_parquet('{{ var("raw_dir") }}/recalls.parquet')
where try_cast(model_year as int) between 1990 and 2027
