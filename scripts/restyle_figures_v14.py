#!/usr/bin/env python3
"""Offline styling only; input data are existing output/tables CSVs.
Actual plotted artists are recorded for independent validation.
"""
import json
import hashlib

from paths import QC, TABLES as T, RENDERED as F, set_plot_environment

set_plot_environment()
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
assert 'Arial' in {f.name for f in font_manager.fontManager.ttflist}
plt.rcParams.update({'font.family':'Arial','font.size':10,'pdf.fonttype':42,
 'axes.spines.top':False,'axes.spines.right':False,'text.color':'#252525',
 'axes.labelcolor':'#252525','xtick.color':'#252525','ytick.color':'#252525',
 'lines.linewidth':1.8,'lines.markersize':3.5})
COL = ['#2a78d6', '#eb6834', '#8a3a12', '#008300', '#e87ba4', '#8a2f9e']
CL = ['LEP', 'DNG0.5', 'DNG1']
N = ['LEP', 'DNG 0.5 mg', 'DNG 1 mg']
AGES = [f'{x}-{x+4}歳' for x in range(10, 55, 5)]
records = {}
artists = {}


def read(n):
    return pd.read_csv(T / (n + '.csv'))


def line(ax, key, x, y, label, color, **kw):
    a, = ax.plot(x, y, label=label, color=color, marker=kw.pop('marker', 'o'), **kw)
    artists[key] = ('line', a)
    return a


def bars(ax, key, x, y, bottom, label, color, alpha=1.0):
    a = ax.bar(
        x,
        y,
        bottom=bottom,
        label=label,
        color=matplotlib.colors.to_rgba(color, alpha),
        edgecolor='white',
        linewidth=1.0,
        width=0.72
    )
    artists[key] = ('bar', a)
    return a


def endpoint(ax, a, dy=0):
    x, y = a.get_data()
    valid = np.flatnonzero(np.isfinite(y))
    i = valid[-1]
    ax.annotate(a.get_label(),(x[i],y[i]),xytext=(8,dy),textcoords='offset points',
     va='center',fontsize=9,color='#252525',annotation_clip=False,
     arrowprops=dict(arrowstyle='-',color='#777777',lw=.5) if dy else None)


def style(ax):
    ax.set_axisbelow(True)
    ax.grid(axis='y', color='#e6e6e6', lw=0.6)


def finish(fig, name, rect=None):
    for ax in fig.axes:
        style(ax)
    fig.tight_layout(rect=rect or (0, 0, 1, 1))
    target = F
    for ext in ['png', 'pdf', 'tif']:
        p = target / (name + '.' + ext)
        fig.savefig(p, dpi=300, **({'pil_kwargs': {'compression': 'tiff_lzw'}} if ext == 'tif' else {}))
    plt.close(fig)


def main():
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in T.glob('*.csv')}
    t1 = read('t1_class_by_year')
    t2 = read('t2_age_share_by_year')
    t4 = read('t4_cost')
    t7 = read('t7_lep_composition')
    rates = read('t13_population_equivalent_use')
    p = t1[t1.scope == 'combined'].pivot(index='year', columns='class', values='person_months').fillna(0)
    fig, ax = plt.subplots(figsize=(9, 5))
    bottom = np.zeros(len(p))
    # Stacked areas retain the original continuous annual geometry.
    for j, c in enumerate(CL):
        y = p[c].to_numpy() / 1e6
        a = ax.fill_between(
            p.index,
            bottom,
            bottom + y,
            color=COL[j],
            label=N[j],
            edgecolor='white',
            linewidth=1.0
        )
        artists['F1/' + c] = ('area', (p.index.to_numpy(), y.copy(), bottom.copy(), a))
        ax.text(2024.15, bottom[-1] + y[-1] / 2, N[j], va='center', fontsize=9)
        bottom += y
    ax.axvline(2020, color='#777777', ls=':', lw=1)
    ax.text(
        0.53,
        0.97,
        'FY2020: management fee introduced\nMay 2020: DNG 0.5 mg launch',
        transform=ax.transAxes,
        va='top',
        fontsize=8
    )
    ax.set(
        xlabel='Fiscal year',
        ylabel='Treatment-months (millions)',
        xlim=(2014, 2026),
        xticks=range(2014, 2025, 2),
        ylim=(0, 20)
    )
    ax.legend(loc='upper left', frameon=False)
    finish(fig, 'fig1_trend')
    fig, axes = plt.subplots(2, 1, figsize=(8, 9))
    ax = axes[0]
    for j, y in enumerate(range(2020, 2025)):
        z = t2[(t2.scope == 'combined') & (t2.year == y)].set_index('age').reindex(AGES)
        a = line(
            ax,
            'F2A/' + str(y),
            np.arange(9),
            z.DNG05_share.to_numpy() * 100,
            f'FY{y}',
            ['#0072B2', '#E69F00', '#009E73', '#CC79A7', '#D55E00'][j],
            alpha=1.0,
            lw=1.6,
            marker=['o', 's', '^', 'D', 'v'][j]
        )
        endpoint(ax, a, [4, 0, 0, 0, 0][j])
    ax.set(
        xticks=range(9),
        xticklabels=[a[:-1].replace('-', '–') for a in AGES],
        xlabel='Age (years)',
        ylabel='DNG 0.5 mg share (%)',
        ylim=(0, 100),
        xlim=(-0.25, 9.7)
    )
    ax.set_title('A', loc='left', fontweight='bold')
    ax = axes[1]
    bottom = np.zeros(9)
    for j, c in enumerate(CL):
        z = rates[(rates.year == 2024) & (rates['class'] == c)].set_index('age').loc[AGES].pop_equiv_use.to_numpy() * 100
        bars(ax, 'F2B/' + c, np.arange(9), z, bottom, N[j], COL[j])
        bottom += z
    ax.set(
        xticks=range(9),
        xticklabels=[a[:-1].replace('-', '–') for a in AGES],
        xlabel='Age (years)',
        ylabel='Population-equivalent use (%)',
        ylim=(0, 10),
        xlim=(-0.6, 8.6)
    )
    ax.legend(frameon=False, loc='upper right', fontsize=9)
    ax.set_title('B   FY2024', loc='left', fontweight='bold')
    finish(fig, 'fig2_age_ushape')
    fig, ax = plt.subplots(figsize=(8, 5))
    b = t4[(t4.scope == 'combined') & (t4.ingredient == 'all') & (t4.regimen == 'all')]
    for j, (c, col, label, color) in enumerate([
        ('LEP', 'copay_30pct', 'LEP overall', COL[0]),
        ('LEP', 'originator_copay_30pct', 'LEP originator', '#174b85'),
        ('LEP', 'generic_copay_30pct', 'LEP generic', '#7fb0ea'),
        ('DNG0.5', 'copay_30pct', 'DNG 0.5 mg', COL[1])
    ]):
        z = b[b['class'] == c]
        a = line(
            ax,
            'F3/' + label,
            z.year.to_numpy(),
            z[col].to_numpy(),
            label,
            color,
            alpha=1.0,
            lw=[2.8, 1.4, 1.4, 1.8][j],
            marker=['o', 's', '^', 'D'][j]
        )
        endpoint(ax, a, [12, 0, 0, -10][j])
    ax.set(
        xlabel='Fiscal year',
        ylabel='Estimated drug copayment per treatment-month (JPY)',
        ylim=(0, 3100),
        xlim=(2013.6, 2027.8),
        xticks=range(2014, 2025, 2)
    )
    ax.legend(frameon=False, loc='upper left', fontsize=9)
    finish(fig, 'fig3_cost')
    share = read('t6_monthly_fy2024')[['scope', 'month', 'group', 'originator_share']].drop_duplicates()
    months = sorted(share.month.unique())
    fig, ax = plt.subplots(figsize=(9, 5))
    for j, g in enumerate(['NET/EE', 'DNG0.5', 'DNG1', 'DRSP/EE cyclic']):
        z = share[(share.scope == 'combined') & (share.group == g)].set_index('month').reindex(months)
        a = line(
            ax,
            'F4/' + g,
            np.arange(12),
            z.originator_share.to_numpy() * 100,
            {'DNG0.5': N[1], 'DNG1': N[2]}.get(g, g),
            [COL[5], COL[1], COL[2], COL[0]][j],
            lw=1.2 if j == 3 else 1.8,
            marker=['o', 's', '^', 'D'][j]
        )
        endpoint(ax, a, [0, 4, -7, 0][j])
    ax.axvline(6, ls=':', color='#777777', lw=1)
    ax.text(6.15, 11.5, 'Oct 2024: selective care', fontsize=8, va='top')
    ax.set(
        xticks=range(12),
        xticklabels=[pd.Timestamp(x + '-01').strftime('%b %Y') for x in months],
        xlabel='Calendar month',
        ylabel='Originator share of tablets (%)',
        ylim=(0, 12),
        xlim=(-0.3, 14.5)
    )
    ax.tick_params(axis='x', rotation=45)
    ax.legend(frameon=False, loc='upper right', fontsize=9)
    finish(fig, 'fig4_selective_care')
    b = t7[t7.scope == 'combined'].copy()
    b['label'] = b.ingredient + ' / ' + b.regimen
    p = b.pivot(index='year', columns='label', values='share').fillna(0)
    fig, ax = plt.subplots(figsize=(10, 6))
    bottom = np.zeros(len(p))
    s1_style = {
        'DRSP/EE / cyclic': (COL[0], 1.0),
        'DRSP/EE / flexible': (COL[0], 0.65),
        'E4/DRSP / cyclic': (COL[0], 0.3),
        'NET/EE 0.035 / cyclic': (COL[5], 1.0),
        'NET/EE 0.02 / cyclic': (COL[5], 0.27),
        'LNG/EE / cyclic_or_extended': (COL[3], 1.0)
    }
    assert set(p.columns) == set(s1_style)
    for j, c in enumerate(p):
        z = p[c].to_numpy() * 100
        bars(
            ax,
            'FS1/' + c,
            p.index.to_numpy(),
            z,
            bottom,
            c.replace(
                'cyclic_or_extended',
                'cyclic or extended'
            ).replace('flexible', 'flexible extended') + (' (<1%, FY2024 only)' if c.startswith('E4/DRSP') else ''),
            *s1_style[c]
        )
        bottom += z
        if j < len(p.columns) - 1:
            for i in range(len(p) - 1):
                ax.plot(
                    [p.index[i] + 0.36, p.index[i + 1] - 0.36],
                    bottom[i:i + 2],
                    color='#777777',
                    ls=':',
                    lw=0.7
                )
    ax.set(xlabel='Fiscal year', ylabel='Share of LEP treatment-months (%)', ylim=(0, 100), xticks=p.index)
    # Top layer first, matching the visible stack from top to bottom.
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(
        handles[::-1],
        labels[::-1],
        loc='upper center',
        bbox_to_anchor=(0.5, -0.14),
        ncol=1,
        fontsize=8,
        frameon=False
    )
    finish(fig, 'figS1_lep_composition')
    fig, ax = plt.subplots(figsize=(8, 5))
    for j, c in enumerate(CL + ['all']):
        z = rates[(rates.age == '10-54歳') & (rates['class'] == c)]
        if c == 'DNG0.5':
            z = z[z.year >= 2020]
        a = line(
            ax,
            'FS2/' + c,
            z.year.to_numpy(),
            z.pop_equiv_use.to_numpy() * 100,
            (N + ['All three classes'])[j],
            (COL[:3] + ['#52514e'])[j],
            marker=['o', 's', '^', 'D'][j]
        )
        endpoint(ax, a)
    ax.set(
        xlabel='Fiscal year',
        ylabel='Population-equivalent use (%)',
        ylim=(0, 5),
        xlim=(2013.6, 2028),
        xticks=range(2014, 2025, 2)
    )
    ax.legend(frameon=False, loc='upper left')
    finish(fig, 'figS2_population_use')
    for key, (kind, a) in artists.items():
        if kind == 'line':
            x, y = a.get_data()
            rec = dict(x=list(map(float, x)), y=list(map(float, y)))
        elif kind == 'bar':
            rec = dict(
                x=[r.get_x() + r.get_width() / 2 for r in a],
                y=[r.get_height() for r in a],
                bottom=[r.get_y() for r in a]
            )
        else:
            x, y, b, _ = a
            rec = dict(x=x.tolist(), y=y.tolist(), bottom=b.tolist())
        records[key] = rec
    styles = {}
    for key, (kind, a) in artists.items():
        if kind == 'line':
            styles[key] = {
                'color': a.get_color(),
                'alpha': a.get_alpha() if a.get_alpha() is not None else 1.0,
                'linewidth': a.get_linewidth()
            }
        elif kind == 'bar':
            styles[key] = {
                'facecolor_rgba': list(a[0].get_facecolor()),
                'alpha': a[0].get_facecolor()[3],
                'edgecolor_rgba': list(a[0].get_edgecolor()),
                'linewidth': a[0].get_linewidth()
            }
        else:
            styles[key] = {
                'facecolor_rgba': a[3].get_facecolor().tolist(),
                'alpha': 1.0,
                'linewidth': a[3].get_linewidth().tolist()
            }
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in T.glob('*.csv')}
    assert before == after
    (QC / 'figure_values_v14.json').write_text(
        json.dumps({'series': records, 'styles': styles, 'csv_sha256': before}, indent=2, allow_nan=True),
        encoding='utf-8'
    )
    print(f'PASS: six figures, 18 files rendered; {len(records)} plotted series recorded; CSVs unchanged')


if __name__ == '__main__':
    main()
