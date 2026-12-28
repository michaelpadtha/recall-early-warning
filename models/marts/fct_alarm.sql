-- One row per backtest alarm: vehicle family x component x alarm month
select alarm_id, family as vehicle_family, component_group, alarm_date::date as alarm_date, years as model_years,
  n6::int as complaints_6m, b18::int as complaints_prior_18m, eb_own as eb05, pmin as poisson_p,
  hit as recalled_within_12m, camps as recall_campaigns, lead as lead_days, inv12 as investigated_within_12m
from read_parquet('{{ var("out_dir") }}/alarms.parquet')
