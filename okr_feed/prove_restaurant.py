"""Proof for the Restaurant feeder: the feeder's daily cash up roll up against the AM Control Centre weekly files
(data/all_sites_wc_*.json), over the same whole weeks. Prints a match table. Writes nothing."""
import json,os,sys,datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import restaurant as R
def weeks(ws):
    S=R.sites();out={}
    for reg in('Scotland','North','South'):
        f=dict(sales=0,target=0,covers=0,sn=0,sd=0,lab=0,labs=0);c=dict(sales=0,target=0,covers=0,sn=0,sd=0,lab=0,labs=0,waste=0)
        for w in ws:
            _s=R.J('data',f'all_sites_wc_{w}.json')['sites'];A=_s if isinstance(_s,dict) else {s['code']:s for s in _s}
            days=[(datetime.date.fromisoformat(w)+datetime.timedelta(i)).isoformat() for i in range(7)]
            for code in [k for k in S if S[k]==reg]:
                d=R.jtry('site_cc','data',code,'daily.json') or {}
                for x in days:
                    r=d.get(x)
                    if not r:continue
                    f['sales']+=r[0];f['target']+=r[1] or 0;f['covers']+=r[2] or 0
                    if code not in R.SPH_ALONE and r[3]:f['sn']+=r[3]*r[2];f['sd']+=r[2]
                    if r[6] is not None:f['lab']+=r[0]*r[6]/100;f['labs']+=r[0]
                k=(A.get(code) or {}).get('kpis')
                if not k:continue
                sa=k['sales'].get('actual') or 0;c['sales']+=sa;c['target']+=k['sales'].get('target') or 0;c['covers']+=k['covers'].get('actual') or 0
                if code not in R.SPH_ALONE and k['sph'].get('actual'):c['sn']+=k['sph']['actual']*(k['covers'].get('actual') or 0);c['sd']+=k['covers'].get('actual') or 0
                if k['wage_pct'].get('actual') is not None:c['lab']+=sa*k['wage_pct']['actual']/100;c['labs']+=sa
        out[reg]=(f,c)
    return out
for name,ws in(('November, w/c 2 to 23 Nov',['2026-11-02','2026-11-09','2026-11-16','2026-11-23']),('December, w/c 30 Nov to 14 Dec',['2026-11-30','2026-12-07','2026-12-14'])):
    print(name)
    for reg,(f,c) in weeks(ws).items():
        row=lambda x:(round(x['sales']),round(x['sales']/x['target']*100,2) if x['target'] else None,x['covers'],round(x['sn']/x['sd'],2) if x['sd'] else None,round(x['lab']/x['labs']*100,2) if x['labs'] else None)
        a,b=row(f),row(c)
        print(f' {reg:9s} feeder {a}\n {"":9s} AM CC  {b}\n {"":9s} gap    sales {a[0]-b[0]:+d}  covers {a[2]-b[2]:+d}  sph {a[3]-b[3]:+.2f}  wage {a[4]-b[4]:+.2f}')
