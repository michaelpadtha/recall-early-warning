select action, make || '|' || model_family as vehicle_family, model_year, component_group,
  min(open_date) as open_date, min(subject) as subject
from {{ ref('stg_investigations') }}
where component_group is not null and open_date is not null group by all
