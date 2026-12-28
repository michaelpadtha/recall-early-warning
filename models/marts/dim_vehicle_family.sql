select make || '|' || model_family as vehicle_family, make, model_family,
  min(model_year) as first_model_year, max(model_year) as last_model_year, count(distinct odino) as complaints
from {{ ref('stg_complaints') }} group by 1, 2, 3
