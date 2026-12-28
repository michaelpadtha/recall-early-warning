-- Monthly complaint counts per vehicle (make, family, model year) and component group
select make || '|' || model_family as vehicle_family, model_year, component_group,
  date_trunc('month', received_date)::date as month, count(distinct odino) as complaints
from {{ ref('stg_complaints') }} where component_group is not null group by all
