select campaign, make || '|' || model_family as vehicle_family, model_year, component_group,
  min(report_date) as report_date, max(units_affected) as units_affected,
  min(initiated_by) as initiated_by, min(defect_summary) as defect_summary
from {{ ref('stg_recalls') }}
where component_group is not null and report_date is not null and units_affected >= {{ var('min_units_affected') }}
group by all
