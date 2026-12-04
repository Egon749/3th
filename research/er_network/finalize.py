"""Publish aggregate outputs only. No company data or models are copied."""
import argparse,shutil,json,hashlib
from pathlib import Path
import pandas as pd
from compare import mdtable
from run import js,digest

def run(root,repo):
    c=root/'compare_attempt2';assert json.loads((c/'comparison_check.json').read_text())['status']=='passed'
    a=json.loads((root/'audit/independent_audit.json').read_text());assert a['status']=='passed'
    before=json.loads((root/'audit/preservation_before.json').read_text());after=json.loads((root/'audit/preservation_after.json').read_text());assert before['fingerprint']==after['fingerprint']
    jobs=pd.read_csv(root/'audit/slurm_jobs.csv');d=pd.read_csv(c/'paired_comparisons.csv');sc=pd.read_csv(c/'scores.csv');ign=pd.read_csv(c/'ignorance_diagnostics.csv')
    heading='''# 固定森林分层 ER 网络：执行与结果

**本版实现了真实 ER 质量合成、零事件的祖先回退，并保持竞争风险相容与精确二阶分解；预测效果没有改善。** 2023–2025 合并，相对相同网格的 Pooled_AJ，6、12、18 自然月联合 IBS 分别增加 5.98%、11.03%、15.99%，对应差的 95% 配对区间均为正。相对等权 Linear_Hierarchical 也分别增加 4.01%、9.07%、13.38%。本轮结果不支持用这版网络替换现有模型。

180 日，评价路由上公司等权的叶层祖先权重为 99.25%、99.61%、99.52%。ER 的联合 IBS 仅比 Root_AJ 低约 0.5%–0.6%，与过强祖先回退的表现一致。这里多数叶层模块的可靠度并非零：576 个叶层模块中仅 2 个 r=0。主要现象是小样本下候选损失差相对于预定 epsilon 很小，质量大量保留在含祖先的集合，而本版读出把这类质量全部交给祖先。不能据此断言所有 ER 网络都无效，也不能在看过这些结果后修改本轮参数重新择优。

对 (150,180] 日，近期候选退市转移为零、祖先为正的叶分别有 452、419、431 个，融合后均保留正退市转移。这说明零事件没有逻辑否决其他来源的风险；**它没有带来更好的概率校准**。例如合并 6 个月退市 O/E 为 ER 3.169、Pooled_AJ 2.716，恢复 O/E 为 ER 0.640、Pooled_AJ 0.742。叶数包含相关树，不是独立企业或独立事件数。

![联合 IBS 与叶层来源权重](comparison.png)
'''
    original=(c/'execution_notes_zh.md').read_text();original=original.split('\n',1)[1]
    notes='''
## 执行、失败与独立复核

三个拟合作业全部一次完成，没有断言失败，没有放宽阈值，没有重训森林或根据结果调参。2943 首次汇总在数值表完成后，因 Markdown 可选依赖 tabulate 缺失退出；保留失败日志与原输出，改为无额外依赖的 Markdown 格式化器，2944 在新目录重跑汇总。独立审计确认八份数值 CSV 逐字节相同，模型和评分没有重跑。

准备时曾尝试将上一轮 Lemon 源码快照当 Git 仓库克隆；该目录不含 .git，命令失败，随后从 Oliver 干净检出复制源码到新目录。Slurm accounting 服务未启用，作业状态与时间使用 scontrol 记录，没有伪造资源使用数据。下表明确给出 America/New_York 时间；原始 UTC 时间也保存在 CSV。

'''+mdtable(jobs[['JobId','JobName','JobState','RunTime','ExitCode','StartTime_NY','EndTime_NY']])+f'''

运行前后 {after['files']:,} 份受保护旧文件的 SHA-256 全部一致，组合指纹 `{after['fingerprint']}`。模型核心、角色划分与 protocol 文件哈希在拟合后复核未变。

独立复核用另一种未归一化 ER 代数式，重新计算 2024 年 seed=17、tree=0、node=4（祖先 node=1）的 244 份证据质量；最大质量差 {a['independent_branch']['max_beta_error']:.3g}，CIF 差 {a['independent_branch']['max_CIF_error']:.3g}。全部叶各自支持范围的概率和最大误差 {a['max_full_supported_probability_sum_error']:.3g}，质量到来源权重读出最大误差 {a['max_mass_readout_error']:.3g}。相同三状态条件概率混合的幂等性也通过。

## 数值无知度诊断

下表是未按路由加权的叶分布；`mean_Theta_mass` 仅指原始完整集合 {{N,O,A}} 的质量，无支持来源移除时当前框架还可能是它的子集。它与公司等权的局部祖先权重不是同一个统计量。

'''+mdtable(ign)+'''

## 可复算交付

- [数学规则与复跑说明](../er_network/README_ZH.md)
- [冻结配置](../er_network/protocol.json)
- [全部分项评分与 O/E](scores.csv)
- [全部配对差与区间](paired_comparisons.csv)
- [零事件支持分档](zero_event_support_bands.csv)
- [独立复核](../er_network_results/audit/independent_audit.json)
- [失败及成功日志](../er_network_results/logs/)

Lemon 私有运行目录：`/home/lemon/LLMworkspace/fdrsf_er_network_v1_20261204/run`。完整风险集、逐公司周评分、预测、模型系数与证据质量留在那里；公开包只能独立运行构造自检，完整实证重跑需要这些授权私有输入。没有验证本轮构造具有更好的泛化误差或统计置信覆盖。
'''
    (c/'execution_notes_zh.md').write_text(heading+original+'\n'+notes)
    public=repo/'research/er_network_results';public.mkdir(exist_ok=False)
    for y in [2023,2024,2025]:
        for group in ['results','audit']:shutil.copytree(root/f'year_{y}/{group}',public/f'year_{y}/{group}')
    (public/'audit').mkdir();names=['selftest.json','preservation_before.json','preservation_after.json','code_before_fit.json','setup_incidents.json','slurm_submissions.json','compare_submission.json','compare_retry.json','slurm_jobs.csv','independent_audit.json','independent_audit.log','environment.json']
    for name in names:shutil.copy(root/'audit'/name,public/'audit'/name)
    (public/'logs').mkdir()
    for f in (repo/'logs').glob('er_*'):shutil.copy(f,public/'logs'/f.name)
    shutil.copytree(c,repo/'research/er_network_compare')
    # Old failed tables are identical and retained privately; publish their hashes and failure log.
    js(public/'audit/failed_compare_retained.json',dict(job_id=2943,private_output='run/compare',new_output='run/compare_attempt2',tables={f.name:digest(f) for f in (root/'compare').glob('*.csv')},numeric_tables_identical=True))
    files=list(public.rglob('*'))+list((repo/'research/er_network_compare').rglob('*'))
    for f in files:
        if f.is_file():assert 'private' not in f.parts and f.suffix not in ['.npz','.parquet'] and 'delisting_types.csv'!=f.name
    print('PUBLIC',sum(f.is_file() for f in files),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--repo',type=Path,required=True);a=p.parse_args();run(a.run,a.repo)
