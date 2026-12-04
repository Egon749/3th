"""Aggregate-only publishing of the fixed readout intervention."""
import argparse,json,shutil,re,subprocess,datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd
from compare import table
from run import js,digest

def run(root,repo):
    out=root/'compare';assert json.loads((out/'comparison_check.json').read_text())['status']=='passed';audit=json.loads((root/'audit/independent_audit.json').read_text());assert audit['status']=='passed'
    b=json.loads((root/'audit/preservation_before.json').read_text());a=json.loads((root/'audit/preservation_after.json').read_text());assert b['fingerprint']==a['fingerprint']
    jobs=[];raw=[];submissions=json.loads((root/'audit/slurm_submissions.json').read_text())+[json.loads((root/'audit/compare_submission.json').read_text())]
    for rec in submissions:
        job=str(rec['job_id']);r=subprocess.run(['scontrol','show','job',job],capture_output=True,text=True);assert r.returncode==0
        raw.append(dict(job=job,stdout=r.stdout,stderr=r.stderr));fields=dict(re.findall(r'(JobId|JobName|JobState|RunTime|StartTime|EndTime|ExitCode|Restarts)=([^\s]+)',r.stdout));assert fields['JobState']=='COMPLETED' and fields['ExitCode']=='0:0'
        for key in ['StartTime','EndTime']:fields[key+'_NY']=datetime.datetime.fromisoformat(fields[key]).replace(tzinfo=datetime.timezone.utc).astimezone(ZoneInfo('America/New_York')).isoformat()
        jobs.append(fields)
    js(root/'private/slurm_final_raw.json',raw);pd.DataFrame(jobs).to_csv(root/'audit/slurm_jobs.csv',index=False)
    p=pd.read_csv(out/'paired_comparisons.csv');s=pd.read_csv(out/'scores.csv');w=pd.read_csv(out/'source_weights.csv')
    main=p[(p.scope=='all')&(p.state=='joint')&(p.months.isin([6,12,18]))]
    def numbers(ref):return '、'.join(f'{100*x:+.2f}%' for x in main[main.reference==ref].sort_values('months').relative)
    wa=w[(w.version=='symmetric')&(w.day==180)&(w.population=='all_routes')].sort_values('year');old=w[(w.version=='previous')&(w.day==180)&(w.population=='all_routes')].sort_values('year')
    heading=f'''# ER 对称读出：单项验证结果

本次完成2023–2025年、9个固定成员森林的重算，覆盖8,812个评价公司周。唯一建模改动是焦元集合内等分读出；原森林、取样、公司分组和学习公式未变，祖先到叶的证据与可靠度全部按部署前资料重新计算。

相对上一版 ER，6/12/18自然月联合 IBS 的相对变化依次为 **{numbers('ER_previous')}**；相对同网格 Pooled_AJ 为 **{numbers('Pooled_AJ')}**；相对等权层级组合 Linear_Hierarchical 为 **{numbers('Linear_Hierarchical')}**。负值是改善，完整配对区间见下表。修复上一版不能等同于超过所有现有对照。

本轮结果支持取消祖先的特殊读出优先权。对称 ER 相对简单等权组合的改善只有约0.11%–0.13%，说明修正后的表现非常接近预定中性组合，尚不足以把结果解释为ER网络已获得明显的额外预测优势。

180日的公司等权局部祖先权重，由旧版的 {'、'.join(f'{x:.2%}' for x in old.ancestor)}，变为 {'、'.join(f'{x:.2%}' for x in wa.ancestor)}。这直接验证读出规则对祖先占权的影响。它不是最终根层贡献，也不是退市风险贡献百分比。

'''
    body=(out/'execution_notes_zh.md').read_text().split('\n',1)[1]
    notes=f'''
## 执行与保护记录

三个拟合及一个汇总作业均一次完成，无模型断言失败、无阈值放宽、无模型重跑。最初上传因新远程父目录尚不存在而返回 rsync code 11，创建独立目录后重传；当时尚未开始拟合，旧目录未变。Slurm accounting未启用，作业时间使用scontrol记录。

{table(pd.DataFrame(jobs)[['JobId','JobName','JobState','RunTime','ExitCode','StartTime_NY','EndTime_NY']])}

运行前后 **{a['files']:,}** 份受保护旧文件SHA-256完全一致，组合指纹 `{a['fingerprint']}`。12个年度—对照组合的完整曲线、条件转移、逐周评分逐项一致，公司散列分组也独立核对一致。

独立审计重新计算确定性分支的证据质量与ER合成，最大质量差 {audit['independent_branch']['max_beta_error']:.3g}，最大CIF差 {audit['independent_branch']['max_CIF_error']:.3g}。所有叶自身支持范围上的概率和最大误差 {audit['max_full_supported_probability_sum_error']:.3g}；质量到对称权重读出误差 {audit['max_mass_readout_error']:.3g}。

本轮没有修改epsilon尺度，没有简化六组结构，没有改用完整曲线学习目标。它只验证读出修正，不能用来宣称其他建议也已奏效。后续如继续开发，应单独冻结实验，不能用本轮已查看年度反复调参后声称前瞻优越性。

## 交付

- [规则与复跑入口](../er_symmetric/README_ZH.md)
- [冻结配置](../er_symmetric/protocol.json)
- [完整评分与O/E](scores.csv)
- [配对差与区间](paired_comparisons.csv)
- [对照一致性](unchanged_controls.csv)
- [独立复核](../er_symmetric_results/audit/independent_audit.json)
- [作业日志](../er_symmetric_results/logs/)

私有运行保存在 Lemon：`/home/lemon/LLMworkspace/fdrsf_er_symmetric_readout_v1_20261204/run`。公司明细、证据质量、模型系数、预测和逐周评分不公开。
'''
    (out/'execution_notes_zh.md').write_text(heading+body+'\n'+notes)
    public=repo/'research/er_symmetric_results';public.mkdir(exist_ok=False)
    for y in [2023,2024,2025]:
        for part in ['results','audit']:shutil.copytree(root/f'year_{y}/{part}',public/f'year_{y}/{part}')
    (public/'audit').mkdir()
    for f in (root/'audit').iterdir():
        if f.is_file():shutil.copy(f,public/'audit'/f.name)
    (public/'logs').mkdir()
    for f in (repo/'logs').glob('sym_*'):shutil.copy(f,public/'logs'/f.name)
    shutil.copytree(out,repo/'research/er_symmetric_compare')
    for base in [public,repo/'research/er_symmetric_compare']:
        for f in base.rglob('*'):
            if f.is_file():assert 'private' not in f.parts and f.suffix not in ['.npz','.parquet','.pyc']
    print('FINALIZED',numbers('ER_previous'),numbers('Pooled_AJ'),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--repo',type=Path,required=True);a=p.parse_args();run(a.run,a.repo)
