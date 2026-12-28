-- All complaints about the vehicle, any component: the exposure used to absorb publicity and fleet size
select make || '|' || model_family as vehicle_family, model_year,
  date_trunc('month', received_date)::date as month, count(distinct odino) as complaints
from {{ ref('stg_complaints') }} group by all
