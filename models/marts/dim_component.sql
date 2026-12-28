select component_group, count(distinct odino) as complaints, min(received_date) as first_complaint, max(received_date) as last_complaint
from {{ ref('stg_complaints') }} where component_group is not null group by 1
