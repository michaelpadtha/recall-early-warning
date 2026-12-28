import duckdb,numpy as np,pandas as pd
from sklearn.metrics import roc_auc_score as auc
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.feature_extraction.text import TfidfVectorizer
rng=np.random.default_rng(11)
L=[]
for fn,b in (('data/out/ai_labels.txt','pilot'),('data/out/ai_labels_holdout.txt','holdout')):
    for l in open(fn):
        p=l.split();L.append((p[0],p[1:-1],int(p[-1]),b))
L=pd.DataFrame(L,columns=['case','codes','ai','batch'])
key=pd.read_parquet('data/out/KEY_do_not_open.parquet');kc=pd.read_parquet('data/out/key_complaints.parquet')
s=L.merge(key[['case','alarm_id']],on='case').drop_duplicates('alarm_id')
s['modeA']=[np.mean([c[0]=='A' for c in x]) for x in s.codes];s['sev']=[np.mean([int(c[1]) for c in x]) for x in s.codes];s['formula']=s.modeA*s.sev
cl=[(r.case,i+1,c[0],int(c[1])) for r in s.itertuples() for i,c in enumerate(r.codes)]
cl=pd.DataFrame(cl,columns=['case','pos','failure_mode','severity']).merge(kc,on=['case','pos'],how='left');assert cl.odino.notna().all()
cl.to_csv('data/out/ai_complaint_labels.csv',index=False)
e=pd.read_parquet('data/out/alarms.parquet').reset_index(drop=True);x=pd.read_parquet('data/out/alarm_complaints.parquet')
# complaint text is not stored in the repo; look it up in the warehouse built from the NHTSA files
with duckdb.connect('data/warehouse.duckdb',read_only=True) as C: nar=C.sql('select odino,any_value(narrative) narrative from stg_complaints group by odino').df()
x=x.merge(nar,on='odino',how='left')
if x.narrative.isna().any(): print('complaints no longer in the NHTSA file:',x[x.narrative.isna()].odino.nunique());x['narrative']=x.narrative.fillna('')
x['harm']=x.is_crash|x.is_fire|(x.injured>0)|(x.deaths>0)
g=x.groupby('alarm_id');e=e.set_index('alarm_id');e['harm']=g.harm.mean();e['crash']=g.is_crash.mean();e['fire']=g.is_fire.mean();e=e.fillna({'harm':0,'crash':0,'fire':0})
e['age']=[t.year-max(y) for t,y in zip(e.alarm_date,e.years)];e['ln6']=np.log(e.n6);e['lb']=np.log1p(e.b18);e['leb']=np.log(e.eb_own);e['ny']=[len(y) for y in e.years]
F=['ln6','lb','leb','harm','crash','fire','age','ny'];Xn=pd.concat([e[F],pd.get_dummies(e.component_group).astype(float)],axis=1)
txt=g.narrative.apply(lambda v:' '.join(v.str[:600])).str.lower().reindex(e.index).fillna('')
s=s.set_index('alarm_id').join(e[['family','component_group','alarm_date','n6','eb_own','hit','harm','inv12']]);sampled=set(key.alarm_id)
st,bw={},{}
for y in sorted({d.year for d in s.alarm_date}):            # refit yearly, outcomes known before Jan 1 only
    tr=e[(e.alarm_date<pd.Timestamp(y-1,1,1))&~e.index.isin(sampled)].index;te=s.index[[d.year==y for d in s.alarm_date]]
    m=make_pipeline(StandardScaler(),LogisticRegression(C=.3,max_iter=500)).fit(Xn.loc[tr],e.hit[tr]);st.update(zip(te,m.predict_proba(Xn.loc[te])[:,1]))
    v=TfidfVectorizer(min_df=5,max_features=8000,sublinear_tf=True,stop_words='english',token_pattern=r'[a-z]{3,}');b=LogisticRegression(C=3,max_iter=500,class_weight='balanced').fit(v.fit_transform(txt[tr]),e.hit[tr]);bw.update(zip(te,b.predict_proba(v.transform(txt[te]))[:,1]))
s['structured']=pd.Series(st);s['bow']=pd.Series(bw);M={'AI judgement':'ai','AI formula (consistency x severity)':'formula','Complaint count':'n6','EB05 score':'eb_own','Structured model':'structured','Bag of words':'bow'}
base=e.hit.mean();RES=[];DIF=[]
def ptop(v,y,w,f=.2):
    o=np.argsort(-(v+rng.random(len(v))*1e-9));cw=np.cumsum(w[o])/w.sum();k=o[cw<=f+1e-9];return np.average(y[k],weights=w[k]) if len(k) else np.nan
def score(s,name,nb=3000):
    y=s.hit.astype(int).values;w=np.where(y==1,base/y.mean(),(1-base)/(1-y.mean()))
    fam=s.family.values;uf=np.unique(fam);ixs={f:np.where(fam==f)[0] for f in uf};B=[]
    while len(B)<nb:                                            # resample whole vehicle families
        i=np.concatenate([ixs[f] for f in rng.choice(uf,len(uf))])
        if 0<y[i].sum()<len(i): B.append(i)
    print(f'\n== {name}: n={len(s)} recalls={y.sum()} base rate={base:.3f}')
    for n,c in M.items():
        v=s[c].values.astype(float);a=[auc(y[i],v[i]) for i in B];p=np.mean([ptop(v,y,w) for _ in range(50)]);pb=[ptop(v[i],y[i],w[i]) for i in B[:1000]]
        RES.append((name,n,len(s),y.sum(),auc(y,v),*np.percentile(a,[2.5,97.5]),p,*np.nanpercentile(pb,[2.5,97.5])))
        if c!='ai':
            d=[auc(y[i],s.ai.values[i])-x for i,x in zip(B,a)];DIF.append((name,n,auc(y,s.ai)-auc(y,v),*np.percentile(d,[2.5,97.5])))
p=s[s.batch=='pilot'];h=s[s.batch=='holdout'];fc=set(zip(p.family,p.component_group))
score(h,'holdout');score(p,'pilot');score(s,'pooled');score(h[[k not in fc for k in zip(h.family,h.component_group)]],'holdout, unseen vehicle+part')
r=pd.DataFrame(RES,columns='sample method n recalls auc lo hi prec_top20 p_lo p_hi'.split());d=pd.DataFrame(DIF,columns='sample versus diff lo hi'.split())
print(r.round(3).to_string());print(d.round(3).to_string())
print('severity 3 vs NHTSA harm flag',pd.crosstab(cl.severity==3,cl.harm_flag).values.tolist())
s['camps']=e.camps;s['lead']=e.lead;s['years']=e.years
r.to_csv('data/out/triage_results.csv',index=False);d.to_csv('data/out/triage_differences.csv',index=False);s.drop(columns=['codes']).to_parquet('data/out/triage_sample.parquet')
