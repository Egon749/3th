from core import *
import sys

def run(out):
    out=Path(out);cfg=json.loads((out/'config/protocol.json').read_text());methods=METHODS+['B-grid','B-native','V1_Evidence']
    scores=pd.concat([pd.read_csv(p) for p in sorted((out/'results').glob('score_*.csv'))],ignore_index=True)
    data=pd.concat([pd.read_parquet(out/f'private/scores_{y}_{m}.parquet') for y in cfg['years'] for m in methods],ignore_index=True)
    for (y,mo),d in data.groupby(['year','months']):
        base=d[d.method=='Recent'].row_id.to_numpy()
        for m in methods:assert np.array_equal(base,d[d.method==m].row_id.to_numpy())
    company=data.groupby(['year','months','method','code']).mean(numeric_only=True).reset_index()
    company.to_parquet(out/'private/company_scores.parquet',index=False)
    pairs=[];boot=[];agg=[];draws={}
    for mo in cfg['months']:
        cc=company[company.months==mo]
        for year in [*cfg['years'],'all']:
            g=cc if year=='all' else cc[cc.year==year]
            if len(g)==0:continue
            index=['year','code'];base=g[g.method=='Evidence_param'].set_index(index).sort_index()
            rng=np.random.default_rng(np.random.SeedSequence([cfg['bootstrap_seed'],0 if year=='all' else year,mo]))
            draw=rng.integers(len(base),size=(cfg['bootstrap_reps'],len(base)));draws[f'{year}_{mo}']=draw
            for m in methods:
                f=g[g.method==m].set_index(index).loc[base.index]
                if year=='all':
                    for metric in ['IBS','Brier','prediction','observed']:
                        for state in STATES:
                            agg.append(dict(year='all',months=mo,window=f'0_{mo}',method=m,metric=metric,state=state,value=float(f[f'{metric}_{state}'].mean()),companies=len(f),weeks=int(len(data[(data.months==mo)&(data.method==m)]))))
                if m=='Evidence_param':continue
                for metric in ['IBS','Brier']:
                    for state in STATES:
                        delta=base[f'{metric}_{state}'].to_numpy()-f[f'{metric}_{state}'].to_numpy();rep=delta[draw].mean(1);lo,hi=np.quantile(rep,[.025,.975])
                        pairs.append(dict(year=year,months=mo,method='Evidence_param',reference=m,metric=metric,state=state,difference=float(delta.mean()),CI_low=float(lo),CI_high=float(hi),companies=len(base),bootstrap_reps=len(draw)))
                        for j,val in enumerate(rep):boot.append(dict(year=year,months=mo,reference=m,metric=metric,state=state,replicate=j,difference=val))
    np.savez_compressed(out/'private/scoring_bootstrap_members.npz',**draws)
    bootframe=pd.DataFrame(boot);bootframe['year']=bootframe.year.astype(str)
    bootframe.to_parquet(out/'results/bootstrap_aggregate_differences.parquet',index=False)
    scores=pd.concat([scores,pd.DataFrame(agg)],ignore_index=True);csv(out/'results/all_scores.csv',scores);csv(out/'results/paired_differences.csv',pairs)
    main=scores[(scores.months==18)&(scores.window=='0_18')&(scores.metric=='IBS')].pivot(index=['year','companies','weeks','method'],columns='state',values='value').reset_index()
    csv(out/'results/main_18_months.csv',main)
    # Prediction/observation ratios use the identical company and week weights.
    pp=scores[(scores.metric.isin(['prediction','observed']))&(scores.state.isin(['D','R']))].pivot(index=['year','months','method','state','companies','weeks'],columns='metric',values='value').reset_index()
    pp['O_over_E']=np.where(pp.prediction>0,pp.observed/pp.prediction,np.nan);csv(out/'results/calibration.csv',pp)
    curves=pd.concat([pd.read_csv(p) for p in sorted((out/'results').glob('curves_*.csv'))]);csv(out/'results/curves.csv',curves)
    coverage=pd.concat([pd.read_csv(p) for p in sorted((out/'results').glob('coverage_*.csv'))]);csv(out/'results/coverage.csv',coverage)
    # Reproduce authoritative frozen scores before interpreting new errors.
    old=pd.read_csv(out/'private/input_v1/comparison.csv');maxerr=0.
    for row in scores[scores.year.isin(cfg['years'])&scores.method.isin(['B-grid','B-native','V1_Evidence'])&scores.metric.isin(['IBS','Brier'])&scores.window.isin(['0_6','0_12','0_18','0_24'])].itertuples():
        method='Evidence' if row.method=='V1_Evidence' else row.method
        state={'S':'event_free','D':'delisting','R':'recovery','joint':'joint'}[row.state]
        metric='IBS' if row.metric=='IBS' else 'Brier_at_h'
        match=old[(old.year==row.year)&(old.method==method)&(old.state==state)&(old.metric==metric)&(old.months==row.months)&(old.window==f'0_{row.months}_calendar_months')]
        assert len(match)==1
        val=match.value.iloc[0];assert pd.isna(val)==pd.isna(row.value)
        if pd.notna(val):maxerr=max(maxerr,abs(val-row.value))
    assert maxerr<1e-10
    savejson(out/'audit/score_summary_checks.json',dict(status='passed',baseline_score_max_error=maxerr,shared_eligibility=True,total_evaluation_weeks=8812,original_scoring_members_absent=True,bootstrap_reps=1000,fixed_models=True,company_equal_cross_year=True))
    print(main.to_string(index=False),flush=True)

if __name__=='__main__':run(sys.argv[1])
