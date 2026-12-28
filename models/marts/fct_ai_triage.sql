-- Frozen blind scores for the pilot and holdout samples. Labels by Claude, not reviewed by a person.
select alarm_id, "case" as case_id, batch, ai as ai_score, modeA as share_main_failure_mode, sev as mean_severity,
  structured as structured_model_score, bow as bag_of_words_score, hit as recalled_within_12m
from read_parquet('{{ var("out_dir") }}/triage_sample.parquet')
