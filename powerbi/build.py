"""Generate the Power BI project (PBIP: TMDL model + PBIR report) from the pipeline outputs.
Usage, from the repo root: python powerbi/build.py powerbi/timeline.csv powerbi/investigation.csv . powerbi"""
import sys,json,zlib,base64,os,shutil,pandas as pd
TL,INV,REPO,OUT=sys.argv[1:5];N='RecallAlarms'
if os.path.exists(f'{OUT}/{N}.pbip'): os.remove(f'{OUT}/{N}.pbip')
for k in('Report','SemanticModel'): shutil.rmtree(f'{OUT}/{N}.{k}',ignore_errors=True)
def put(p,s):
    p=f'{OUT}/{p}';os.makedirs(os.path.dirname(p),exist_ok=True);open(p,'w',encoding='utf-8',newline='\n').write(s if isinstance(s,str) else json.dumps(s,indent=2,ensure_ascii=False))
S='https://developer.microsoft.com/json-schemas/fabric/'
# ---------- data
KEEP={'GMC','BMW','RAM'};up={'MDX','ESV','RDX','A3','MKC','GR86','Q7','G70','M340I'}
def nice(s): return ' '.join(x if x in KEEP|up or '-' in x and len(x)<6 else x.capitalize() for x in s.split())
w=pd.read_csv(f'{REPO}/data/out/watchlist.csv');inv=pd.read_csv(INV,parse_dates=['d'])
last=inv[inv.d>='2024-12-01'].groupby('rank').d.max()
w['Brand']=w.make.map(nice);w['Vehicle']=(w.Brand+' '+w.model.map(nice)).str.replace('Polestar Polestar','Polestar')
w['Label']=w.Vehicle+', '+w.component_group.str.lower()
w['Status']=w.open_investigation_24m.map({True:'Investigation in past 2 years',False:'No investigation'})
assert set(last.index)==set(w[w.open_investigation_24m]['rank'])
W=pd.DataFrame({'Rank':w['rank'],'Vehicle and part':w.Label,'Brand':w.Brand,'Part':w.component_group,'Model years':w.model_years.astype(str),'Complaints, 6 months':w.complaints_6m,
 'Complaints, prior 18 months':w.complaints_prior_18m,'Expected, 6 months':w.expected_6m,'Spike score value':w.eb05,'NHTSA status':w.Status,'Investigation opened':w['rank'].map(last).dt.strftime('%Y-%m-%d').fillna('')})
assert W['Vehicle and part'].is_unique
M=pd.date_range('2023-12-01','2026-11-01',freq='MS')
t=pd.read_csv(TL,parse_dates=['month']).set_index(['rank','month']).c.reindex(pd.MultiIndex.from_product([w['rank'],M]),fill_value=0).reset_index();t.columns=['Rank','Month','Complaints']
opened=set(zip(inv['rank'],inv.d.dt.to_period('M').dt.to_timestamp()))
t['Investigation opened']=[int(k in opened) for k in zip(t.Rank,t.Month)];t['Month']=t.Month.dt.strftime('%Y-%m-%d')
cal=pd.DataFrame({'Month':M.strftime('%Y-%m-%d'),'Year':M.year,'In spike window':(M>='2026-06-01').astype(int)})
r=pd.read_csv(f'{REPO}/data/out/triage_results.csv');r=r[r['sample']=='pooled'].set_index('method')
d=pd.read_csv(f'{REPO}/data/out/triage_differences.csv');d=d[d['sample']=='pooled'].set_index('versus')
mt=[]
for i,(k,n,v) in enumerate([('AI judgement','AI reading the complaints',''),('Bag of words','Word-pattern model','Could be chance'),('Structured model','Numbers-only model','Could be chance'),('EB05 score','Statistical spike score','Supported, not confirmed'),('Complaint count','Counting complaints','AI clearly ahead')]):
    a=r.loc[k];mt.append([i+1,n,round(a.auc,3),round(a.lo,3),round(a.hi,3),f'{round(a.lo*100)}% to {round(a.hi*100)}%','' if i==0 else f"+{round(d.loc[k,'diff']*100)} points",v])
ME=pd.DataFrame(mt,columns=['Order','Method','Ranking score value','Low','High','95% interval','AI lead','Verdict'])
# ---------- model
TY={'i':('int64','Int64.Type'),'f':('double','type number'),'s':('string','type text'),'d':('dateTime','type date')}
def table(name,df,types,desc,hidden=()):
    rows=json.dumps(df.astype(str).values.tolist(),ensure_ascii=False).encode();z=zlib.compressobj(9,zlib.DEFLATED,-15);b=base64.b64encode(z.compress(rows)+z.flush()).decode()
    cols=', '.join(f'#"{c}" = _t' for c in df);ty=', '.join(f'{{"{c}", {TY[k][1]}}}' for c,k in zip(df,types))
    o=f"/// {desc}\ntable '{name}'\n"
    for c,k in zip(df,types):
        o+=f"\n\tcolumn '{c}'\n\t\tdataType: {TY[k][0]}\n"+("\t\tisHidden\n" if c in hidden else '')+("\t\tformatString: mmm yyyy\n" if k=='d' else '')+f"\t\tsummarizeBy: none\n"+("\t\tsortByColumn: Order\n" if c=='Method' else '')+f"\t\tsourceColumn: {c}\n"
    o+=f"\n\tpartition '{name}' = m\n\t\tmode: import\n\t\tsource =\n\t\t\t\tlet\n\t\t\t\t\tSource = Table.FromRows(Json.Document(Binary.Decompress(Binary.FromText(\"{b}\", BinaryEncoding.Base64), Compression.Deflate)), let _t = ((type nullable text) meta [Serialized.Text = true]) in type table [{cols}]),\n\t\t\t\t\tTyped = Table.TransformColumnTypes(Source, {{{ty}}}, \"en-US\")\n\t\t\t\tin\n\t\t\t\t\tTyped\n"
    put(f'{N}.SemanticModel/definition/tables/{name}.tmdl',o)
table('Watchlist',W,'issssiiffss'.replace('ff','ff'),'One row per current alarm: a vehicle and part with unusual complaint activity',('Rank','Spike score value'))
table('Complaints',t,'idii','Monthly complaints for the flagged model years and part',('Rank','Month','Complaints','Investigation opened'))
table('Calendar',cal,'dii','Months shown on the timeline',('In spike window',))
table('Methods',ME,'isfffsss','Blind test of five ways to rank past alarms',('Order','Ranking score value','Low','High'))
sel="VAR r = COALESCE ( CALCULATE ( MIN ( Watchlist[Rank] ), KEEPFILTERS ( Watchlist[NHTSA status] = \"Investigation in past 2 years\" ) ), MIN ( Watchlist[Rank] ) ) RETURN "
def tm(cond): return "VAR r = COALESCE ( CALCULATE ( MIN ( Watchlist[Rank] ), KEEPFILTERS ( Watchlist[NHTSA status] = \"Investigation in past 2 years\" ) ), MIN ( Watchlist[Rank] ) ) VAR w = MAX ( 'Calendar'[In spike window] ) VAR i = CALCULATE ( MAX ( Complaints[Investigation opened] ), Watchlist[Rank] = r ) RETURN IF ( "+cond+", CALCULATE ( SUM ( Complaints[Complaints] ), Watchlist[Rank] = r ) )"
MS=[('Spike score','MAX ( Watchlist[Spike score value] )','0.0','Lower bound of observed over expected complaints (EB05)'),
('Alarms','COUNTROWS ( Watchlist )','0','Alarms in the current filter'),
('Investigated','CALCULATE ( COUNTROWS ( Watchlist ), KEEPFILTERS ( Watchlist[NHTSA status] = "Investigation in past 2 years" ) ) + 0','0','Alarms with an NHTSA investigation opened in the past 24 months'),
('Recent complaints',sel+"CALCULATE ( SUM ( Watchlist[Complaints, 6 months] ), Watchlist[Rank] = r )",'#,0','Selected alarm, last six months'),
('Expected complaints',sel+"CALCULATE ( SUM ( Watchlist[Expected, 6 months] ), Watchlist[Rank] = r )",'#,0','Selected alarm, expected from its own history'),
('Selected spike score',sel+"CALCULATE ( MAX ( Watchlist[Spike score value] ), Watchlist[Rank] = r )",'0.0','Selected alarm'),
('Earlier months',tm('w = 0 && i = 0'),'#,0','Before the six-month window'),
('Last six months',tm('w = 1 && i = 0'),'#,0','The window that raised the alarm'),
('NHTSA investigation opened',tm('i = 1'),'#,0','Complaints in a month when an investigation opened'),
('Selected vehicle',sel+"CALCULATE ( SELECTEDVALUE ( Watchlist[Vehicle and part] ), Watchlist[Rank] = r )",'','Timeline title; defaults to the top-ranked alarm'),
('Selected detail',sel+"VAR y = CALCULATE ( SELECTEDVALUE ( Watchlist[Model years] ), Watchlist[Rank] = r ) VAR o = CALCULATE ( SELECTEDVALUE ( Watchlist[Investigation opened] ), Watchlist[Rank] = r ) RETURN \"Complaints per month, model years \" & y",'','Timeline subtitle'),
('Timeline before',tm('w = 0 || MAX ( \'Calendar\'[Month] ) = DATE ( 2026, 6, 1 )').replace("VAR i =","VAR i ="),'#,0','Complaints before the six-month window, joined to its first month'),
('Timeline spike',tm('w = 1'),'#,0','Complaints in the six-month window'),
('Timeline expected',"VAR w = MAX ( 'Calendar'[In spike window] ) RETURN IF ( w = 1, [Expected complaints] / 6 )",'0.0','Expected monthly pace'),
('Selected story',sel+"VAR o = CALCULATE ( MAX ( Complaints[Month] ), Watchlist[Rank] = r, Complaints[Investigation opened] = 1 ) RETURN FORMAT ( [Recent complaints], \"#,0\" ) & \" complaints in six months, against about \" & FORMAT ( [Expected complaints], \"#,0\" ) & \" expected.\" & IF ( NOT ISBLANK ( o ), \" NHTSA opened an investigation in \" & FORMAT ( o, \"mmmm yyyy\" ) & \".\" )",'','Sentence that rewrites itself for the selected vehicle'),
('Ranking score','MAX ( Methods[Ranking score value] )','0%','ROC AUC')]

# ---------- SVG visuals drawn by DAX. {{expr}} is replaced by a DAX expression, so every picture follows the filters.
def dax_svg(t):
    t=' '.join(t.split()).replace('%','%25').replace('#','%23')
    parts=t.replace('}}','{{').split('{{');assert '"' not in ''.join(parts[::2])
    return '"data:image/svg+xml;utf8,'+''.join(q if i%2==0 else '" & '+q.replace('%23','#').replace('%25','%')+' & "' for i,q in enumerate(parts))+'"'
FF="font-family='Bahnschrift, Segoe UI, sans-serif'"
GLOW="<filter id='g' x='-60%' y='-60%' width='220%' height='220%'><feGaussianBlur stdDeviation='3' result='b'/><feMerge><feMergeNode in='b'/><feMergeNode in='SourceGraphic'/></feMerge></filter><linearGradient id='h' x1='0' x2='1'><stop offset='0' stop-color='#E23B3F'/><stop offset='1' stop-color='#FF5650'/></linearGradient><linearGradient id='c' x1='0' x2='1'><stop offset='0' stop-color='#2F7DF6'/><stop offset='1' stop-color='#5BB0FF'/></linearGradient>"
def doc(w,h,body): return f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 {5 if h==124 else 0} {w} {h}' {FF}><defs>{GLOW}</defs>{body}</svg>"
def tx(x,y,s,size,c,extra=''): return f"<text x='{x}' y='{y}' font-size='{size}' fill='{c}' {extra}>{s}</text>"
SV_FLAG="VAR n = [Alarms] + 0 VAR k = [Investigated] VAR dots = CONCATENATEX ( GENERATESERIES ( 1, n ), VAR i = [Value] - 1 VAR x = 236 + MOD ( i, 12 ) * 25 VAR y = 26 + INT ( i / 12 ) * 20 RETURN "+dax_svg("<circle cx='{{x}}' cy='{{y}}' r='7' {{IF ( i < k, \"fill='#FF4B45' filter='url(#g)'\", \"fill='#44639A'\" )}}/>").replace('data:image/svg+xml;utf8,','').replace("fill='#","fill='%23").replace("url(#","url(%23")+", \"\", [Value], ASC ) RETURN "+dax_svg(doc(560,124,tx(24,76,'{{n}}',68,'#FFFFFF',"font-weight='700'")+tx(24,106,'complaint spikes flagged',17,'#B9C0E6')+'{{dots}}'+tx(229,111,"<tspan fill='#FF7A74' font-weight='700'>{{k}}</tspan> with an NHTSA investigation",15,'#B9C0E6')))
SV_VS="VAR a = [Recent complaints] VAR e = [Expected complaints] VAR m = MAX ( a, e ) VAR wa = ROUND ( 330 * DIVIDE ( a, m ), 0 ) VAR we = MAX ( ROUND ( 330 * DIVIDE ( e, m ), 0 ), 3 ) RETURN "+dax_svg(doc(560,124,
  tx(24,51,'{{FORMAT ( a, \"#,0\" )}}',42,'#FFFFFF',"font-weight='700'")+"<rect x='126' y='24' width='{{wa}}' height='26' rx='6' fill='url(#h)'/>"
  +tx(24,97,'{{FORMAT ( e, \"#,0\" )}}',32,'#8CC4FF',"font-weight='700'")+"<rect x='126' y='76' width='{{we}}' height='18' rx='5' fill='url(#c)'/>"
  +tx(126,68,'complaints in six months',15,'#B9C0E6')+tx(126,112,'expected in six months',15,'#B9C0E6')))
SV_G="VAR s = [Selected spike score] VAR f = ROUND ( 251 * MIN ( s, 9 ) / 9, 0 ) RETURN "+dax_svg(doc(408,124,
  "<path d='M 30 104 A 80 80 0 0 1 190 104' fill='none' stroke='#2C4268' stroke-width='16' stroke-linecap='round'/><path d='M 30 104 A 80 80 0 0 1 190 104' fill='none' stroke='url(#h)' stroke-width='16' stroke-linecap='round' stroke-dasharray='{{f}} 600'/>"
  +tx(110,104,'{{FORMAT ( s, \"0.0\" )}}',46,'#FFFFFF',"font-weight='700' text-anchor='middle'")+tx(226,62,'spike score',24,'#FFFFFF',"font-weight='700'")+tx(226,86,'cautious estimate of',15,'#B9C0E6')+tx(226,105,'times above expected',15,'#B9C0E6')))
SV_HEAT="VAR r = SELECTEDVALUE ( Watchlist[Rank] ) VAR t = FILTER ( CALCULATETABLE ( Complaints, Watchlist[Rank] = r ), Complaints[Month] >= DATE ( 2024, 12, 1 ) ) VAR m = MAX ( MAXX ( t, Complaints[Complaints] ), 1 ) VAR strip = CONCATENATEX ( t, VAR v = Complaints[Complaints] / m VAR x = DATEDIFF ( DATE ( 2024, 12, 1 ), Complaints[Month], MONTH ) * 16 + 2 VAR c = SWITCH ( TRUE (), v = 0, \"20345A\", v <= 0.15, \"27508A\", v <= 0.3, \"2C6DB8\", v <= 0.5, \"4C9FF5\", v <= 0.7, \"B93A40\", v <= 0.88, \"FF4B45\", \"FF6D61\" ) RETURN \"<rect x='\" & x & \"' y='3' width='14' height='22' rx='3' fill='%23\" & c & \"'/>\", \"\", Complaints[Month], ASC ) RETURN IF ( NOT ISBLANK ( r ), "+dax_svg("<svg xmlns='http://www.w3.org/2000/svg' width='388' height='28' viewBox='0 0 388 28'>{{strip}}</svg>")+" )"
SV_RNG="VAR a = SELECTEDVALUE ( Methods[Ranking score value] ) VAR l = SELECTEDVALUE ( Methods[Low] ) VAR h = SELECTEDVALUE ( Methods[High] ) VAR ai = SELECTEDVALUE ( Methods[Order] ) = 1 VAR xl = ROUND ( ( l - 0.35 ) * 800, 0 ) VAR xh = ROUND ( ( h - 0.35 ) * 800, 0 ) VAR xa = ROUND ( ( a - 0.35 ) * 800, 0 ) VAR p = IF ( ai, \"url(%23c)\", \"%234A6AA3\" ) VAR q = IF ( ai, \"\", \"\" ) RETURN IF ( NOT ISBLANK ( a ), "+dax_svg(doc(420,84,"<path d='M120 0V84' stroke='#8FA3C4' stroke-width='2' stroke-dasharray='4 5'/><rect x='{{xl}}' y='46' width='{{xh - xl}}' height='14' rx='7' fill='{{p}}' {{q}}/><circle cx='{{xa}}' cy='53' r='13' fill='#FFFFFF' {{q}}/>"+tx('{{xa}}',30,'{{FORMAT ( a * 100, \"0\" )}}%',27,'#FFFFFF',"font-weight='700' text-anchor='middle'")))+" )"
SV_RING="VAR a = CALCULATE ( MAX ( Methods[Ranking score value] ), Methods[Order] = 1 ) VAR f = ROUND ( 880 * a, 0 ) RETURN "+dax_svg(doc(420,420,"<circle cx='210' cy='210' r='140' fill='none' stroke='#2C4268' stroke-width='30'/><circle cx='210' cy='210' r='140' fill='none' stroke='url(#c)' stroke-width='30' stroke-linecap='round' stroke-dasharray='{{f}} 2000' transform='rotate(-90 210 210)'/>"+tx(210,232,'{{FORMAT ( a * 100, \"0\" )}}%',92,'#FFFFFF',"font-weight='700' text-anchor='middle'")+tx(210,266,'ranking score',21,'#B9C0E6',"text-anchor='middle'")))
SVGS=[('Pic flagged',SV_FLAG),('Pic versus',SV_VS),('Pic gauge',SV_G),('Complaints by month, Dec 2024 to Nov 2026',SV_HEAT),('Score and 95% range',SV_RNG),('Pic AI score',SV_RING)]
o="/// Report measures\ntable 'Key Measures'\n"
for n,e,f,ds in MS: o+=f"\n\t/// {ds}\n\tmeasure '{n}' = {e}\n"+(f"\t\tformatString: {f}\n" if f else '')
for n,e in SVGS: o+=f"\n\tmeasure '{n}' = {e}\n\t\tdataCategory: ImageUrl\n"
o+="\n\tcolumn Value\n\t\tdataType: int64\n\t\tisHidden\n\t\tsummarizeBy: none\n\t\tsourceColumn: Value\n\n\tpartition 'Key Measures' = m\n\t\tmode: import\n\t\tsource = #table(type table [Value = Int64.Type], {{1}})\n"
o=o.replace(" VAR o = CALCULATE ( SELECTEDVALUE ( Watchlist[Investigation opened] ), Watchlist[Rank] = r )",'')
D=f'{N}.SemanticModel/definition/'
put(D+'tables/Key Measures.tmdl',o);put(D+'database.tmdl','database\n\tcompatibilityLevel: 1600\n')
put(D+'model.tmdl',"model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n\nannotation __PBI_TimeIntelligenceEnabled = 0\n\n"+''.join(f"ref table '{x}'\n" for x in('Key Measures','Watchlist','Complaints','Calendar','Methods')))
put(D+'relationships.tmdl',"relationship complaints_watchlist\n\tfromColumn: Complaints.Rank\n\ttoColumn: Watchlist.Rank\n\nrelationship complaints_calendar\n\tfromColumn: Complaints.Month\n\ttoColumn: Calendar.Month\n")
put(f'{N}.SemanticModel/definition.pbism',{'$schema':S+'item/semanticModel/definitionProperties/1.0.0/schema.json','version':'4.2','settings':{}})
# ---------- report
BG,PAN,LINE,INK,MUT,AMB,RED,TAN='#0D1A31','#161C26','#273142','#F3F5F8','#9AA6B8','#FFB224','#FF5C50','#4A5A73'
L=lambda v:{'expr':{'Literal':{'Value':v}}}
T=lambda s:L("'"+s.replace("'","''")+"'");B=lambda b:L('true' if b else 'false');Q=lambda n:L(f'{n}D');K=lambda c:{'solid':{'color':T(c)}}
P=lambda sel=None,**k:{'properties':k,**({'selector':sel} if sel else {})}
def fld(t,c,kind): return {kind:{'Expression':{'SourceRef':{'Entity':t}},'Property':c}}
def pr(t,c,kind='Column',name=None): return {'field':fld(t,c,kind),'queryRef':f'{t}.{c}','nativeQueryRef':c,**({'displayName':name} if name else {})}
ms=lambda c,name=None:pr('Key Measures',c,'Measure',name)
mx=lambda c:{'expr':fld('Key Measures',c,'Measure')}
FONT='wf_standard-font, helvetica, arial, sans-serif'
def box(bg=PAN,title=None,sub=None,size=16,pad=(14,10,18,18)):
    o={'background':[P(show=B(bg is not None),**({'color':K(bg),'transparency':Q(0)} if bg else {}))],'border':[P(show=B(bg is not None),color=K(LINE),radius=Q(12))],'visualHeader':[P(show=B(False))]}
    o['title']=[P(show=B(True),text=title,fontSize=Q(size),bold=B(True),fontFamily=T(FONT),fontColor=K(INK),titleWrap=B(True))] if title else [P(show=B(False))]
    if sub:o['subTitle']=[P(show=B(True),text=sub,fontSize=Q(13),fontColor=K(MUT),titleWrap=B(True))]
    if bg:o['padding']=[P(top=Q(pad[0]),bottom=Q(pad[1]),left=Q(pad[2]),right=Q(pad[3]))]
    return o
def visual(page,name,xywh,vt,qs=None,objects=None,vco=None,sort=None,z=0):
    v={'visualType':vt,'drillFilterOtherVisuals':True}
    if qs:v['query']={'queryState':{k:{'projections':p} for k,p in qs.items()}}
    if sort:v['query']['sortDefinition']={'sort':[{'field':sort[0],'direction':sort[1]}],'isDefaultSort':False}
    if objects:v['objects']=objects
    v['visualContainerObjects']=vco or box(None)
    x,y,a,b=xywh;put(f'{N}.Report/definition/pages/{page}/visuals/{name}/visual.json',{'$schema':S+'item/report/definition/visualContainer/2.8.0/schema.json','name':name,'position':{'x':x,'y':y,'z':z,'width':a,'height':b,'tabOrder':z},'visual':v})
def text(page,name,xywh,paras,z=0):
    visual(page,name,xywh,'textbox',objects={'general':[P(paragraphs=[{'textRuns':[{'value':s,'textStyle':st}]} for s,st in paras])]},z=z)
st=lambda px,c=INK,b=False,f='Segoe UI':{'fontFamily':f,'fontSize':f'{px}pt','color':c,**({'fontWeight':'bold'} if b else {})}
def page(name,title,inter=(),bg=None):
    put(f'{N}.Report/definition/pages/{name}/page.json',{'$schema':S+'item/report/definition/page/2.2.0/schema.json','name':name,'displayName':title,'displayOption':'FitToPage','height':900,'width':1600,
      'objects':{'background':[P(color=K(BG),transparency=Q(0),image={'image':{'name':T(bg),'url':{'expr':{'ResourcePackageItem':{'PackageName':'RegisteredResources','PackageType':1,'ItemName':bg}}},'scaling':T('Fit')}})],'outspace':[P(color=K(BG),transparency=Q(0))]},**({'visualInteractions':[{'source':a,'target':b,'type':c} for a,b,c in inter]} if inter else {})})
ax=lambda size=13,**k:P(labelColor=K('#D5DBE5'),fontSize=Q(size),showAxisTitle=B(False),**k)
leg=lambda size=13:[P(show=B(True),position=T('Top'),fontSize=Q(size),labelColor=K('#D5DBE5'),showTitle=B(False))]
def eq(t,c,val): return {'data':[{'scopeId':{'Comparison':{'ComparisonKind':0,'Left':fld(t,c,'Column'),'Right':{'Literal':{'Value':f"'{val}'"}}}}}]}
def card(page,name,xywh,m,label,color,z): visual(page,name,xywh,'card',{'Values':[ms(m,label)]},{'labels':[P(color=K(color),fontSize=Q(38),fontFamily=T(FONT),labelDisplayUnits=Q(1))],'categoryLabels':[P(show=B(True),color=K(MUT),fontSize=Q(13))]},box(),z=z)
for f in('bg1.png','bg2.png'):
    os.makedirs(f'{OUT}/{N}.Report/StaticResources/RegisteredResources',exist_ok=True);shutil.copy(f'{os.path.dirname(os.path.abspath(__file__))}/{f}',f'{OUT}/{N}.Report/StaticResources/RegisteredResources/{f}')
def pic(page,name,xywh,m,z): visual(page,name,xywh,'image',objects={'image':[P(sourceType=T('imageData'),sourceField=mx(m))],'imageScaling':[P(imageScalingType=T('Fit'))]},z=z)
def nav(page,active,z):
    for i,(t,target) in enumerate([('Watchlist',WL),('Does it work?','proof')]):
        on=target==active
        visual(page,'nav'+str(i),(812+i*148,14,140,40),'actionButton',objects={'icon':[P({'id':'default'},shapeType=T('blank')),P(show=B(False))],'outline':[P(show=B(False))],
          'fill':[P(show=B(True)),P({'id':'default'},fillColor=K('#2F7DF6' if on else '#22385C'),transparency=Q(0 if on else 35))],'shape':[P({'id':'default'},tileShape=T('rectangleRounded'),rectangleRoundedCurve=L('50L'))],
          'text':[P(show=B(True)),P({'id':'default'},text=T(t),fontColor=K('#FFFFFF' if on else '#B9C0E6'),fontSize=Q(12),bold=B(on),horizontalAlignment=T('center'))]},
          vco={**box(None),'visualLink':[P(show=B(True),type=T('PageNavigation'),navigationSection=T(target))]},z=z+i)
def tbl(page,name,xywh,cols,title,sort,z,fs,rowpad,iw,ih,widths,sub=None):
    v=box(PAN,title=T(title),sub=T(sub) if sub else None,size=18,pad=(14,10,14,8));v['border']=[P(show=B(False))]
    visual(page,name,xywh,'tableEx',{'Values':cols},{'values':[P(fontSize=Q(fs),fontColorPrimary=K(INK),fontColorSecondary=K(INK),backColorPrimary=K(PAN),backColorSecondary=K(PAN))],
      'columnHeaders':[P(fontSize=Q(12),fontColor=K(MUT),backColor=K(PAN),bold=B(False),autoSizeColumnWidth=B(False))],
      'grid':[P(rowPadding=Q(rowpad),imageHeight=Q(ih),imageWidth=Q(iw),gridHorizontal=B(True),gridHorizontalColor=K('#273B5C'),outlineColor=K('#273B5C'))],'total':[P(totals=B(False))],
      'columnWidth':[P({'metadata':m},value=Q(w)) for m,w in widths]},v,sort,z)
PAN,INK,MUT,LINE='#16263F','#F5F6FF','#B9C0E6','#2C4268'
PINK,CY='#FF4B45','#C7D6EE'
p=WL='7be622c6c028a6195d04'  # page id assigned by Power BI Desktop
tg=['picVersus','picGauge','timeline']
page(p,'Watchlist',[('heat',x,'DataFilter') for x in tg]+[('heat','picFlagged','NoFilter')]+[('timeline',x,'NoFilter') for x in ['heat','picFlagged']+tg[:2]],'bg1.png')
text(p,'headline',(22,6,780,56),[('Vehicle Recall Early Warning',st(30,b=True,f='DIN'))])
text(p,'intro',(22,58,780,38),[('Unusual complaint spikes across U.S. vehicles, as of December 1, 2026',st(14,MUT))],1)
nav(p,p,2)
for i,(n,c) in enumerate([('slicerBrand','Brand'),('slicerPart','Part'),('slicerStatus','NHTSA status')]):
    visual(p,n,(1116+i*156,16,148,78),'slicer',{'Values':[pr('Watchlist',c)]},{'data':[P(mode=T('Dropdown'))],'header':[P(show=B(True),fontColor=K(MUT),textSize=Q(10))],'items':[P(fontColor=K(INK),background=K('#22385C'),textSize=Q(11))]},box(None),z=4+i)
pic(p,'picFlagged',(24,112,560,124),'Pic flagged',8);pic(p,'picVersus',(596,112,560,124),'Pic versus',9);pic(p,'picGauge',(1168,112,408,124),'Pic gauge',10)
HM='Complaints by month, Dec 2024 to Nov 2026'
tbl(p,'heat',(28,256,768,580),[pr('Watchlist','Vehicle and part'),ms(HM),ms('Spike score','Score')],'Where complaints are lighting up',(fld('Key Measures','Spike score','Measure'),'Descending'),11,13,4,374,27,[('Watchlist.Vehicle and part',260),('Key Measures.'+HM,388),('Key Measures.Spike score',62)],'Red means close to that vehicle’s own busiest month. Click a row to explore it.')
v=box(PAN,title=mx('Selected vehicle'),sub=mx('Selected story'),size=26);v['background']=[P(show=B(False))];v['border']=[P(show=B(False))]
sl=lambda c,**k:P({'metadata':'Key Measures.'+c},**k)
visual(p,'timeline',(812,250,764,590),'areaChart',{'Category':[pr('Calendar','Month')],'Y':[ms('Timeline before','Earlier months'),ms('Timeline spike','Last six months'),ms('Timeline expected','Expected pace')]},
 {'categoryAxis':[ax(13,axisType=T('Scalar'))],'valueAxis':[ax(13,gridlineShow=B(True),gridlineColor=K('#2C4268'),start=Q(0))],'legend':leg(),
  'dataPoint':[sl('Timeline before',fill=K('#4C9BFF')),sl('Timeline spike',fill=K(PINK)),sl('Timeline expected',fill=K(CY))],
  'lineStyles':[P(strokeWidth=L('4L'),showMarker=B(False)),sl('Timeline spike',strokeWidth=L('5L'),showMarker=B(True),markerSize=L('9L')),sl('Timeline expected',lineStyle=T('dashed'),strokeWidth=L('3L'))]},v,(fld('Calendar','Month','Column'),'Ascending'),12)
foot=lambda s:[(s,st(10.5,MUT))]
text(p,'footnote',(22,848,1556,46),foot('Unusual complaint activity, not confirmed defects. Spike score: a cautious estimate of how many times above expected complaints are, June to November 2026. Ranked with statistics, not AI. Data: NHTSA. Michael Padtha, built with Claude.'),13)
p='proof'
page(p,'Does it work?',(),'bg2.png')
text(p,'headline',(22,6,780,56),[('AI read the complaints. It beat counting them.',st(26,b=True,f='DIN'))])
text(p,'intro',(22,58,1540,38),[('How often each method ranked a complaint spike that came before a vehicle recall above one that didn’t. 50% = coin flip.',st(14,MUT))],1)
nav(p,p,2)
pic(p,'ring',(54,150,420,420),'Pic AI score',5)
text(p,'ringText',(54,590,420,200),[('AI reading the complaints',{**st(20,b=True)}),('Tested blind on 180 past alarms, 60 of them followed by a recall. Counting complaints scored 50%, the same as a coin flip.',st(14,MUT))],6)
RG='Score and 95% range'
tbl(p,'scores',(520,122,1052,692),[pr('Methods','Method'),ms(RG),pr('Methods','AI lead'),pr('Methods','Verdict')],'Every method, and how sure we can be',(fld('Methods','Method','Column'),'Ascending'),7,14,11,400,80,[('Methods.Method',236),('Key Measures.'+RG,418),('Methods.AI lead',110),('Methods.Verdict',232)],'The dot is the score, the bar is the likely range, and the dashed line is a coin flip.')
text(p,'footnote',(22,830,1556,66),foot('An alarm counts as a hit if a recall for the same vehicle and part followed within a year. The AI is Claude; it never saw the make, model or dates, and no person checked its ratings. On the final 85 alarms alone, its lead over the statistical score could also be chance. Data: NHTSA. Michael Padtha, built with Claude.'),8)
R=f'{N}.Report/'
put(R+'StaticResources/RegisteredResources/RecallTheme.json',{'name':'RecallTheme','dataColors':['#4C9BFF',PINK,CY,'#8CC4FF','#2F7DF6'],'background':PAN,'foreground':INK,'tableAccent':'#2F7DF6'})
put(R+'definition/pages/pages.json',{'$schema':S+'item/report/definition/pagesMetadata/1.1.0/schema.json','pageOrder':[WL,'proof'],'activePageName':WL})
put(R+'definition/version.json',{'$schema':S+'item/report/definition/versionMetadata/1.0.0/schema.json','version':'2.0.0'})
put(R+'definition/report.json',{'$schema':S+'item/report/definition/report/3.5.0/schema.json','themeCollection':{'customTheme':{'name':'RecallTheme.json','reportVersionAtImport':{'visual':'2.8.0','report':'3.5.0','page':'2.2.0'},'type':'RegisteredResources'}},'resourcePackages':[{'name':'RegisteredResources','type':'RegisteredResources','items':[{'name':f,'path':f,'type':'Image'} for f in('bg1.png','bg2.png')]+[{'name':'RecallTheme.json','path':'RecallTheme.json','type':'CustomTheme'}]}]})
put(R+'definition.pbir',{'$schema':S+'item/report/definitionProperties/2.0.0/schema.json','version':'4.0','datasetReference':{'byPath':{'path':f'../{N}.SemanticModel'}}})
put(f'{N}.pbip',{'$schema':S+'pbip/pbipProperties/1.0.0/schema.json','version':'1.0','artifacts':[{'report':{'path':f'{N}.Report'}}],'settings':{'enableAutoRecovery':True}})
print(W[['Vehicle and part','NHTSA status','Investigation opened']].to_string());print(ME.to_string())
