"""Plot only aggregate, fitted half-month profiles after successful experiment verification."""
from pathlib import Path
import argparse
import json
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main(root):
    out = root/'repo/research/step3_compare'
    assert json.loads((out/'required_checks.json').read_text())['status'] == 'passed'
    data = pd.read_csv(out/'season_profiles.csv')
    dest = out/'figures'
    dest.mkdir(exist_ok=False)
    labels = dict(exact_both='exB', exact_recovery='exR', exact_mix='exM', shift_exact_mix='sxM',
                  shift_exact_recovery='sxR', typed='ty', shift_typed='sty')
    colors = dict(exact_both='#276FBF', exact_recovery='#E07A1F', exact_mix='#36926D', shift_exact_mix='#B14255',
                  shift_exact_recovery='#8854A5', typed='#76583A', shift_typed='#333333')
    plt.rcParams.update({'font.size':10, 'axes.spines.top':False, 'axes.spines.right':False})
    for year in [2023,2024,2025]:
        fig, axes = plt.subplots(3, 1, figsize=(11, 10), sharex=True, constrained_layout=True)
        for ax, causes, title in zip(axes, [('delisting','delisting_other'),('recovery',),('delisting_trading',)],
                                      ['Delisting (typed runs: non-trading causes)', 'Recovery', 'Trading-type delisting (typed runs only)']):
            for variant, g in data[(data.year == year) & data.cause.isin(causes)].groupby('variant', sort=False):
                g = g.sort_values('halfmonth')
                ax.plot(g.halfmonth, g.factor, marker='o', markersize=3, linewidth=1.3, alpha=.85,
                        linestyle='--' if variant.startswith('shift_') else '-', color=colors[variant], label=labels[variant])
            ax.axhline(1, color='#888888', linestyle=':', linewidth=.8)
            ax.set_ylabel('Hazard multiplier')
            ax.set_title(title, loc='left')
            ax.grid(axis='y', alpha=.2)
            if ax.lines:
                ax.legend(ncol=4, fontsize=8, frameon=False)
        axes[-1].set_xticks(range(1,25))
        axes[-1].set_xticklabels([f'{m}{h}' for m in range(1,13) for h in ['a','b']], rotation=45)
        axes[-1].set_xlabel('Calendar half-month: a = days 1–15; b = day 16 to month end')
        fig.suptitle(f'FD-RSF Step 3 — deployment {year}; fixed 1% floor', fontsize=14)
        fig.savefig(dest/f'season_profiles_{year}.svg')
        fig.savefig(dest/f'season_profiles_{year}.png', dpi=150)
        plt.close(fig)
    report = out/'execution_notes_zh.md'
    text = report.read_text()
    marker='[逐年半月季节曲线数值](season_profiles.csv)，每个半月为 1–15 日或 16 日至月末；下限固定 1%。'
    assert text.count(marker)==1
    images='\n\n'.join(f'![{y} 年半月季节曲线](figures/season_profiles_{y}.png)' for y in [2023,2024,2025])
    report.write_text(text.replace(marker, marker+'\n\n虚线为 shift 组合；重叠曲线保留，表示相同季节因子在不同借用方案中复用。\n\n'+images))
    print('Three annual aggregate profile figures saved')


if __name__ == '__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,required=True)
    main(ap.parse_args().root)
