-- Fails if the newest complaint is more than 21 days old, which would mean a stale or partial download
select max(received_date) as newest from {{ ref('stg_complaints') }} having max(received_date) < current_date - 21
