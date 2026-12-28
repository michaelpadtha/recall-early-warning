# raw NHTSA text -> parquet, vehicle rows, all brands
import sys,re,pyarrow as pa,pyarrow.parquet as pq,collections,pandas as pd
D,O=sys.argv[1:3]
import os;os.makedirs(O,exist_ok=True)
def go(fn,ix,names,keep,out):
    k=collections.Counter();rows=[[] for _ in ix]
    for l in open(fn,encoding='latin-1',newline='\n'):
        p=l.rstrip('\r\n').split('\t');k[len(p)]+=1
        if len(p)>max(ix) and keep(p):
            for r,i in zip(rows,ix): r.append(p[i])
    pq.write_table(pa.table(dict(zip(names,rows))),O+'/'+out,compression='zstd');print(out,len(rows[0]),k.most_common(3),flush=True)
w=sys.argv[3]
if w=='c': go(D+'/cmpl/FLAT_CMPL.txt',[1,3,4,5,6,7,8,9,10,11,15,16,17,19,20],'odino make model model_year crash fail_date fire injured deaths component date_added date_received miles narrative source_code'.split(),lambda p:p[45]=='V' and p[16]>='2009','complaints.parquet')
if w=='r': go(D+'/rcl/FLAT_RCL_POST_2010.txt',[1,2,3,4,6,10,11,13,15,19],'campaign make model model_year component recall_type units_affected initiated_by report_date defect_summary'.split(),lambda p:p[10]=='V','recalls.parquet')
if w=='i': go(D+'/inv/FLAT_INV.txt',[0,1,2,3,4,6,7,8,9],'action make model model_year component open_date close_date campaign subject'.split(),lambda p:p[6]>='2009','investigations.parquet')
