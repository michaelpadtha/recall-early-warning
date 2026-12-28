-- A counted recall must come 0 to 364 days after its alarm
select * from {{ ref('fct_alarm') }} where recalled_within_12m and not (lead_days >= 0 and lead_days < 365)
