"""Point-in-time alarm backtest. For each month t only complaints received before t are used.
Detectors: complaint volume, naive Poisson spike, and two empirical-Bayes gamma-Poisson shrinkage scores (EB05)."""
import os,duckdb,numpy as np,pandas as pd
from scipy.stats import poisson,gamma,nbinom
from scipy.optimize import minimize
C=duckdb.connect('data/warehouse.duckdb',read_only=True)
G=['Steering','Brakes','Fuel system','Engine','Powertrain','Suspension']
M0=pd.Timestamp('2009-01-01');mi=lambda s:(s.dt.year-2009)*12+s.dt.month-1
cm=C.sql('select * from int_vehicle_component_month').df();vm=C.sql('select * from int_vehicle_month').df()
rec=C.sql('select * from int_recall_events').df();inv=C.sql('select * from int_investigation_events').df()
for d in(cm,vm): d['m']=mi(pd.to_datetime(d.month))
units=pd.MultiIndex.from_frame(vm[['vehicle_family','model_year']].drop_duplicates().sort_values(['vehicle_family','model_year']))
nU,nM=len(units),int(vm.m.max())+1;uid=pd.Series(range(nU),index=units)
def ix(d): return uid.reindex(pd.MultiIndex.from_frame(d[['vehicle_family','model_year']])).values
A=np.zeros((nU,nM),'f4');A[ix(vm),vm.m]=vm.complaints
X=np.zeros((6,nU,nM),'f4');X[cm.component_group.map(G.index).values,ix(cm),cm.m]=cm.complaints
cs=lambda a:np.concatenate([np.zeros(a.shape[:-1]+(1,),'f4'),np.cumsum(a,-1)],-1)
cA,cX=cs(A),cs(X);my=units.get_level_values(1).values;fam=units.get_level_values(0).values
def ev(d,col):
    d=d.copy();d['u']=ix(d);d=d.dropna(subset=['u']);d['g']=d.component_group.map(G.index);d['day']=pd.to_datetime(d[col]);return d
rec=ev(rec,'report_date');inv=ev(inv,'open_date')
R={k:g for k,g in rec.groupby(['u','g'])};I={k:np.sort(g.day.values) for k,g in inv.groupby(['u','g'])}
T=[(y-2009)*12+m for y in range(2012,2026) for m in range(12) if not(y==2025 and m>9)]
if os.environ.get('ALARM_MODE')=='watchlist':            # only this January (to fit the prior) and the current month
    now=pd.Timestamp(C.sql('select max(received_date) d from stg_complaints').df().d[0]);T=sorted({(now.year-2009)*12,(now.year-2009)*12+now.month-1})
tdate=lambda t:M0+pd.DateOffset(months=int(t))
def eb05(n,E,ab): return gamma.ppf(.05,ab[0]+n,scale=1/(ab[1]+E))
def fit(n,E):
    f=lambda p:-nbinom.logpmf(n,np.exp(p[0]),np.exp(p[1])/(np.exp(p[1])+E)).sum()
    return np.exp(minimize(f,[0.,0.],method='Nelder-Mead',options={'maxiter':150}).x)
k=20.;rows=[];prior={}
for t in T:
    a6=cA[:,t]-cA[:,t-6];a18=cA[:,t-6]-cA[:,t-24];live=(a6+a18>0)&(my<=2009+t//12+1)
    for g in range(6):
        n=cX[g,:,t]-cX[g,:,t-6];b=cX[g,:,t-6]-cX[g,:,t-24]
        s0=b.sum()/a18.sum()
        o6=a6-n;o18=a18-b
        E1=(b+k*s0)/(o18+k*(1-s0))*(o6+1)            # own history x own other-complaint trend
        E2=s0/(1-s0)*(o6+1)                          # fleet-wide component mix (disproportionality)
        if t%12==0:                                  # refit prior each January on the preceding six months
            j=live&(a6>=3);prior[g]=(fit(n[j],E1[j]),fit(n[j],E2[j]))
        j=np.where(live&(n>=5))[0]
        rows.append(pd.DataFrame(dict(u=j,g=g,t=t,n6=n[j],b18=b[j],o6=o6[j],E_own=E1[j],E_mix=E2[j],
            p=poisson.sf(n[j]-1,np.maximum(b[j]/3,.5)),eb_own=eb05(n[j],E1[j],prior[g][0]),eb_mix=eb05(n[j],E2[j],prior[g][1]))))
Z=pd.concat(rows,ignore_index=True)
# drop vehicles already recalled for this component in the last 24 months
D=np.timedelta64(1,'D');keep=np.ones(len(Z),bool);td={t:np.datetime64(tdate(t)) for t in T}
rr={k:np.sort(v.day.values) for k,v in R.items()}
for q,(u,g,t) in enumerate(zip(Z.u,Z.g,Z.t)):
    x=rr.get((u,g))
    if x is not None and ((x<td[t])&(x>=td[t]-731*D)).any(): keep[q]=False
Z=Z[keep].reset_index(drop=True);Z['family']=fam[Z.u];Z['my']=my[Z.u]
def episodes(mask):
    out=[]
    for (f,g),d in Z[mask].sort_values('t').groupby(['family','g'],sort=False):
        last=-99
        for t,e in d.groupby('t'):
            if t-last<12: continue
            last=t;T0=td[t];hits=[];iv=False
            for u in e.u:
                r=R.get((u,g))
                if r is not None: hits+=[(c,(x-T0)/D) for c,x in zip(r.campaign,r.day.values) if T0<=x<T0+365*D]
                x=I.get((u,g))
                if x is not None: iv|=bool(((x>=T0)&(x<T0+365*D)).any())
            out.append(dict(family=f,g=g,t=t,years=sorted(int(y) for y in e.my),n6=e.n6.sum(),b18=e.b18.sum(),o6=e.o6.sum(),eb_own=e.eb_own.max(),eb_mix=e.eb_mix.max(),pmin=e.p.min(),
                hit=bool(hits),camps=sorted({h[0] for h in hits}),lead=max([h[1] for h in hits],default=np.nan),inv12=iv))
    return pd.DataFrame(out)
el=rec[(rec.day>='2012-01-01')&(rec.day<'2026-01-01')]
def summ(e,name,lo,hi):
    x=e[(e.t>=(lo-2009)*12)&(e.t<(hi-2009)*12)];c={(a,f) for a,f in zip(x[x.hit].camps,x[x.hit].family) for a in a}
    tot=len(el[(el.day.dt.year>=lo)&(el.day.dt.year<hi)][['campaign','vehicle_family','g']].drop_duplicates())
    return dict(detector=name,period=f'{lo}-{hi-1}',alarms=len(x),true=int(x.hit.sum()),precision=round(x.hit.mean(),3),recall_or_inv=round((x.hit|x.inv12).mean(),3),caught=len(c),of=tot,median_lead=x.lead.median())
if __name__=='__main__':
    S=[];rules={'volume>=10':Z.n6>=10,'volume>=20':Z.n6>=20,'poisson p<.001':Z.p<.001,'EB05 own>=1.5':Z.eb_own>=1.5,'EB05 own>=2':Z.eb_own>=2,'EB05 mix>=2':Z.eb_mix>=2,'EB05 mix>=3':Z.eb_mix>=3,'EB05 own>=1.5 & mix>=2':(Z.eb_own>=1.5)&(Z.eb_mix>=2)}
    for n,m in rules.items():
        e=episodes(m)
        for lo,hi in((2012,2019),(2019,2026)): S.append(summ(e,n,lo,hi))
    s=pd.DataFrame(S);print(s.to_string());s.to_csv('data/out/detector_backtest.csv',index=False)
    print({G[g]:[tuple(np.round(v,2)) for v in p] for g,p in prior.items()})
