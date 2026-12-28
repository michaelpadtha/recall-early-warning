"""Export monthly complaints and investigation dates for the current watchlist.
Run from the repo root after refresh.sh: python powerbi/timeline.py"""
import duckdb
import pandas as pd

w = pd.read_csv('data/out/watchlist.csv')
w['vf'] = w.make + '|' + w.model
u = w.assign(my=w.model_years.astype(str).str.split(', ')).explode('my')
u['my'] = u.my.astype(int)
C = duckdb.connect()
C.execute("attach 'data/warehouse.duckdb' as d (read_only)")
C.register('u', u[['rank', 'vf', 'my', 'component_group']])
join = 'on e.vehicle_family = u.vf and e.model_year = u.my and e.component_group = u.component_group'
t = C.sql(f"""select u.rank, e.month, sum(e.complaints)::int c
  from u join d.int_vehicle_component_month e {join}
  where e.month >= '2023-12-01' and e.month < '2026-12-01' group by all order by all""").df()
spike = t[t.month >= '2026-06-01'].groupby('rank').c.sum()
assert (w.set_index('rank').complaints_6m == spike.reindex(w['rank'], fill_value=0)).all()
i = C.sql(f"""select distinct u.rank, u.vf, u.component_group g, e.open_date d
  from u join d.int_investigation_events e {join}
  where e.open_date >= '2023-12-01' order by all""").df()
t.to_csv('powerbi/timeline.csv', index=False)
i.to_csv('powerbi/investigation.csv', index=False)
