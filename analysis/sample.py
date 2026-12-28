import re,sys,numpy as np,pandas as pd,duckdb
sys.path.insert(0,'analysis');from alarms import *
rng=np.random.default_rng(2026)
e=episodes(Z.eb_own>=2);e['alarm_id']=np.arange(len(e));e['alarm_date']=[tdate(t) for t in e.t];e['component_group']=[G[g] for g in e.g]
q=C.sql("select odino,make||'|'||model_family vehicle_family,model_year,component_group,received_date,is_crash,is_fire,injured,deaths,narrative from stg_complaints where component_group is not null and received_date>='2011-06-01' and length(narrative)>=60").df()
q['received_date']=pd.to_datetime(q.received_date);gb={k:v for k,v in q.groupby(['vehicle_family','component_group'])}
rows=[]
for a in e.itertuples():
    d=gb.get((a.family,a.component_group))
    if d is None: continue
    d=d[(d.received_date<a.alarm_date)&(d.received_date>=a.alarm_date-pd.DateOffset(months=6))&d.model_year.isin(a.years)].drop_duplicates('odino');d=d[~d.narrative.str[:200].duplicated()]
    rows.append(d.assign(alarm_id=a.alarm_id))
x=pd.concat(rows);x.drop(columns='narrative').to_parquet('data/out/alarm_complaints.parquet');e.to_parquet('data/out/alarms.parquet')
n=x.groupby('alarm_id').size();ok=e[(e.alarm_date>='2015-01-01')&(e.alarm_id.map(n).fillna(0)>=4)]
s=pd.concat([ok[ok.hit].sample(60,random_state=1),ok[~ok.hit].sample(120,random_state=2)])
s=pd.concat([s.assign(rep=False),s.sample(20,random_state=3).assign(rep=True)]).sample(frac=1,random_state=4).reset_index(drop=True);s['case']=[f'{i+1:03d}' for i in range(len(s))]
mk=sorted({m for f in fam for m in [f.split('|')[0]]}|{'CHEVY','VW','MERCEDES','TOYOTA','GM','GENERAL MOTORS','FCA','STELLANTIS'},key=len,reverse=True)
def mask(t,f):
    t=t.upper();mod=f.split('|')[1]
    for w in sorted(set([mod]+[p for p in re.split(r'[ /]',mod) if len(p)>2]),key=len,reverse=True): t=re.sub(r'(?<!\w)'+re.escape(w)+r"(?!\w)",'[MODEL]',t)
    t=re.sub(r"(?<!\w)("+'|'.join(map(re.escape,mk))+r")(?!\w)",'[MAKE]',t)
    t=re.sub(r"\b\d{2}V-?\d{3,6}\b|\b(PE|EA|DP|RQ)\d{2}-?\d{3}\b",'[CAMPAIGN]',t);t=re.sub(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b','[DATE]',t);t=re.sub(r"\b(19|20)\d\d\b|'\d\d\b",'[YEAR]',t)
    t=re.sub(r'^(TL\*\s*)?THE CONTACT (OWNS|OWNED|LEASED|RENTED) AN? .{0,60}?\.\s*','',t);t=re.sub(r'(\[(YEAR|MAKE|MODEL)\]\s*){2,}','[VEH] ',t)
    return re.sub(r'\s+',' ',t).strip()
out=[];used=[]
for r in s.itertuples():
    d=x[x.alarm_id==r.alarm_id];d=d.sample(min(5,len(d)),random_state=r.alarm_id)
    if r.rep: d=d.sample(frac=1,random_state=9)
    out.append(f'#{r.case} {r.component_group}')
    for k,c in enumerate(d.itertuples()):
        out.append(f'{k+1}) {mask(c.narrative,r.family)[:330]}');used.append((r.case,r.alarm_id,k+1,c.odino,c.is_crash or c.is_fire or c.injured>0 or c.deaths>0))
open('data/out/blind_cases.txt','w').write('\n'.join(out))
pd.DataFrame(used,columns='case alarm_id pos odino harm_flag'.split()).to_parquet('data/out/key_complaints.parquet');s[['case','alarm_id','rep','hit']].to_parquet('data/out/KEY_do_not_open.parquet')
print('alarms',len(e),'eligible',len(ok),'chars',sum(map(len,out)),'complaints',len(used))
