"""Render a reviewed report appendix from existing public summaries only.

This script does not fit or score models. Run after report.py; original inputs
and every numerical result remain untouched.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import pandas as pd

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main(root):
    root=Path(root)
    report=root/'execution_report_zh.md'
    before=sha(report)
    text=report.read_text()
    assert '## 附记：终点概率' not in text
    replacements={
        '所有方法保持 Pooled 的退市叶曲线，使用同一合法恢复目标和原 96 棵树等权平均。':
        '本轮各对照组保持 Pooled 的退市叶曲线，组内共用合法恢复目标和原 96 棵树等权平均；Recent 支线和旧历史参照另列方向。',
        '零可用面板或不可观察动作精确回到 B。':
        '证据门控遇到零可用面板或不可观察动作时精确回到 B；固定全局更新对照不依赖证据激活。',
        '跨年合计 45 家独立公司、81 个公司年度。':
        '跨年合计 45 家不同公司、81 个公司年度。',
        '45 家开发公司的信息量和当前 CV 不稳定性':
        '45 家不同开发公司的信息量和当前 CV 不稳定性',
    }
    for old,new in replacements.items():
        assert old in text,old
        text=text.replace(old,new)
    scores=root/'compare/scores.csv'
    s=pd.read_csv(scores,dtype={'scope':str})
    part=s[s.scope.eq('2025')&s.months.isin([0,18])&s.state.isin(['S','R'])]
    methods=['B_Base','B_Global_h025','D_Strong','E_Strong']
    rows=[]
    for mo in (0,18):
        for state in ('S','R'):
            z=part[part.months.eq(mo)&part.state.eq(state)&part.method.isin(methods)].set_index('method').loc[methods]
            assert z.observed.nunique()==1 and z.companies.nunique()==1 and z.weeks.nunique()==1
            rows.append('| '+' | '.join([
                '完整可观察' if mo==0 else '18 自然月',
                state,str(int(z.companies.iloc[0])),str(int(z.weeks.iloc[0])),
                f'{z.observed.iloc[0]:.6f}',*[f'{z.loc[m,"prediction"]:.6f}' for m in methods]
            ])+' |')
    appendix=[
        '## 附记：终点概率、探索的不确定性和完整台账','',
        '下表沿用相同的公司内周平均和公司等权口径。完整曲线的终点依各周可观察随访而异，成熟窗口使用同一自然月定义；终点均值用于描述概率升降，不替代整条曲线的配对 IBS。','',
        '| 2025 窗口 | 状态 | 公司 | 周 | 观察比例 | B | 全局更新 | 普通 D | ER E |',
        '| --- | --- | --- | --- | --- | --- | --- | --- | --- |',
        *rows,'',
        '修正整体降低恢复概率并提高 S。在完整样本，终点恢复均值原已偏低、S 已偏高；18 个月成熟周样本的偏差方向相反。这是校准方向的描述线索，不能单凭终点均值解释 IBS。完整样本恢复项的交叉项实际为负，说明小幅更新沿积分损失方向有利，但实际步长的平方项超过收益；S 的交叉项为正。主文的直接二次分解和同周匹配积分是判断依据。','',
        'E06 的森林背景−同小步孤叶桥，在完整曲线上普通/ER 的差分别为 −0.00029371/−0.00027803，固定模型区间均低于零；加入门控重选后，区间上端分别为 +0.00000975/+0.00000100，均跨零。18 个月相应差为 +0.00020107/+0.00005381，不能声称背景替换在各期限都改善，也不能把它归为 ER 独有收益。','',
        '主实验使用近期 train 公司的整公司 bootstrap OOB 面板。共享切点、时间网格及旧全局候选选择的血缘限制完整保留，因此属于给定冻结动作的条件训练证据。两来源面板公司不重复，并不据此声称证据在统计上完全独立。','',
        '全套主实验与 E06 的最大精确二阶重构误差为 2.7755575615628914e−15。2024 主方向饱和、负结果、零步长、失败与重跑均保留。','',
        '实验总索引见 [完整实验台账](audit/experiment_inventory.json)。6 个机制实验共 8,937 条年度配置记录，对应 5,154 组不同开发预测评分；主实验 31 个、探索 18 个报告标签含共同对照，不能合计为 49 个独立方法。另有 298 个仅供门控重选区间使用的预测模型，新增森林训练为 0。','',
        '逐项候选账本保留在 er_action_results 的各年度 results/development_candidates.csv；其中零更新、失败边界和重复预测配置均保留。部署前 CV 见相邻 development_cv_summary.csv 和 development_cv_folds.csv，作业原始回执及运行时间见 audit/jobs 和探索目录 audit/jobs。','',
        'ZIP 完整复跑后，对参数、预测、逐周评分和汇总科学字段按原精度逐项核对；每次运行的锁哈希须分别对应各自真实锁文件，时间戳造成的锁哈希差异单列为收据元数据，不能当作预测变化。校验器首次将这一元数据列当作科学结果而失败，修订仅增加严格的两侧锁身份核验，原错误和日志保留；执行入口和所有建模源码没有改动。','',
        '本附记和范围用语由已有公开汇总复核生成，未据此重新选模型或参数。复跑校验详见 [逐项核验记录](audit/reproduction_check.json)；两侧锁身份校验代码为 audit/source_revisions/verify_reproduction_metadata_v2.py。',''
    ]
    text += '\n\n'+'\n'.join(appendix)
    inventory={'status':'passed','mechanism_experiments':6,'annual_candidate_configurations':8937,
        'distinct_development_predictions':5154,'main_report_labels':31,'exploration_report_labels':18,
        'bootstrap_only_models':298,'new_forests_trained':0,
        'main_protocol':'research/er_action/protocol.json','main_experiments':'research/er_action/experiment_registry.json',
        'exploration_protocol':'research/er_action_context/protocol.json',
        'experiments':[
            {'experiment_id':'E01','question':'固定同一动作的叶选择与合成规则','role':'main'},
            {'experiment_id':'E02','question':'配对动作收益与候选单独表现','role':'main'},
            {'experiment_id':'E03','question':'全局步长选择与合成收益分离','role':'main'},
            {'experiment_id':'E04','question':'连续与硬门控','role':'main'},
            {'experiment_id':'E05','question':'共享 Recent 方向的可更新机会','role':'main'},
            {'experiment_id':'E06','question':'OOB 森林背景与同小步孤叶桥','role':'post-main exploratory'}],
        'annual_candidates':[],'job_receipts':[],'failed_receipts':[]}
    for sub in ('','exploratory_context'):
        for y in (2023,2024,2025):
            p=root/sub/f'year_{y}/audit/development.json'
            d=json.loads(p.read_text())
            c=root/sub/f'year_{y}/results/development_candidates.csv'
            inventory['annual_candidates'].append({'experiment_group':sub or 'main','year':y,
                'configurations':d['candidate_count'],'distinct_predictions':d['unique_prediction_score_count'],
                'bootstrap_extra_models':d['bootstrap_extra_models'],'development_audit_sha256':sha(p),
                'candidate_table':str(Path('research/er_action_results')/c.relative_to(root)),'candidate_table_sha256':sha(c)})
        for p in sorted((root/sub/'audit/jobs').glob('*.json')):
            d=json.loads(p.read_text())
            record={'receipt':str(Path('research/er_action_compare')/p.relative_to(root)),'sha256':sha(p),**d}
            inventory['job_receipts'].append(record)
            if d.get('status')=='failed': inventory['failed_receipts'].append(record)
    assert sum(d['configurations'] for d in inventory['annual_candidates'])==8937
    assert sum(d['distinct_predictions'] for d in inventory['annual_candidates'])==5154
    assert sum(d['bootstrap_extra_models'] for d in inventory['annual_candidates'])==298
    with (root/'audit/experiment_inventory.json').open('x') as f:
        json.dump(inventory,f,indent=2,ensure_ascii=False)
    report.write_text(text)
    receipt={'status':'passed','reviewed_at_utc':datetime.now(timezone.utc).isoformat(),
        'review_only':True,'model_or_selection_changes':False,'generated_report_sha256':before,
        'reviewed_report_sha256':sha(report),'scores_sha256':sha(scores),
        'script_sha256':sha(__file__),'replacements':replacements,
        'scope':'Terminology review, existing endpoint mean table, uncertainty limits and ledger index only.'}
    with (root/'audit/report_review.json').open('x') as f:json.dump(receipt,f,indent=2,ensure_ascii=False)
    print('REPORT_REVIEW_PASSED',receipt['reviewed_report_sha256'])

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);main(p.parse_args().run)
