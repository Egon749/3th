"""Describe prespecified Step 3 comparisons from verified outputs; no decision thresholds or model selection."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import argparse
import hashlib
import json
import shutil
import numpy as np
import pandas as pd


def read(p):
    return json.loads(p.read_text())


def save(p, value):
    with p.open('x') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def csv(p, f):
    f.to_csv(p, index=False, float_format='%.17g', mode='x')


def table(f, scientific=False):
    def cell(x):
        if pd.isna(x):
            return '—'
        if isinstance(x, (float, np.floating)):
            return f'{x:.6e}' if scientific else f'{x:.6f}'
        return str(x).replace('|', '\\|').replace('\n', ' ')
    return '\n'.join(['| ' + ' | '.join(map(str, f.columns)) + ' |',
                      '| ' + ' | '.join(['---'] * len(f.columns)) + ' |',
                      *['| ' + ' | '.join(cell(x) for x in row) + ' |' for row in f.itertuples(index=False, name=None)]])


def paired(f):
    d = f.copy()
    d['pair'] = d.method + ' − ' + d.reference
    d['relative_pct'] = 100 * d.relative
    return d[['months', 'pair', 'difference', 'relative_pct', 'CI_low', 'CI_high', 'companies']]


def main(root):
    r = root/'repo/research'
    out = r/'step3_compare'
    out.mkdir(exist_ok=True)
    submission = read(root/'audit/job_submission.json')
    variants = [j['variant'] for j in submission['jobs'] if j['variant'] != 'compare']
    final = read(root/'audit/slurm_final.json')
    assert final['status'] == 'completed' and final['failure'] is None
    selftest = read(r/'step3_selftest/solver_selftest.json')
    regression = read(r/'step3_regression/regression_check.json')
    assert selftest['status'] == regression['status'] == 'passed'
    preservation = read(root/'audit/input_preservation.json')
    assert preservation['status'] == 'passed'
    checks = []
    profiles = []
    ratios = []
    mixtures = []
    typecounts = []
    for variant in variants:
        base = r/('step3_' + variant)
        for filename in ['verification.json', 'score_summary_checks.json', 'full_entrypoint.json']:
            assert read(base/'audit'/filename)['status'] == 'passed'
        obj = pd.read_csv(base/'results/objective_checks.csv')
        assert (obj.min_objective_advantage_over_simple_points >= -1e-9).all()
        structural = pd.read_csv(base/'results/structural_verification.csv')
        checks.append(dict(variant=variant, status='passed', min_objective_advantage=float(obj.min_objective_advantage_over_simple_points.min()),
                           baseline_score_max_error=float(read(base/'audit/score_summary_checks.json')['baseline_score_max_error']),
                           max_reconstruction_error=float(structural.reconstruction_error.max()), max_sum_error=float(structural.max_sum_error.max()),
                           min_probability=float(structural.min_probability.min()), min_CIF_increment=float(structural.min_CIF_increment.min()),
                           q_max=int(structural.q_max.max()), probability_phases=int(structural.landmark_phases.min()), expansion_phases=int(structural.expansion_phases.min())))
        for year in [2023, 2024, 2025]:
            a = read(base/f'audit/fit_{year}.json')
            assert a['status'] == 'passed'
            for key, values in a.items():
                if key.startswith('season_profile_'):
                    assert len(values) == 24
                    for i, value in enumerate(values):
                        profiles.append(dict(variant=variant, year=year, cause=key[len('season_profile_'):], halfmonth=i+1,
                                             month=i//2+1, half='1–15' if i%2 == 0 else '16–end', factor=float(value)))
            if 'mix_weight' in a:
                mixtures.append(dict(variant=variant, year=year, window_start=f'{year-3}-01-01', window_end=f'{year-1}-12-31',
                                      mix_weight=a['mix_weight'], window_delistings_weighted=a['window_delistings'], note=a['mix_note']))
            if 'recent_over_old_rate_ratio_delisting' in a:
                ratios.append(dict(variant=variant, year=year, delisting=a['recent_over_old_rate_ratio_delisting'], recovery=a['recent_over_old_rate_ratio_recovery'],
                                   delisting_trading=a.get('recent_over_old_rate_ratio_delisting_trading'), delisting_is_other_type=a.get('delisting_ratio_is_other_type', False)))
            if 'delisting_types' in a:
                typecounts.append(dict(variant=variant, year=year, **a['delisting_types']))
    source = read(root/'audit/delisting_type_source.json')
    save(out/'required_checks.json', dict(status='passed', selftest='passed', regression='passed', checks=checks,
                                          frozen_inputs_unchanged=preservation['source_files'], protected_files_unchanged=preservation['protected_files'], oracle_check_used=False))
    for name, value in [('season_profiles.csv', profiles), ('shift_ratios.csv', ratios), ('mixture_weights.csv', mixtures), ('typed_training_counts.csv', typecounts)]:
        csv(out/name, pd.DataFrame(value))
    # Distinguish weighted event mass in the fit audit from independent company and week counts.
    windows = []
    v1 = Path(submission['environment']['V1_ROOT'])
    for year in [2023, 2024, 2025]:
        f = pd.read_parquet(v1/f'baseline/data/{year}_train_rows.parquet', columns=['code', 'observed_at', 'annual_event'])
        dates = pd.to_datetime(f.observed_at)
        window = (dates >= pd.Timestamp(f'{year-3}-01-01', tz='Asia/Shanghai')) & (dates < pd.Timestamp(f'{year}-01-01', tz='Asia/Shanghai'))
        w = 1/f.code.map(f.groupby('code').size())
        event = window & f.annual_event.eq(1)
        windows.append(dict(year=year, window_company_count=int(f.loc[window, 'code'].nunique()), window_week_count=int(window.sum()),
                            delisting_company_count=int(f.loc[event, 'code'].nunique()), delisting_week_count=int(event.sum()), weighted_delisting_mass=float(w[event].sum())))
    csv(out/'mixture_window_support.csv', pd.DataFrame(windows))
    for item in mixtures:
        expected = next(w['weighted_delisting_mass'] for w in windows if w['year'] == item['year'])
        assert abs(expected-item['window_delistings_weighted']) < 1e-10
    run_records = out/'run_records'
    run_records.mkdir(exist_ok=True)
    jobs = []
    log_hashes = []
    for j in submission['jobs']:
        a = final['jobs'][j['job_id']]
        assert a['JobState'] == 'COMPLETED' and a['ExitCode'] == '0:0'
        times = {}
        for key in ['StartTime', 'EndTime']:
            raw = a[key]
            parsed = datetime.fromisoformat(raw).replace(tzinfo=ZoneInfo('UTC'))
            times[key+'_UTC'] = parsed.isoformat()
            times[key+'_New_York'] = parsed.astimezone(ZoneInfo('America/New_York')).isoformat()
        jobs.append(dict(variant=j['variant'], job_id=j['job_id'], status=a['JobState'], exit_code=a['ExitCode'], runtime=a['RunTime'], **times))
        p = r/'logs'/f"step3_s3_{j['variant']}_{j['job_id']}.log"
        target = run_records/(p.stem+'.txt')
        shutil.copyfile(p, target)
        log_hashes.append(dict(file=target.name, bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    save(out/'slurm_job_records.json', dict(status='completed', jobs=jobs, experiment_failures=[], experiment_reruns=[]))
    save(run_records/'log_manifest.json', log_hashes)
    for name in ['pre_run.json','job_submission.json','report_plan.json','execution_environment.json','connection_incidents.json','delisting_type_source.json','delisting_type_counts.csv','frozen_inputs_before.json','frozen_inputs_after.json','input_preservation.json']:
        shutil.copyfile(root/'audit'/name, out/name)
    for name in ['protected_products_before.json','protected_products_after.json']:
        shutil.copyfile(root/'audit'/name, run_records/name)
    shutil.copyfile(r/'step3_selftest/solver_selftest.json', out/'solver_selftest.json')
    shutil.copyfile(r/'step3_regression/regression_check.json', out/'regression_check.json')
    parts = ['# FD-RSF 第 3 步执行报告', '',
             '本报告描述固定方案的观测结果，不作通过／不通过或方法选择判定。差 = 前者 − 后者，负值表示联合 IBS 较低；相对差 = 差／参照 IBS。95% 区间按公司配对重采样 1,000 次，模型固定；公司内先平均成熟周，再对公司等权。', '',
             '基线：`984cf7b85f93c37dd4c0eb2de49a76f89aaa8f0b`；补丁 SHA-256：`1f0ad1f89e7d721050a22c6fd7309b867c47a3f4d923ee91889c45dd476ffcc6`。哈希、git apply --check 和静态语法检查均通过；给定实验代码与阈值未修改。', '',
             '标签：allg=第 1 步；shift、season=第 2 步；exB=精确季节两原因，exR=仅恢复季节，exM=退市混合季节；sxM/sxR=对应季节方案加 shift_leaf；ty/sty=分类型及其 shift_leaf 组合。', '']
    for scope, label in [('all', '2023–2025 年合并'), ('2024on', '2024–2025 年')]:
        original = r/('step3_compare_'+scope)
        target = out/('step3_compare_'+scope)
        shutil.copytree(original, target)
        pairs = pd.concat([pd.read_csv(original/'phase_compare_pairs.csv', dtype={'year':str}),
                           pd.read_csv(out/('supplemental_pairs_'+scope)/'phase_compare_pairs.csv', dtype={'year':str})], ignore_index=True)
        assert not pairs.duplicated(['year','months','phase','method','reference','state']).any()
        csv(out/f'comparisons_complete_{scope}.csv', pairs)
        selected = pairs[pairs.year.eq('all') & pairs.phase.eq('all') & pairs.state.eq('joint')]
        annual = pairs[~pairs.year.eq('all') & pairs.phase.eq('all') & pairs.state.eq('joint')]
        csv(out/f'annual_joint_comparisons_{scope}.csv', annual)
        first = selected[selected.method.str.startswith(('exB:','exR:','exM:'))]
        combo = selected[selected.method.str.startswith(('sxM:','sxR:'))]
        typed = selected[selected.method.str.startswith(('ty:','sty:'))]
        assert len(combo[combo.months.eq(6)]) == 10
        for name, frame in [('calendar', first), ('combinations', combo), ('typed', typed)]:
            csv(out/f'{name}_comparisons_{scope}.csv', frame)
        scores = pd.read_csv(original/'phase_scores.csv', dtype={'year':str})
        calibration = pd.read_csv(original/'phase_calibration.csv', dtype={'year':str})
        paired_base = pd.read_csv(original/'phase_paired.csv', dtype={'year':str})
        total = paired_base[paired_base.year.eq('all') & paired_base.phase.eq('all') & paired_base.state.eq('joint')].copy()
        total['relative_pct'] = 100*total.relative
        csv(out/f'all_methods_vs_B_grid_{scope}.csv', total)
        oe = calibration[calibration.year.eq('all') & calibration.phase.eq('all') & calibration.months.isin([6,12,18])]
        csv(out/f'all_methods_OE_{scope}.csv', oe)
        phase = calibration[calibration.year.eq('all') & calibration.months.eq(6) & calibration.method.str.startswith(('allg:','season:','exB:','exR:','exM:')) &
                            ((calibration.state.eq('R') & calibration.phase.isin(['6-9','9-12'])) | (calibration.state.eq('D') & calibration.phase.eq('6-9')))]
        csv(out/f'phase_OE_6m_{scope}.csv', phase)
        phase_short = phase[phase.method.str.endswith((':Pooled', ':Recent'))].copy()
        phase_short['state_phase'] = phase_short.state + '_' + phase_short.phase
        phase_short = phase_short.pivot(index='method', columns='state_phase', values='O_over_E_company').reset_index()
        population = scores[scores.year.eq('all') & scores.phase.eq('all') & scores.state.eq('joint') & scores.method.eq('B-grid')][['months','companies','weeks']]
        annual_population = scores[~scores.year.eq('all') & scores.phase.eq('all') & scores.state.eq('joint') & scores.method.eq('B-grid')][['year','months','companies','weeks']]
        csv(out/f'annual_mature_samples_{scope}.csv', annual_population)
        late = annual_population[annual_population.year.eq('2025') & annual_population.months.eq(18)]
        late_note = ('2025 年 18 个月实际成熟样本为 ' + str(int(late.iloc[0].companies)) + ' 家公司、' + str(int(late.iloc[0].weeks)) + ' 个公司周。') if len(late) else '2025 年 18 个月没有成熟评分样本。'
        parts += [f'## {label}', '', '### 1. 日历季节对比', '', table(paired(first[first.months.isin([6,12,18])])), '',
                  '6 个月指定相位 O/E（以下展示 Pooled、Recent；完整四种读出见附表）：', '', table(phase_short), '',
                  f'[完整相位 O/E](phase_OE_6m_{scope}.csv)。相位是距离下一次 4 月 30 日的月数，不是 ST 入组后经过的月份。', '',
                  '### 2. 借用与季节组合', '', table(paired(combo[combo.months.isin([6,12,18])])), '',
                  '### 3. 退市分类型', '', table(paired(typed[typed.months.isin([6,12,18])])) if len(typed) else '未运行：无可靠类型来源。', '',
                  '### 4. 总表与成熟样本', '', table(population), '',
                  f'- [所有方法相对 B-grid：6、12、18、24 个月联合 IBS 差、相对差及区间](all_methods_vs_B_grid_{scope}.csv)。B-grid 自身差为 0。',
                  f'- [所有方法 6、12、18 个月退市及恢复 O/E](all_methods_OE_{scope}.csv)。',
                  f'- [分年度联合 IBS 附表](annual_joint_comparisons_{scope}.csv)。',
                  f'- [分年度、分期限成熟样本数](annual_mature_samples_{scope}.csv)。',
                  f'- [完整比较，含 24 个月与各相位](comparisons_complete_{scope}.csv)。', '',
                  '24 个月结果采用其自身成熟样本：合并三年口径只有 2023、2024 年；2024on 口径只有 2024 年。' + late_note + ' 该有限成熟周样本不能视作完整年度随访表现；各年周数和相位组成见相位报告。', '']
    parts += ['## 5. 训练期季节、混合权重、风险比和类型来源', '',
              '[逐年半月季节曲线数值](season_profiles.csv)，每个半月为 1–15 日或 16 日至月末；下限固定 1%。', '',
              table(pd.DataFrame(mixtures)), '',
              '窗口按训练 landmark（observed_at）日期划分，事件标签沿用该部署年的结局截止。window_delistings_weighted 为程序使用的加权事件质量，并非独立企业数。以下同时给出该窗口中的独立企业和周数：', '',
              table(pd.DataFrame(windows)), '', table(pd.DataFrame(ratios)), '',
              'typed 内部将退市拆为非交易类与交易类：非交易类退市与恢复使用季节因子，交易类退市的季节因子固定为 1。评分时两类退市合并为总退市 D，继续与恢复 R、尚无首事件 S 作相同三状态比较。typed 的 delisting 列对应非交易类，delisting_trading 对应交易类；未分类型运行的 delisting 对应全部退市。某原因一侧无事件时，沿用补丁的风险比 1 回退。', '',
              table(pd.DataFrame(source['independent_company_counts'])), '',
              '分类采用既有 reviewed 台账 causes443.csv 的 model_cause，并用 unknown_reason、evidence_date 和原始公告摘录核对。交易类映射 trading；财务、规范、重大违法、主动退市、合并等及无法判定者映射 other。三个训练期合并 68 家公司全部匹配，68 份原始字节片段哈希一致，各部署年只纳入此前已发生退市且证据日期在截止前的公司；2 家无法判定者归 other。复用了既有公告核验记录，没有重新逐一下载所有原网页。公司类型 CSV 与逐公司溯源仅留 Lemon。', '',
              '实现边界：补丁使用 365 日参考日历，2 月 29 日映射为 2 月 28 日。每日季节曲线用于精确计算该参考日历下的暴露和 30 日区间平均因子；预测区间内仍使用平均后的常数风险率，不能将此表述为任意时刻的逐日真实日历风险积分完全相同。二阶重构按固定日历相位核验，不额外主张将日历相位也纳入输入后的总体交互阶数。', '',
              '## 6. 核验、作业与执行记录', '', table(pd.DataFrame(checks)[['variant','status','min_objective_advantage','baseline_score_max_error','max_reconstruction_error','q_max']], scientific=True), '',
              '基准评分最大绝对差列直接记录原核验结果；它反映浮点数值一致性，不表示输出逐字节相同。完整概率非负、CIF 增量、概率和误差及相位数量见 required_checks.json。', '',
              '求解器合成自检（selftest）与真实冻结结果回归核验（regression）均 passed；回归核验重拟合 2024 年 frozen、all_global、step2_leaf、step2_shift、step2_season，并检查不变方法逐周评分。合成自检数值不作为企业实证结果。各运行的 verification、score_summary_checks、full_entrypoint 均 passed；目标优势最小值满足原阈值 −1e−9。未运行 oracle_check.py。365 个日历相位检查概率相容，12 个月首日相位检查原精确二阶分解重构。', '',
              f"67 份冻结输入和全部 {preservation['protected_files']} 个受保护文件前后哈希一致；私有退市类型 CSV 也与生成时哈希一致。原 models/、冻结运行和已发布结果未变。", '',
              table(pd.DataFrame(jobs)[['variant','job_id','status','exit_code','runtime','StartTime_New_York','EndTime_New_York']]), '',
              '实验作业无失败、无重跑。按给定 Slurm 入口运行七组及 compare；附加相位汇总仅补齐用户明确要求但入口 PAIRS 未列出的三个对比，使用同一 phase_report.py、同一公司权重和随机种子，没有新增模型或更换取样口径。', '',
              '运行期间 Oliver 执行连接曾中断一次（exec-server transport disconnected）；重新连接后确认 Lemon 监测进程持续运行、快照及时更新且未记录实验失败。没有重新提交作业或修改数值代码，详见 connection_incidents.json。', '',
              '准备阶段记录：数据插件隧道不可达，改用授权本地数据；一次本地查看命令目录错误已纠正；原始 BDT 文本不是规则 CSV，通用 CSV 解析失败后未跳过或修补记录，改用既有台账并核对原始字节片段。以上均发生在实验前。数值代码、ρ、季节下限、半月分箱及 3 年混合窗口未改变。', '',
              '[执行与汇总代码说明](execution_code/EXECUTION_README_ZH.md)；[实际 Python、依赖和 Slurm 环境](execution_environment.json)。', '']
    (out/'execution_notes_zh.md').write_text('\n'.join(parts))
    print('Report completed:', out/'execution_notes_zh.md', flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, required=True)
    main(ap.parse_args().root)
