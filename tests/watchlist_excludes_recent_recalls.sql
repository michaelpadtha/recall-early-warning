select w.* from {{ ref('fct_watchlist') }} w join {{ ref('int_recall_events') }} r
  on r.vehicle_family = w.make || '|' || w.model and r.component_group = w.component_group
  and list_contains(string_split(w.model_years, ', '), r.model_year::varchar)
where r.report_date < w.as_of and r.report_date >= w.as_of - interval 730 day
