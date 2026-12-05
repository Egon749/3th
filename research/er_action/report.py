"""Write the Chinese report from the locked public summaries, without selection."""
import argparse
import json
from pathlib import Path

import pandas as pd


def table(headers, rows):
    return '\n'.join(['| '+' | '.join(headers)+' |', '| '+' | '.join(['---']*len(headers))+' |',
                      *['| '+' | '.join(map(str,row))+' |' for row in rows]])


def fmt(x):
    return f'{float(x):+.8f}' if pd.notna(x) else '—'


def interval(row):
    return f"[{fmt(row.CI_low)}, {fmt(row.CI_high)}]"


def run(root):
    root=Path(root)
    pairs=pd.read_csv(root/'compare/paired_comparisons.csv',dtype={'scope':str})
    boot=pd.read_csv(root/'compare/reselection_uncertainty.csv',dtype={'scope':str})
    scores=pd.read_csv(root/'compare/scores.csv',dtype={'scope':str})
    identity=pd.read_csv(root/'compare/prediction_identity.csv',dtype={'scope':str})
    def pair(a,b,scope='all',months=0,state='joint',source=pairs):
        part=source[source.method.eq(a)&source.reference.eq(b)&source.scope.eq(str(scope))&source.months.eq(months)&source.state.eq(state)]
        assert len(part)==1,(a,b,scope,months,state)
        return part.iloc[0]
    def score(method,scope='all',months=0,state='joint'):
        part=scores[scores.method.eq(method)&scores.scope.eq(str(scope))&scores.months.eq(months)&scores.state.eq(state)]
        assert len(part)==1
        return part.iloc[0]
    dev={y:json.loads((root/f'year_{y}/audit/development.json').read_text()) for y in (2023,2024,2025)}
    locks={y:json.loads((root/f'year_{y}/audit/selection_locked.json').read_text()) for y in dev}
    verification={y:json.loads((root/f'year_{y}/audit/verification.json').read_text()) for y in dev}
    check={y:json.loads((root/f'year_{y}/audit/score_check.json').read_text()) for y in dev}
    preserve=json.loads((root/'audit/preservation_after.json').read_text())
    assert preserve['status']=='passed' and preserve['unchanged']
    assert all(d['status']=='passed' for d in [*dev.values(),*verification.values(),*check.values()])
    main=pair('E_Strong','D_Strong'); mature=pair('E_Strong','D_Strong',months=18)
    main_boot=pair('E_Strong','D_Strong',source=boot)
    mature_boot=pair('E_Strong','D_Strong',months=18,source=boot)
    counts=sum(d['candidate_count'] for d in dev.values())
    unique=sum(d['unique_prediction_score_count'] for d in dev.values())
    extra=sum(d['bootstrap_extra_models'] for d in dev.values())
    lines=[
        '# FD-RSF 叶内配对动作证据实验：中文报告',
        '',
        '**主结论：本轮没有建立 ER 在完整可观察曲线上优于同信息普通门控的稳定证据，也没有证明历史收益门控优于统一更新。** '
        f'ER−普通的公司等权联合 IBS 差为 {fmt(main.difference)}，固定模型 95% 配对描述区间为 {interval(main)}；'
        f'包含门控重新选参后的区间为 {interval(main_boot)}。两者的实际预测不同，主指标差异仍很小。',
        '',
        f'18 个月成熟窗口的 ER−普通差为 {fmt(mature.difference)}，固定模型区间 {interval(mature)}；'
        f'重新选参区间 {interval(mature_boot)}。这个局部优势不能代替主指标结论，且两种门控在该窗口均明显落后于全局更新。'
        '所有结果都是回顾性描述，区间不含森林、基线、候选与证据面板的重新训练，也未进行多重比较校正。',
        '',
        '## 1. 实际完成的实验和冻结范围',
        '',
        f'主实验完成 5 个预登记机制实验、31 个报告方法。每年 2,313 条配置记录，共 {counts:,} 条，'
        f'对应 {unique:,} 组不同的开发预测评分；另计算 {extra} 个仅供重选不确定性使用的预测模型。'
        '这些是冻结森林上的叶系数配置，新增森林训练次数为 0。没有在查看新外层结果后重新选择主方法或期限。',
        '',
        '五个实验依次是：固定 h=0.25 的同动作叶门控；g(0.25) 与单独候选 g(1) 的证据对象对照；'
        'h∈{0.1,0.25,0.5,1} 的部署前选择；固定 0.5 阈值的硬门控；所有规则共享 Recent 方向的机会对照。'
        'h 表示更新幅度，不表示预测期限。主评分覆盖全部可观察曲线，另列 6/12/18/24 个自然月。',
        '',
        '所有方法保持 Pooled 的退市叶曲线，使用同一合法恢复目标和原 96 棵树等权平均。'
        '强普通门控 D 在合并收益与严格线性合成两族中选优；强 ER 门控 E 在标准 ER 与显式冲突抑制两族中选优，'
        '各 164 个配置。扩大步长实验各 656 个配置。同参数换合成规则和固定 canonical 消融均完整保留，未只公布有利版本。',
        '',
        '## 2. 数据角色、共同动作与可识别范围',
        '',
        '基准 B 是旧 Protected_linear，目标 T 由旧 raw Linear 的恢复曲线按末端概率余量截幅。'
        '两历史面板重算每家公司执行 B+h(T−B) 的实际联合 Brier 收益，先在公司内平均周，再按公司等权；'
        '森林评分先平均树的概率，再计算损失。零可用面板或不可观察动作精确回到 B。'
        '完整质量、Phi 残余、焦元交集、冲突、无知读出及可靠度趋零的公式与自检见代码目录 README_ZH.md、math_notes.md。',
        '',
        '旧 tune 公司已参与 B 的选择，故本轮门控开发使用旧 certify 角色：2023/2024/2025 分别 28/29/24 家、'
        '1,805/1,695/1,356 周；跨年合计 45 家独立公司、81 个公司年度。各年度独立、按公司五折。'
        '2025 年有一折只有 1 家公司。旧面板公司曾参与原全局候选选择，面板收益只解释为给定冻结动作的训练证据。'
        '旧 certify 与外层年度已被历史研究查看，不能重新称为独立验收。',
        '',
        '2024 年沿旧普通方向已饱和：830 片叶的 T=B，因此主比较在该年精确无动作。'
        '这与“没有历史公司”不同。Recent 对照仍有 649 片叶存在合法方向，双方重新利用同一批原始面板。',
        '',
        '## 3. 主指标、成熟窗口和普通对照',
        '',
    ]
    rows=[]
    labels={'B_Base':'不追加更新 B','B_Global_h025':'全部叶同幅度更新','C_Count_h025':'仅公司数收缩','D_Strong':'强普通门控 D','E_Strong':'强 ER 门控 E','F_HistoricalER':'旧 ER 历史参照','F_HistoricalLinear':'旧匹配普通历史参照'}
    for method,label in labels.items():
        values=[]
        for mo,state in [(0,'joint'),(0,'R'),(0,'S'),(18,'joint')]:
            values.append(fmt(score(method,months=mo,state=state).IBS-score('B_Base',months=mo,state=state).IBS))
        rows.append([label,*values])
    lines += [table(['方法','完整联合 ΔIBS','完整恢复 ΔIBS','完整 S ΔIBS','18 月联合 ΔIBS'],rows),'',
              '上表全部相对 B；负值表示损失更低，退市差始终精确为 0。旧历史参照的方向与步长不同，不能将它与新法的全部差归因于证据对象。','',
              '以下直接比较 E−D，固定模型与重新选参区间分别呈现：','']
    rows=[]
    for mo in (0,6,12,18,24):
        a=pair('E_Strong','D_Strong',months=mo);b=pair('E_Strong','D_Strong',months=mo,source=boot)
        rows.append(['完整可观察' if mo==0 else f'{mo} 自然月',int(a.companies),int(a.weeks),fmt(a.difference),interval(a),interval(b)])
    lines += [table(['窗口','公司','成熟/适用周','E−D','固定模型 95% 区间','重选门控 95% 区间'],rows),'',
              '24 个月合并只含 2023–2024 年。2025 年完整曲线使用 53 家公司、3,410 周，18 个月使用 52 家、201 周；2025 年 24 个月没有成熟支持，留空。','']
    rows=[]
    for y in dev:
        a=pair('E_Strong','D_Strong',scope=y);b=pair('E_Strong','D_Strong',scope=y,months=18)
        same=identity[identity.scope.eq(str(y))&identity.method.eq('E_Strong')&identity.reference.eq('D_Strong')&identity.state.eq('joint')].iloc[0]
        rows.append([y,fmt(a.difference),interval(a),fmt(b.difference),bool(same.exact_equal),f'{same.max_abs_error:.8g}'])
    lines += [table(['年度','完整 E−D','固定模型区间','18 月 E−D','逐点相同','预测最大差'],rows),'',
              f"相对全局固定更新，D 的完整联合差为 {fmt(pair('D_Strong','B_Global_h025').difference)}，"
              f"区间 {interval(pair('D_Strong','B_Global_h025'))}；E 为 {fmt(pair('E_Strong','B_Global_h025').difference)}。"
              f"18 个月 D 和 E 则分别高出 {fmt(pair('D_Strong','B_Global_h025',months=18).difference)} 和 "
              f"{fmt(pair('E_Strong','B_Global_h025',months=18).difference)}。叶门控并未证明能优于统一更新，成熟窗口尤其明显。",'',
              '## 4. 更换证据对象、合成规则和步长分别贡献了什么', '']
    rows=[]
    for a,b,label in [('OldObj_DStrong','D_Strong','单独候选证据−配对动作证据（普通）'),('OldObj_EStrong','E_Strong','单独候选证据−配对动作证据（ER）'),('Canonical_ER','Canonical_Strict','固定同参数 ER−普通'),('Step_EStrong','Step_DStrong','选步长后 ER−普通'),('Binary_EStrong','Binary_DStrong','硬门控 ER−普通'),('Recent_E_Strong','Recent_D_Strong','Recent 方向 ER−普通')]:
        u=pair(a,b);v=pair(a,b,months=18)
        rows.append([label,fmt(u.difference),interval(u),fmt(v.difference),interval(v)])
    lines += [table(['对比','完整联合差','完整 95% 区间','18 月联合差','18 月 95% 区间'],rows),'',
              '主比较的 2023、2025 年，D 选严格普通算子，E 选 ER，且 c=1、temp=0.5、deadzone=0、分歧系数=0 完全相同。'
              '因此该比较已隔离合成规则；两者更新相同的非零叶集合，主要区别是更新强度，不能说 ER 发现了另一批应更新的叶。'
              '硬门控消融允许改变非零集合，仍未得到完整曲线上的稳定 ER 优势。扩大步长也没有使 ER 一致占优。', '',
              '配对动作证据在 18 个月对两种合成都比单独候选证据更好，但完整曲线差异接近零且方向随年度改变。'
              '这支持保留“证据对象与评分对象一致”的工程设计，尚不能据此宣称普遍预测增益。','',
              '## 5. 收益发生在哪里，以及为何完整曲线与 18 个月不同', '']
    rows=[]
    for y in dev:
        expo=pd.read_csv(root/f'year_{y}/results/gate_exposure.csv')
        for method in ('D_Strong','E_Strong'):
            v=expo[expo.method.eq(method)&expo.months.eq(0)].iloc[0]
            rows.append([y,method,f'{int(v.companies_with_update)}/{int(v.companies)}',f'{100*v.company_equal_updated_path_fraction:.3f}%',f'{v.company_equal_step:.6f}',f'{int(v.updated_paths):,}/{int(v.total_paths):,}'])
    lines += [table(['年','方法','实际更新公司','公司等权更新路径比例','公司等权平均实际步长','原始更新路径/全部路径'],rows),'',
              '路径比例先在公司内平均适用周，再按公司等权；原始路径数另列。公司、周和路径不是同一种独立证据。'
              '新 rule_state_summary 单列原始有公司、可评分、动作可评价、实际激活、中性、规则关闭及实际曲线更新。'
              '旧支持表的 selected_active_panels 表示原始动作可评价面板数，不能将其当成实际规则激活。','']
    rows=[]
    d=pd.read_csv(root/'year_2025/results/loss_decomposition.csv')
    for mo in (0,18):
        for state in ('S','D','R','joint'):
            v=d[d.method.eq('E_Strong')&d.months.eq(mo)&d.state.eq(state)].iloc[0]
            rows.append(['完整' if mo==0 else '18 月',state,fmt(v.A),fmt(2*v.C),fmt(v.difference),v.classification])
    lines += [table(['2025 E 相对 B','状态','平方项 A','交叉项 2C','ΔIBS','固定方向诊断'],rows),'',
              '这里令 d 为已实际采用的更新，ΔL=2λC+λ²A，λ=1 复现该更新。完整曲线的 S 方向错误；恢复项虽有负交叉项，'
              '当前步长的平方项已超过它，联合项因此恶化。18 个月成熟样本中 S 与 R 均改善，当前更新仍弱。'
              '事后最优步长只用于诊断，不作为可部署选手，也没有据此改动任何模型。','',
              '同 201 周的匹配复算用于区分期限与样本：全局动作的联合差从完整全样本 +0.00199778，'
              '变为仅这 201 周但仍使用完整随访的 −0.03064753，再到同周 18 个月的 −0.03103364。'
              'E−D 依次为 +0.00001642、−0.00050170、−0.00050866。符号反转主要已经出现在更换成熟周样本时，'
              '而不是把同一批周的平均积分期限从约 565.13 天截到 548.78 天时。详细直接积分核验见 analysis/support_notes_zh.md。','',
              '预先高支持的叶并未稳定识别后续有利更新：2023 年公司平均支持与固定动作森林收益的 Spearman 为 E=0.308、D=0.355，'
              '2025 年完整曲线为 E=−0.060、D=−0.061。叶局部收益关系不能替代公司级森林收益；完整分组、公司数、区间和面板条件见支持诊断表。','',
              '## 6. 开发与后续公司、核验和可复跑性','',
              '2025 年 E−D 的全开发拟合差为 −0.00000249，五折公司 CV 差却为 +0.00013918，时间外完整曲线为 +0.00001642。'
              '扩大 h 后两侧开发拟合更好，2025 CV 却各恶化约 0.004053。2024 Recent 支线也出现拟合略降、CV 反升。'
              '这些反证完整保留，见 analysis/development_notes_zh.md；不能将训练内可行集扩大带来的经验损失下降当成时间外保证。','',
              f"所有年度退市叶曲线与森林预测逐点等于 Pooled，旧 B 的逐周评分回归误差为 0；全部路径 q≤2，每年训练/评价输入与缺失值共 129 个核验点上的最大二阶重构误差 "
              f"{max(v['max_q2_error'] for v in verification.values()):.3g}，最大等树权平均误差 "
              f"{max(v['max_equal_tree_average_error'] for v in verification.values()):.3g}，最大损失分解误差 "
              f"{max(v['max_loss_decomposition_identity_error'] for v in check.values()):.3g}。数值精度内 CIF 非负、单调、三状态和为 1，"
              f"全部 {preserve['files']:,} 份旧输入与旧产物前后哈希相同。",'',
              '首次主运行保留两类工程失败及重跑：缓存入口 Path 下标笔误导致 2991–2993 失败，修正为路径拼接后 2994–2996 通过；'
              '整数/字符串行标识不兼容导致 3002–3004 在路由回归处失败，严格核对格式、唯一性、原顺序及全部路径后，'
              '3005–3007 通过。没有放宽科学断言或评分阈值。旧错误版源码、修订链和日志均保留；失败均在新评分输出前。'
              '开发作业为 2999–3001，支持/规则诊断为 3008–3013，汇总/图/保存核验为 3014–3016。详细运行时间见 audit/jobs。','']
    replay=root/'audit/reproduction_check.json'
    if replay.is_file():
        rep=json.loads(replay.read_text())
        assert rep['status']=='passed'
        lines += ['从交付源码 ZIP 解压后，已用同一 reproduce.sh 在新空目录完整重跑。'+rep['summary_zh'], '']
    else:
        lines += ['本报告由本次运行汇总生成；独立 ZIP 完整复跑状态以最终 audit/reproduction_check.json 为准。','']
    lines += ['一键入口为 `research/er_action/reproduce.sh OUTPUT V1_ROOT CURVE_RUN PROTECTED_RUN [PYTHON]`。'
              'OUTPUT 必须为新目录。Python 及依赖固定在 requirements.txt，需提供 Lemon 上原授权私有输入；公共 ZIP 不含公司数据或模型，不能从公开汇总重建风险集。'
              '所有明细、预测、证据与路由保留在 Lemon。匿名 Example_01 可由公开面板统计、质量函数和完整曲线逐步复算。','',
              '## 7. 五个研究问题的直接回答','',
              '1. **叶门控能否优于全局更新？** 主实验完整曲线没有稳定优势，18 个月两种门控均明显更差，不能确认历史证据成功选对了更新叶。',
              '2. **配对动作证据能否优于候选单独表现？** 在 18 个月两种合成都有改善，完整曲线未形成稳定优势，收益依赖年度和评分样本。',
              '3. **同一动作与信息下 ER 能否优于强普通合成？** 主实验主指标差接近零且区间跨零，成熟窗口的小优势在重选参数后不稳定；探索的独立结果另列，不能替换主结论。',
              '4. **收益或损失来自哪里？** 2023 恢复收益抵消部分 S 损失；2025 全样本主要受 S 错方向和恢复过大步长影响，而成熟周样本两项均受益，2024 主方向无动作。',
              '5. **哪些在后续公司复现？** 2023 的部分恢复收益与成熟窗口的局部增益出现于后续公司；2025 开发拟合、CV 与完整外层不一致，没有稳定跨年度 ER 优势。','',
              '完成主实验和明确另立的探索后收束：证据对象、纯合成规则、连续/硬门控、步长、可执行方向与 OOB 森林背景均有直接对照；'
              '45 家开发公司的信息量和当前 CV 不稳定性已限制精细机制的区分。继续加密同一参数网格不能提供新的独立证据。'
              '没有因出现局部正结果而停止，也没有从年度或期限中挑选最好的一组作为主结论。','']
    context=root/'exploratory_context'
    if (context/'compare/comparison_check.json').is_file():
        assert json.loads((context/'compare/comparison_check.json').read_text())['status']=='passed'
        cp=pd.read_csv(context/'compare/paired_comparisons.csv',dtype={'scope':str})
        cb=pd.read_csv(context/'compare/reselection_uncertainty.csv',dtype={'scope':str})
        cd=[json.loads((context/f'year_{y}/audit/development.json').read_text()) for y in dev]
        def context_pair(a,b,exp,refexp,mo=0,source=cp):
            part=source[source.scope.eq('all')&source.months.eq(mo)&source.state.eq('joint')&source.method.eq(a)&source.reference.eq(b)&source.experiment.eq(exp)&source.reference_experiment.eq(refexp)]
            assert len(part)==1,(a,b,exp,refexp,mo)
            return part.iloc[0]
        body=['## 7. 另立的 E06 探索：森林背景与边际曲率','',
              '这项探索在查看主实验局部/森林收益错位后单独登记。两面板仅用该公司的 OOB 树形成 B_OOB，'
              '对同一叶以 h/96 执行动作，再将实际配对收益乘共同常数 96；部署曲线仍为原 B+h*z*(T−B)。'
              '同小步孤叶桥保持步长与曲率尺度相同，用来分离纯背景改变。所有比较仍使用相同公司、周、原目标和 h=0.25。'
              '三组共同锚点 B、全局更新与公司数收缩均与主实验逐点相同。','',
              f"E06 每年保留 {cd[0]['candidate_count']} 条配置、18 个报告标签。总计完成 6 个机制实验，"
              f"主实验与 E06 共 {counts+sum(x['candidate_count'] for x in cd):,} 条年度配置记录；主实验 31 个报告标签、E06 18 个，其中包含相同的共同对照。",'']
        cr=[]
        for a,b,e,re,label in [('E_Strong','D_Strong','E06_context','E06_context','上下文 ER−普通'),('D_Strong','Bridge_D_Strong','E06_context','E06_bridge','上下文−同小步桥（普通）'),('E_Strong','Bridge_E_Strong','E06_context','E06_bridge','上下文−同小步桥（ER）'),('Bridge_D_Strong','D_Strong','E06_bridge','main','同小步桥−主实验（普通）'),('Bridge_E_Strong','E_Strong','E06_bridge','main','同小步桥−主实验（ER）'),('D_Strong','D_Strong','E06_context','main','上下文−主实验（普通）'),('E_Strong','E_Strong','E06_context','main','上下文−主实验（ER）'),('E_Strong','B_Global_h025','E06_context','E06_context','上下文 ER−全局更新')]:
            u=context_pair(a,b,e,re);v=context_pair(a,b,e,re,18)
            cr.append([label,fmt(u.difference),interval(u),fmt(v.difference),interval(v)])
        u=context_pair('E_Strong','D_Strong','E06_context','E06_context',source=cb)
        v=context_pair('E_Strong','D_Strong','E06_context','E06_context',18,source=cb)
        body += [table(['探索对比','完整联合差','固定模型区间','18 月联合差','固定模型区间'],cr),'',
                 f'上下文 ER−普通的门控重选区间，完整曲线为 {interval(u)}，18 个月为 {interval(v)}。'
                 '这里的收益只评价单叶边际，所有叶同时更新仍有跨叶二次项；不能将训练摘要的改进直接当成部署改进。'
                 '分年度、两背景的开发五折、收益辨别及完整表见 [E06 探索报告](exploratory_context/compare/execution_notes_zh.md)。'
                 '本项为事后提出的回顾性探索，不升级为新的主检验，也不取代原先冻结的主实验结论。','']
        at=lines.index('## 7. 五个研究问题的直接回答')
        lines=lines[:at]+body+['## 8. 五个研究问题的直接回答']+lines[at+1:]
    lines += ['![同动作门控的配对联合 IBS 差](figures/paired_joint_ibs.png)','',
              '![按年度与窗口的状态分项损失变化](figures/state_ibs_contributions.png)','']
    destination=root/'execution_report_zh.md'
    with destination.open('x',encoding='utf-8') as stream:stream.write('\n'.join(lines))
    return destination


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run',type=Path,required=True)
    print(run(parser.parse_args().run))
