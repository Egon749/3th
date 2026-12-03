from core import *
import shutil,sys

COHORT={'first':'first eligible in-bag landmark per company per fixed leaf; unit company weight',
  'all_global':'all in-bag landmark weeks per fixed leaf; weight bootstrap count / company training weeks; leaf scaled to distinct companies',
  'all_leaf':'all in-bag landmark weeks per fixed leaf; weight bootstrap count / company weeks in leaf; leaf scaled to distinct companies'}

def run(root,out,sampling='first',evidence='interval',season='none',season_causes='both',delisting_types=None):
    root=Path(root);out=Path(out);cfg=json.loads((root/'config.json').read_text());rho=pd.read_csv(root/'rho_by_year.csv')
    assert cfg['seeds']==[17,43,101] and cfg['years']==[2023,2024,2025]
    assert (rho.rho_recent==1).all()
    protocol=dict(version=out.name,years=cfg['years'],seeds=cfg['seeds'],trees_per_seed=32,methods=METHODS,
      rho={str(int(r.year)):float(r.rho_old) for r in rho.itertuples()},source_recent_years=3,grid_days=30,
      cohort=COHORT[sampling],
      tau='maximum recent cohort residual followup; last interval clipped identically for both sources',
      tail='conditional increments of frozen same-leaf B-grid; empty recent or S_B(tau)==0 uses entire reference',
      months=[6,12,18,24],primary_months=18,joint_IBS='sum of S,D,R IBS, no division by three',
      eligibility='calendar mature at frozen cutoff; no early-event exception; no nonadministrative censoring allowed',
      outcome_cutoff=cfg['outcome_cutoff'],bootstrap_seed=20261202,bootstrap_reps=1000,
      bootstrap='original scoring draw table absent; new fixed company draws shared across methods; no refit',
      aggregate='equal eligible company-year trajectories; years contain disjoint first-entry evaluation cohorts',
      integration='Gauss Legendre 8 nodes per interval, 16-node check; split at parameter edges, taus, reference jumps, outcome times, calendar horizons',
      expected_evaluation_weeks=8812,no_training=True,no_rho_search=True,
      continuous_source='equivalent implementation of published H(a) derivation; Library ZIP downloader unavailable before transfer')
    if sampling!='first':protocol['sampling']=sampling
    if evidence!='interval':protocol['evidence']=evidence
    if season!='none':protocol['season']=season
    if season_causes!='both':protocol['season_causes']=season_causes
    if (season_causes=='typed')!=(delisting_types is not None):raise SystemExit('--season-causes typed and --delisting-types go together')
    if delisting_types is not None:
        types=pd.read_csv(delisting_types,dtype=str)
        if list(types.columns[:2])!=['code','delisting_type'] or not types.code.is_unique:raise SystemExit('delisting types: columns code,delisting_type with one row per company')
        (out/'private').mkdir(parents=True,exist_ok=True);shutil.copyfile(delisting_types,out/'private/delisting_types.csv')
        savejson(out/'audit/delisting_types.json',dict(sha256=sha(out/'private/delisting_types.csv'),companies=len(types),counts={str(k):int(v) for k,v in types.delisting_type.str.strip().str.lower().value_counts().items()},rule="'trading' = trading-type forced delisting; any other value = other"))
    savejson(out/'config/protocol.json',protocol)
    rels=['config.json','rho_by_year.csv','comparison.csv']
    for y in cfg['years']:
        rels += [f'baseline/data/{y}_{u}{s}' for u in ['train','test'] for s in ['.npz','_rows.parquet']]
        rels += [f'predictions/{y}_{m}.npz' for m in ['B-grid','B-native','Evidence']]
        rels += [f'explanation_example/{y}_Evidence_expansion.npz']
        for s in cfg['seeds']:rels += [f'cache/{y}_final_seed{s}.npz',f'baseline/models/{y}_B_{s}.npz']
    manifest=[]
    for r in rels:
        p=root/r;q=out/'private/input_v1'/r;q.parent.mkdir(parents=True,exist_ok=True)
        checksum=sha(p);shutil.copyfile(p,q);assert sha(q)==checksum
        manifest.append(dict(path=r,bytes=p.stat().st_size,sha256=checksum))
    savejson(out/'audit/input_manifest.json',manifest)
    print('Input snapshot ready',len(manifest),flush=True)

if __name__=='__main__':run(sys.argv[1],sys.argv[2],*(sys.argv[3:7]))
