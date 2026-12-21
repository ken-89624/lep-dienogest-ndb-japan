#!/usr/bin/env python3
"""Independent original-code transformations vs serialized plotted artists.
Does not import restyle or execute analysis; never modifies input CSVs.
"""
import json
import hashlib

import numpy as np
import pandas as pd
from PIL import Image

from paths import QC, RENDERED as F, FIGURES, TABLES as T, set_plot_environment

set_plot_environment()


def read(n):
    return pd.read_csv(T / (n + '.csv'))


def main():
    actual = json.loads((QC / 'figure_values_v14.json').read_text(encoding='utf-8'))
    expected = {}

    def add(key, x, y, bottom=None):
        expected[key] = {'x': np.asarray(x, dtype=float), 'y': np.asarray(y, dtype=float)}
        if bottom is not None:
            expected[key]['bottom'] = np.asarray(bottom, dtype=float).copy()
    classes = ['LEP', 'DNG0.5', 'DNG1']
    ages = [f'{i}-{i+4}歳' for i in range(10, 55, 5)]
    # run_all.py: pivot, explicit zero fill, million scale, original class order.
    t = read('t1_class_by_year')
    p = t[t.scope == 'combined'].pivot(index='year', columns='class', values='person_months').fillna(0)
    bottom = np.zeros(len(p))
    for c in classes:
        y = p[c].to_numpy() / 1e6
        add('F1/' + c, p.index, y, bottom)
        bottom += y
    # population_rates_v12.py: original panel A from t2, original panel B from t13.
    t = read('t2_age_share_by_year')
    for year in range(2020, 2025):
        z = t[(t.scope == 'combined') & (t.year == year)].set_index('age').reindex(ages)
        add('F2A/' + str(year), range(9), z.DNG05_share * 100)
    rates = read('t13_population_equivalent_use')
    bottom = np.zeros(9)
    for c in classes:
        z = rates[(rates.year == 2024) & (rates['class'] == c)].set_index('age').loc[ages].pop_equiv_use.to_numpy() * 100
        add('F2B/' + c, range(9), z, bottom)
        bottom += z
    # run_all.py: retain absent categories as NaN, without interpolation/zero fill.
    t = read('t4_cost')
    t = t[(t.scope == 'combined') & (t.ingredient == 'all') & (t.regimen == 'all')]
    for c, col, label in [
        ('LEP', 'copay_30pct', 'LEP overall'),
        ('LEP', 'originator_copay_30pct', 'LEP originator'),
        ('LEP', 'generic_copay_30pct', 'LEP generic'),
        ('DNG0.5', 'copay_30pct', 'DNG 0.5 mg')
    ]:
        z = t[t['class'] == c]
        add('F3/' + label, z.year, z[col])
    assert np.isnan(expected['F3/LEP generic']['y'][0])
    assert expected['F3/DNG 0.5 mg']['x'][0] == 2020
    t = read('t6_monthly_fy2024')[['scope', 'month', 'group', 'originator_share']].drop_duplicates()
    months = sorted(t.month.unique())
    for group in ['NET/EE', 'DNG0.5', 'DNG1', 'DRSP/EE cyclic']:
        z = t[(t.scope == 'combined') & (t.group == group)].set_index('month').reindex(months)
        add('F4/' + group, range(12), z.originator_share * 100)
    t = read('t7_lep_composition')
    t = t[t.scope == 'combined'].copy()
    t['label'] = t.ingredient + ' / ' + t.regimen
    p = t.pivot(index='year', columns='label', values='share').fillna(0)
    bottom = np.zeros(len(p))
    for c in p:
        y = p[c].to_numpy() * 100
        add('FS1/' + c, p.index, y, bottom)
        bottom += y
    for c in classes + ['all']:
        z = rates[(rates.age == '10-54歳') & (rates['class'] == c)]
        if c == 'DNG0.5':
            z = z[z.year >= 2020]
        add('FS2/' + c, z.year, z.pop_equiv_use * 100)
    assert expected['FS2/DNG0.5']['x'][0] == 2020
    assert set(actual['series']) == set(expected)
    # Independent fixed styling requirements for the v14 renderings.
    from matplotlib.colors import to_rgba
    for key, color in {
        'F2A/2020': '#0072B2',
        'F2A/2021': '#E69F00',
        'F2A/2022': '#009E73',
        'F2A/2023': '#CC79A7',
        'F2A/2024': '#D55E00',
        'F3/LEP overall': '#2a78d6',
        'F3/LEP originator': '#174b85',
        'F3/LEP generic': '#7fb0ea'
    }.items():
        assert actual['styles'][key]['alpha'] == 1.0, key
        assert actual['styles'][key]['color'].lower() == color.lower(), key  # Preserve Figure 2A and the legacy LEP series.
    for label, width in [
        ('LEP overall', 2.8),
        ('LEP originator', 1.4),
        ('LEP generic', 1.4),
        ('DNG 0.5 mg', 1.8)
    ]:
        assert actual['styles']['F3/' + label]['linewidth'] == width
    assert actual['styles']['F3/DNG 0.5 mg']['color'] == '#eb6834'
    assert actual['styles']['F3/DNG 0.5 mg']['alpha'] == 1.0
    for label, color, alpha in [
        ('DRSP/EE / cyclic', '#2a78d6', 1.0),
        ('DRSP/EE / flexible', '#2a78d6', 0.65),
        ('E4/DRSP / cyclic', '#2a78d6', 0.3),
        ('NET/EE 0.035 / cyclic', '#8a2f9e', 1.0),
        ('NET/EE 0.02 / cyclic', '#8a2f9e', 0.27),
        ('LNG/EE / cyclic_or_extended', '#008300', 1.0)
    ]:
        rec = actual['styles']['FS1/' + label]
        np.testing.assert_array_equal(rec['facecolor_rgba'], to_rgba(color, alpha))
        assert rec['edgecolor_rgba'] == [1.0, 1.0, 1.0, 1.0]
    for key in ['F1/' + c for c in classes] + ['F2B/' + c for c in classes]:
        assert actual['styles'][key]['alpha'] == 1.0, key
    # Fixed semantic hues; requirements are independent of serialized output.
    for prefix in ['F1/', 'F2B/', 'FS2/']:
        key = prefix + 'DNG1'
        rec = actual['styles'][key]
        if 'color' in rec:
            assert rec['color'] == '#8a3a12'
        else:
            np.testing.assert_array_equal(
                np.asarray(rec['facecolor_rgba']).reshape(-1, 4)[0],
                to_rgba('#8a3a12')
            )
    for key, color in [
        ('NET/EE', '#8a2f9e'),
        ('DRSP/EE cyclic', '#2a78d6'),
        ('DNG0.5', '#eb6834'),
        ('DNG1', '#8a3a12')
    ]:
        assert actual['styles']['F4/' + key]['color'] == color
    assert actual['styles']['F4/DRSP/EE cyclic']['linewidth'] < actual['styles']['F4/NET/EE']['linewidth']

    def lightness(color, alpha=1.0):
        rgb = np.array(to_rgba(color)[:3]) * alpha + (1 - alpha)
        linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        y = np.dot(linear, np.array([0.2126, 0.7152, 0.0722]))
        return 116 * np.cbrt(y) - 16 if y > 216 / 24389 else (24389 / 27) * y
    # Stacked class adjacency is LEP -> DNG0.5 -> DNG1.
    class_l = [lightness(c) for c in ['#2a78d6', '#eb6834', '#8a3a12']]
    print(
        'Class L*:',
        class_l,
        'all-pair differences:',
        [abs(class_l[i] - class_l[j]) for i in range(3) for j in range(i + 1, 3)]
    )
    assert abs(class_l[1] - class_l[2]) >= 15
    # Original CSV pivot order is retained: validate every adjacent S1 layer,
    # including alpha compositing on white before sRGB linearization.
    s1 = [lightness(*spec) for spec in [
        ('#2a78d6', 1.0),
        ('#2a78d6', 0.65),
        ('#2a78d6', 0.3),
        ('#008300', 1.0),
        ('#8a2f9e', 0.27),
        ('#8a2f9e', 1.0)
    ]]
    assert list(p.columns) == [
        'DRSP/EE / cyclic',
        'DRSP/EE / flexible',
        'E4/DRSP / cyclic',
        'LNG/EE / cyclic_or_extended',
        'NET/EE 0.02 / cyclic',
        'NET/EE 0.035 / cyclic'
    ]
    gaps = np.abs(np.diff(s1))
    assert np.all(gaps >= 15)
    visible_min = float('inf')
    for year, row in p.iterrows():
        visible = np.asarray(s1)[row.to_numpy() > 0]
        visible_min = min(visible_min, float(np.min(np.abs(np.diff(visible)))))
        assert np.all(np.abs(np.diff(visible)) >= 15), f'S1 visible adjacency FY{year}'
    print('S1 minimum actual-year adjacent L* difference:', visible_min)
    print('S1 bottom-to-top L*:', s1, 'adjacent differences:', gaps.tolist())
    print('PASS: fixed hue/alpha requirements, opaque Figure 1/2B fills and S1 white edges')
    count = 0
    for k, rec in expected.items():
        assert set(actual['series'][k]) == set(rec)
        for axis, v in rec.items():
            a = np.asarray(actual['series'][k][axis])
            if k.startswith(('F2B/', 'FS1/')):
                # Rectangle construction adds/subtracts the baseline: machine-rounding only.
                np.testing.assert_allclose(
                    a,
                    v,
                    rtol=1e-13,
                    atol=1e-12,
                    equal_nan=True,
                    err_msg=k + '/' + axis
                )
            else:
                np.testing.assert_array_equal(a, v, err_msg=k + '/' + axis)
            count += len(v)
    for name, digest in actual['csv_sha256'].items():
        assert hashlib.sha256((T / name).read_bytes()).hexdigest() == digest, name
    assert set(actual['csv_sha256']) == {path.name for path in T.glob('*.csv')}
    # Five v14 figures are in the manuscript. The old cost figure is checked separately.
    destinations = {
        "fig1_trend": FIGURES / "Figure1_trend",
        "fig2_age_ushape": FIGURES / "Figure2_age_ushape",
        "fig3_cost": QC / "legacy_cost_v14",
        "fig4_selective_care": FIGURES / "Figure5_selective_care",
        "figS1_lep_composition": FIGURES / "FigureS1_lep_composition",
        "figS2_population_use": FIGURES / "FigureS2_population_use",
    }
    for stem, target in destinations.items():
        d = F
        for ext in ['png', 'pdf', 'tif']:
            p = d / (stem + '.' + ext)
            assert p.is_file() and p.read_bytes() == target.with_suffix('.' + ext).read_bytes(), stem
        with Image.open(d / (stem + '.tif')) as im:
            assert im.info['compression'] == 'tiff_lzw'
            assert min(im.info['dpi']) >= 300
            with Image.open(d / (stem + '.png')) as png:
                assert im.size == png.size
                assert min(png.info['dpi']) >= 299.99
    print(f'PASS: {len(expected)} series; {count} coordinates/heights/baselines match (lines exact; bars rtol=1e-13, atol=1e-12; NaN preserved); CSV SHA256 unchanged; 18 local exports identical; TIFF LZW/300 dpi')


if __name__ == '__main__':
    main()
