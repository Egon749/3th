"""Apply the supplied step-2 decision rules to verified aggregate outputs only."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import pandas as pd


def read(path):
    return json.loads(path.read_text())


def table(frame, floatfmt='.6f'):
    try:
        return frame.to_markdown(index=False, floatfmt=floatfmt)
    except ImportError:
        return '```\n' + frame.to_string(index=False, float_format=lambda x:format(x, floatfmt)) + '\n```'


def write_json(path, value):
    with path.open('x') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def main(root):
    r = root / 'repo/research'
    out = r / 'step2_compare'
    pre = read(root / 'audit/pre_run.json')
    assert hashlib.sha256((r / 'README_ZH.md').read_bytes()).hexdigest() == pre['rules_sha256']
    selftest = read(r / 'step2_selftest/solver_selftest.json')
    regression = read(r / 'step2_regression/regression_check.json')
    assert selftest['status'] == regression['status'] == 'passed'
    assert read(out / 'phase_report.json')['status'] == 'passed'
    preserved = read(root / 'audit/input_preservation.json')
    assert preserved['status'] == 'passed'
    slurm = read(root / 'audit/slurm_final.json')
    assert slurm['status'] == 'completed' and slurm['failure'] is None
    checks = []; a_tables = []; ratios = []; factors = []
    for variant in ['leaf','shift','season']:
        run = r / ('step2_' + variant)
        for filename in ['verification.json','score_summary_checks.json','full_entrypoint.json']:
            item = read(run / 'audit' / filename)
            assert item['status'] == 'passed', (variant,filename)
        obj = pd.read_csv(run / 'results/objective_checks.csv')
        assert obj.year.tolist() == [2023,2024,2025]
        assert (obj.min_objective_advantage_over_simple_points >= -1e-9).all()
        structural = pd.read_csv(run / 'results/structural_verification.csv')
        checks.append(dict(variant=variant, status='passed',
                           min_objective_advantage=float(obj.min_objective_advantage_over_simple_points.min()),
                           max_reconstruction_error=float(structural.reconstruction_error.max()),
                           max_probability_sum_error=float(structural.max_sum_error.max()),
                           min_probability=float(structural.min_probability.min()),
                           min_CIF_increment=float(structural.min_CIF_increment.min()),
                           q_max=int(structural.q_max.max())))
        if variant in ['leaf','shift']:
            a = pd.read_csv(run / 'results/effective_coefficient_leaf_summary.csv')
            a.insert(0,'run',variant);a_tables.append(a)
        for year in [2023,2024,2025]:
            fit = read(run / f'audit/fit_{year}.json')
            if variant == 'shift':
                ratios.append(dict(year=year,delisting=fit['recent_over_old_rate_ratio_delisting'],
                                   recovery=fit['recent_over_old_rate_ratio_recovery']))
            if variant == 'season':
                assert fit['season_floor'] == .01
                for month,(d,v) in enumerate(zip(fit['season_factor_delisting'],fit['season_factor_recovery']),1):
                    factors.append(dict(year=year,calendar_month=month,delisting_factor=d,recovery_factor=v))
    pairs = pd.read_csv(out / 'phase_compare_pairs.csv', dtype={'year':str})
    scores = pd.read_csv(out / 'phase_scores.csv', dtype={'year':str})
    calibration = pd.read_csv(out / 'phase_calibration.csv', dtype={'year':str})
    joint = pairs[(pairs.phase=='all') & (pairs.state=='joint')]
    all_years = joint[joint.year=='all']
    primary = all_years[(all_years.method=='leaf:Evidence_param') & all_years.months.isin([6,12,18])].copy()
    assert len(primary)==6
    score = scores[(scores.year=='all') & (scores.phase=='all') & (scores.state=='joint')]
    a1 = [];a2 = []
    for months in [6,12,18]:
        base = score[(score.months==months) & score.method.isin(['allg:Recent','allg:Pooled'])].set_index('method')
        assert len(base)==2
        best = min(['allg:Recent','allg:Pooled'],key=lambda m:float(base.loc[m,'company']))
        match = primary[(primary.months==months)&(primary.reference==best)].iloc[0]
        a1.append(dict(months=months,lower_IBS_reference=best,reference_IBS=float(base.loc[best,'company']),
                       difference=float(match.difference),CI_low=float(match.CI_low),CI_high=float(match.CI_high),
                       passed=bool(match.CI_low<=0)))
        if months in [12,18]:
            match = primary[(primary.months==months)&(primary.reference=='allg:Pooled')].iloc[0]
            a2.append(dict(months=months,difference=float(match.difference),CI_low=float(match.CI_low),
                           CI_high=float(match.CI_high),passed=bool(match.CI_high<0)))
    A1=all(x['passed'] for x in a1);A2=all(x['passed'] for x in a2)
    main_conclusion = 'A1 与 A2 同时满足；按预定规则可写“按相容度自动调整借用有效”。' if A1 and A2 else 'A1 与 A2 未同时满足；按预定规则不能写“按相容度自动调整借用有效”。'
    def contrasts(frame):
        frame=frame.copy();frame['pair']=frame.method+' − '+frame.reference;frame['relative_pct']=100*frame.relative
        return frame[['months','pair','difference','relative_pct','CI_low','CI_high','companies']]
    secondary=all_years[all_years.method.str.startswith('shift:') & all_years.months.isin([6,12,18])]
    season=all_years[all_years.method.str.startswith('season:') & all_years.months.isin([6,12,18])]
    season_primary=season[(season.months==6)&(season.method=='season:Pooled')&(season.reference=='allg:Pooled')].iloc[0]
    seasonal_pass=bool(season_primary.CI_high<0)
    oe=calibration[(calibration.year=='all')&(calibration.months==6)&(calibration.state=='R')&calibration.phase.isin(['6-9','9-12'])&calibration.method.isin(['allg:Pooled','season:Pooled','allg:Recent','season:Recent','allg:Evidence_param','season:Evidence_param'])]
    oe=oe[['phase','method','observed_company','predicted_company','O_over_E_company','companies','weeks']]
    at=pd.concat(a_tables,ignore_index=True)
    a_cols=['run','year','leaves','rho_old','mean_a','median_a','p10','p90','fraction_a_zero','fraction_a_below_0_1','fraction_a_below_half_rho','fraction_at_rho']
    annual=joint[joint.year!='all'];annual.to_csv(out/'annual_joint_pairs.csv',index=False,float_format='%.17g')
    at.to_csv(out/'leaf_a_by_year.csv',index=False,float_format='%.17g')
    pd.DataFrame(ratios).to_csv(out/'shift_ratios_by_year.csv',index=False,float_format='%.17g')
    pd.DataFrame(factors).to_csv(out/'season_factors_by_year.csv',index=False,float_format='%.17g')
    jobs=[]
    for item in read(root/'audit/job_submission.json')['jobs']:
        s=slurm['jobs'][item['job_id']]
        jobs.append(dict(variant=item['variant'],job_id=item['job_id'],state=s['JobState'],exit_code=s['ExitCode'],
                         runtime=s['RunTime'],start_UTC=s['StartTime'],end_UTC=s['EndTime'],
                         start_New_York=pd.Timestamp(s['StartTime'],tz='UTC').tz_convert('America/New_York').isoformat(),
                         end_New_York=pd.Timestamp(s['EndTime'],tz='UTC').tz_convert('America/New_York').isoformat()))
    decision=dict(A1=A1,A2=A2,both=A1 and A2,A1_by_horizon=a1,A2_by_horizon=a2,
                  season_primary_passed=seasonal_pass,
                  season_primary={k:float(season_primary[k]) for k in ['difference','relative','CI_low','CI_high']},
                  scope='pre-specified pooled years, all phases, joint company-equal IBS',
                  additional_methods=False,rho_search=False)
    write_json(out/'predefined_decisions.json',decision)
    write_json(out/'required_checks.json',dict(status='passed',selftest='passed',regression='passed',checks=checks,
                                              frozen_inputs_unchanged=67,protected_files_unchanged=preserved['protected_files'],
                                              oracle_check_used=False))
    write_json(out/'slurm_job_records.json',dict(jobs=jobs,failures=[],reruns=[],deviations=[]))
    for name in ['pre_run.json','frozen_inputs_before.json','frozen_inputs_after.json','input_preservation.json','job_submission.json']:
        shutil.copyfile(root/'audit'/name,out/name)
    population=score[score.method=='allg:Recent'][['months','companies','weeks']]
    unusual=contrasts(joint[(joint.year=='2025')&(joint.months==18)])
    tail=contrasts(all_years[all_years.months==24])
    text=f'''# FD-RSF 第 2 步：固定三个对照的执行结果

基线提交 `{pre['base_commit']}`；补丁 SHA-256 `{pre['patch_sha256']}`。原补丁通过哈希核对和 `git apply --check`，数值代码与预先写好的判断规则均未修改。

## 1. 主检验

**{main_conclusion}** A1：{'满足' if A1 else '未满足'}；A2：{'满足' if A2 else '未满足'}。只按 README 第 2 步的规则判定，不用次要、季节、分年度或 24 个月结果替代主检验。

以下均为全部年度、全部相位、公司等权联合 IBS。差 = 前者 − 后者，负值较好；relative_pct 是相对参照 IBS 的百分比。区间为固定模型、公司重采样 1,000 次的配对 95% 区间，种子 20261202。

{table(contrasts(primary))}

A1 逐期限选用 Recent 与 Pooled 中联合 IBS 点估计较低的参照，检验区间下限 ≤ 0：

{table(pd.DataFrame(a1))}

A2 检验 12、18 个月相对 Pooled 的区间上限 < 0：

{table(pd.DataFrame(a2))}

## 2. 叶层面 a 与时期风险比

a 是本次固定叶似然下的有效借用系数，ρ 保持冻结；两者不解释为来源“正确的百分比”。fraction 列是叶比例，未用评价结局重新选择 a 或 ρ。沿用核验代码的数值口径：fraction_a_zero 指 a < 1e−12，fraction_at_rho 指 |a−ρ| < 1e−10。2025 年 leaf 的 a 中位数为 1.34255e−9，表内六位小数显示为 0，不代表精确为零。

{table(at[a_cols])}

shift 每个部署年仅从训练期资料估计退市、恢复各一个近期/旧期风险比，原旧期暴露除以该比值：

{table(pd.DataFrame(ratios))}

## 3. 次要检验：时期偏移

以下三项均按预先指定的期限和参照报告，不改变主结论。

{table(contrasts(secondary))}

## 4. 季节

主指标 `season:Pooled − allg:Pooled` 的 6 个月联合 IBS 差为 {season_primary.difference:.6f}，95% 区间 [{season_primary.CI_low:.6f}, {season_primary.CI_high:.6f}]；按区间上限 < 0 的规则，{'满足改善条件' if seasonal_pass else '未满足改善条件'}。Pooled 的 12、18 个月及 Recent、Evidence 的同类对比一并保留：

{table(contrasts(season))}

6 个月恢复 O/E 的指定相位对比（O/E = 公司等权观测概率 / 公司等权预测概率）：

{table(oe)}

各年两种原因的 12 个日历月因子；按原补丁归一后施加 1% 下限，未更改下限：

{table(pd.DataFrame(factors))}

季节映射采用补丁固定的 landmark 月份及 30 日区间中点近似，不是逐条记录按精确日历日重新切分。季节模型的 q≤2 分解核验分别固定 12 个 landmark 月份；不据此新增对“把月份也作为一个输入后”的总体交互阶数主张。

## 5. 成熟样本与附表

{table(population)}

24 个月仅覆盖 2023、2024 年；2025 年无成熟 24 个月评分。以下 24 个月结果作为单独补充，不参与 A1/A2：

{table(tail)}

2025 年 18 个月只有 201 个成熟公司周、52 家公司；其中 0–3 相位 45 周、9–12 相位 156 周，另两相位为零。相位是到下一年报截止日 4 月 30 日的天数/30.4375，不能直接称为公司“戴帽初期”；评分期限仍按自然月。其结果单列，不用来替代全部年度的预定判定：

{table(unusual)}

完整分年度附表：[annual_joint_pairs.csv](annual_joint_pairs.csv)。其余分项、相位和周等权结果见原始相位汇总文件。

## 6. 核验、作业及保留范围

solver_selftest 与 regression_check 均为 passed；后者用当前代码重拟合 2024 年 first/all_global，并逐项复现冻结叶产品；指定的 39 份逐周方法—年度评分完全相同。三组 verification、score_summary_checks、full_entrypoint 均通过，目标优势均 ≥ −1e−9。

{table(pd.DataFrame(checks), '.6e')}

未对三个新运行使用 oracle_check.py。新求解器依靠补丁的 selftest、稠密扫描及 analyze 固定子集重解核对。未训练森林、未搜索 ρ、未新增方法或取样口径。

67 份冻结输入在前后两次哈希检查均一致，全部 {preserved['protected_files']} 个受保护文件未改变。原 audit/input_manifest.json 实际列出 45 份 V1 输入；其余 21 份冻结逐周评分和 1 份 protocol 使用第 1 步保存的 67 文件快照核对。两份清单的 45 份交集逐项一致。

作业均使用原脚本的 3 CPU、16 GB、24 小时时限。无实验作业失败、无重跑、无实验规则偏离；排队不计入实际运行时间。开始和结束时间按 America/New_York 展示，原 UTC 时间保留在作业 JSON。附件起初未出现在 Library 文件检索中，随后按本次附件原始 ID 成功取回并核对哈希，此过程未运行模型。

{table(pd.DataFrame(jobs)[['variant','job_id','state','exit_code','runtime','start_New_York','end_New_York']])}

发布前新增的 Git 格式检查返回退出码 2：原补丁及自动生成的 phase_summary.md 含尾随空格，报告末尾有空行。为保持原补丁哈希和运行产物原字节，未清理这些文件；完整检查输出见 run_records/publication_whitespace_check.txt。这是额外的格式检查记录，不是预定实验断言失败；所有预定实验核验原样通过。

公司明细、成员模型、预测、逐周评分及回归检查的子目录仅留 Lemon。GitHub 只发布代码、汇总 CSV/JSON/MD 和核验记录；原 models/、allweeks_results/、phase_compare/ 与两份冻结运行保持不变。
'''
    with (out/'execution_notes_zh.md').open('x') as f:f.write(text)
    print(json.dumps(decision,ensure_ascii=False,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True)
    main(p.parse_args().root)
