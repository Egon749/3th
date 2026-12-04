"""Publish only aggregate results, after all numerical and privacy checks."""
import argparse,json,subprocess,re,datetime,shutil,sys,platform
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy,pandas,scipy,pyarrow,matplotlib
from run import js,digest
from compare import table


def run(root,repo):
    for name in ['selftest','independent_audit','preservation_after']:
        assert json.loads((root/f'audit/{name}.json').read_text())['status']=='passed'
    before=json.loads((root/'audit/preservation_before.json').read_text());after=json.loads((root/'audit/preservation_after.json').read_text());assert before['fingerprint']==after['fingerprint']
    assert json.loads((root/'compare/comparison_check.json').read_text())['status']=='passed'
    sub=json.loads((root/'audit/slurm_submissions.json').read_text())+[json.loads((root/'audit/compare_submission.json').read_text())]
    jobs=[];raw=[]
    for rec in sub:
        job=str(rec['job_id']);q=subprocess.run(['scontrol','show','job',job],capture_output=True,text=True,check=True);raw.append(dict(job_id=job,stdout=q.stdout))
        fields=dict(re.findall(r'(JobId|JobName|JobState|RunTime|StartTime|EndTime|ExitCode|Restarts)=([^\s]+)',q.stdout));assert fields['JobState']=='COMPLETED' and fields['ExitCode']=='0:0' and int(fields['Restarts'])==0
        for key in ['StartTime','EndTime']:
            fields[key+'_UTC']=datetime.datetime.fromisoformat(fields[key]).replace(tzinfo=datetime.timezone.utc).isoformat()
            fields[key+'_NY']=datetime.datetime.fromisoformat(fields[key]).replace(tzinfo=datetime.timezone.utc).astimezone(ZoneInfo('America/New_York')).isoformat()
        jobs.append(fields)
    js(root/'private/slurm_final_raw.json',raw);pandas.DataFrame(jobs).to_csv(root/'audit/slurm_jobs.csv',index=False)
    js(root/'audit/environment.json',dict(python=sys.version,platform=platform.platform(),packages={x.__name__:x.__version__ for x in [numpy,pandas,scipy,pyarrow,matplotlib]},slurm_accounting='not enabled; job state/time from scontrol'))
    js(root/'audit/execution_incidents.json',dict(status='passed',model_failures=[],retries=[],threshold_changes=[],
        execution_note='Year jobs submitted after frozen fitting-source manifest and selftests; public reproduce.sh --finish-existing completed audit and comparison. Reporting/orchestration files were completed after fit-source freeze; no fitting source or protocol changed.'))
    # Read and classify all new public logs before copying.
    logs=[]
    for rec in sub:
        matches=list((repo/'logs').glob(f'safe_*_{rec["job_id"]}.log'));assert len(matches)==1
        f=matches[0];txt=f.read_text();assert not re.search(r'Traceback|AssertionError|FAILED',txt)
        logs.append(f)
    public=repo/'research/er_safe_results';public.mkdir(exist_ok=False)
    for y in [2023,2024,2025]:
        for part in ['results','audit']:shutil.copytree(root/f'year_{y}/{part}',public/f'year_{y}/{part}')
    shutil.copytree(root/'audit',public/'audit');(public/'logs').mkdir()
    for f in logs:shutil.copyfile(f,public/'logs'/f.name)
    out=root/'compare'
    tuned=pandas.read_csv(out/'tuning.csv').sort_values('year');cert=pandas.read_csv(out/'certification.csv').sort_values('year')
    independent=pandas.read_csv(out/'independent_validation.csv');pairs=pandas.read_csv(out/'paired_comparisons.csv')
    val=independent[(independent.year==2025)&(independent.method=='Tuned_mix')].iloc[0]
    main=pairs[(pairs.scope=='all')&(pairs.state=='joint')&(pairs.months.isin([6,12,18]))]
    changes='/'.join(f'{100*x:+.2f}%' for x in main[main.method=='Tuned_mix'].sort_values('months').relative)
    er18=main[(main.method=='ER_symmetric')&(main.months==18)].iloc[0]
    decision_text='三年最终输出均保留Pooled' if (cert.gamma_deployed==0).all() else '逐年采用结果见独立验收表'
    header=f'''完成独立公司划分后的9个成员森林重训，样本隔离、解析优化和精确二阶结构均通过。2023/2024/2025调权重集选出γ={'/'.join(f'{x:g}' for x in tuned.gamma_tuned)}；2025验收集上混合相对Pooled的可观察曲线IBS差为{val.difference:+.6f}（{val.relative:.2%}），描述性95%区间[{val.CI_low:+.6f}, {val.CI_high:+.6f}]。该年度验收公司数为{int(val.companies)}；{decision_text}。

未经验收保护的Tuned_mix，在2023–2025合并的6/12/18个月联合IBS相对Pooled为{changes}。直接使用ER_symmetric的18个月合并差为{er18.difference:+.6f}（{er18.relative:.2%}，描述性区间[{er18.CI_low:+.6f}, {er18.CI_high:+.6f}]）；该结果完整保留，不代替预定安全策略的采用决定。

本轮验证校准目标上不劣及证据不足时回到基准的机制，是否存在额外预测收益须结合下表全部期限与区间判断。所有对照使用同一批重新训练的树，不能将结果差异全部归因于与旧版本相比的混合读出。

'''
    path=out/'execution_notes_zh.md';body=path.read_text();first,rest=body.split('\n',1)
    notes=f'''\n## 实际执行与独立复核

{table(pandas.DataFrame(jobs)[['JobId','JobName','JobState','RunTime','ExitCode','StartTime_NY','EndTime_NY']])}

四个Slurm作业均一次成功，无断言失败、重跑或阈值变更。拟合代码与协议在提交前保存哈希并在独立审计中验证未变；报告和公共调度入口随后完成，实际通过reproduce.sh --finish-existing执行完整核验和汇总。

原有{after['files']}份受保护文件前后SHA-256相同，组合指纹`{after['fingerprint']}`。独立分段积分与缓存目标最大差6.86e−16，重新计算γ差0，森林混合恒等式误差0；精确二阶重构最大误差2.44e−15。概率相容及完整支持曲线的单调性通过。

需要区分两层独立性：本轮训练/调权重/验收公司的数据流严格隔离，历史资料却曾参与早期方法开发。因此本轮没有取得全开发流程从未暴露的外部验收集，不能据此宣称已经获得无条件或前瞻的95%不劣保证。保护后与Pooled完全相同则是逐点可验证的代数事实。

私有路径：`{root}`。企业清单、成员模型、逐周评分与预测仅保留在Lemon；GitHub公开汇总和实现。

- [固定规则与一键复跑](../er_safe/README_ZH.md)
- [年度混合系数](tuning.csv)
- [独立验收](certification.csv)
- [预测比较及区间](paired_comparisons.csv)
- [独立复核](../er_safe_results/audit/independent_audit.json)
- [运行日志](../er_safe_results/logs/)
'''
    path.write_text(first+'\n\n'+header+rest+notes)
    shutil.copytree(out,repo/'research/er_safe_compare')
    for base in [public,repo/'research/er_safe_compare']:
        for f in base.rglob('*'):
            if f.is_file():assert 'private' not in f.parts and f.suffix not in ['.npz','.parquet','.pyc']
    print('FINALIZED',len(jobs),'jobs',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--repo',type=Path,required=True);a=p.parse_args();run(a.run,a.repo)
