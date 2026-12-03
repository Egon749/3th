"""Independent check using the user-supplied continuous implementation, unchanged."""
from core import *
import sys,functools
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vendor'))
from original_continuous_readout import continuous_readout

@functools.lru_cache(maxsize=None)
def reference(eo,dod,dor,en,dnd,dnr,r):return continuous_readout(eo,[dod,dor],en,[dnd,dnr],r)  # counts may be weighted (non-integer)

def run(out):
    out=Path(out);rows=[]
    for y in [2023,2024,2025]:
        m=loadnp(out/f'private/model_{y}.npz');err=0.;ae=0.;obj=0.;count=0
        for g,h in zip(*np.where(np.isfinite(m['a']))):
            eo,en=m['E'][g,h];do,dn=m['d'][g,h];r=float(m['rho'])
            q=reference(float(eo),*(float(x) for x in do),float(en),*(float(x) for x in dn),r)
            err=max(err,float(abs(q['theta']-m['rates'][3,g,h]).max()));ae=max(ae,abs(q['a']-m['a'][g,h]));count+=1
        assert err<1e-9 and ae<1e-7,(y,err,ae)
        rows.append(dict(year=y,intervals=count,max_rate_difference=err,max_a_difference=ae,original_solver_sha256=sha(Path(__file__).resolve().parents[1]/'vendor/original_continuous_readout.py')))
        print('ORACLE',rows[-1],flush=True)
    csv(out/'results/original_solver_crosscheck.csv',rows)
    savejson(out/'audit/original_solver_crosscheck.json',dict(status='passed',supplied_archive_sha256=sha(out/'input/FD_RSF_Parameter_Continuous_Readout_20261202.zip'),intervals=sum(r['intervals'] for r in rows),max_rate_difference=max(r['max_rate_difference'] for r in rows),max_a_difference=max(r['max_a_difference'] for r in rows),unchanged_source=True,cache=reference.cache_info()._asdict()))

if __name__=='__main__':run(sys.argv[1])
