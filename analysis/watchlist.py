"""Rank current alarms by EB05 (no AI). Window: the six complete months before the latest month in the data."""
import os,sys;os.environ['ALARM_MODE']='watchlist';sys.path.insert(0,'analysis')
from alarms import *
t=T[-1];z=Z[(Z.t==t)&(Z.eb_own>=2)];asof=tdate(t);rows=[]
for (f,g),e in z.groupby(['family','g']):
    inv=any(((x>=td[t]-730*D)&(x<td[t])).any() for u in e.u for x in [I.get((u,g))] if x is not None)
    top=e.sort_values('eb_own').iloc[-1]
    rows.append(dict(as_of=asof,make=f.split('|')[0],model=f.split('|')[1],component_group=G[g],model_years=', '.join(map(str,sorted(e.my))),complaints_6m=int(e.n6.sum()),
        complaints_prior_18m=int(e.b18.sum()),expected_6m=round(float(e.E_own.sum()),1),eb05=round(float(e.eb_own.max()),2),open_investigation_24m=inv))
w=pd.DataFrame(rows).sort_values('eb05',ascending=False).reset_index(drop=True);w.insert(0,'rank',w.index+1)
w.to_parquet('data/out/watchlist.parquet');w.to_csv('data/out/watchlist.csv',index=False)
print(f'watchlist as of {asof.date()}: {len(w)} alarms');print(w.head(12).to_string(index=False))
