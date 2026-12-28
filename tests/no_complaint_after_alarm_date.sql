-- Leakage guard: every complaint shown to a model must have been received before its alarm date
select c.alarm_id, c.odino from read_parquet('{{ var("out_dir") }}/alarm_complaints.parquet') c
join {{ ref('fct_alarm') }} a using (alarm_id) where c.received_date::date >= a.alarm_date
