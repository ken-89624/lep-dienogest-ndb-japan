"""Create the v18 figure and verify its actual artists and exported files against t13."""
import csv
import hashlib
import json
import re
import subprocess
from decimal import Decimal
from pathlib import Path

from paths import QC as QA, TABLES, RENDERED, set_plot_environment

set_plot_environment()
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.text import Text
from PIL import Image
import numpy as np

SOURCE = TABLES / 't13_population_equivalent_use.csv'
FIGURE = RENDERED / 'fig3_population_use_by_age'
AGE = [f'{i}-{i+4}歳' for i in range(10, 55, 5)]
CLASSES = [('LEP', 'LEP', '#2a78d6', 'o'), ('DNG0.5', 'DNG 0.5 mg', '#eb6834', 's'),
           ('DNG1', 'DNG 1 mg', '#8a3a12', '^'), ('all', 'Total', '#52514e', 'D')]
# Age order runs from violet through plum to teal/green. Shapes also distinguish neighbours.
AGE_COLORS = ['#452062', '#7e458f', '#b65f91', '#9b2d65', '#645484',
              '#236571', '#16897f', '#4f8a45', '#304e2e']
AGE_MARKERS = ['o', 's', '^', 'D', 'v', 'P', 'X', '<', '>']


def label_ends(fig, ax):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    ends = sorted((line.get_ydata()[-1], line) for line in ax.lines)
    previous = -1e6
    labels = []
    for value, line in ends:
        x, y = ax.transData.transform((2024, value))
        screen_y = max(y, previous + fig.dpi * 12 / 72)
        previous = screen_y
        target_y = ax.transData.inverted().transform((x, screen_y))[1]
        label = ax.text(2024.50, target_y, line.get_label(), va='center', ha='left',
                        fontsize=8.5, color='#252525', clip_on=False)
        ax.annotate('', (2024.43,target_y), (2024.05,value),
                    arrowprops={'arrowstyle':'-', 'color':line.get_color(), 'lw':.7,
                                'shrinkA':0,'shrinkB':0}, annotation_clip=False)
        labels.append(label)
    boxes = [t.get_window_extent(renderer) for t in labels]
    assert all(fig.bbox.contains(x, y) for b in boxes for x, y in b.get_points())
    assert all(not a.overlaps(b) for i, a in enumerate(boxes) for b in boxes[i + 1:])
    return [box.bounds for box in boxes]


def main():
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    with SOURCE.open(encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    plt.rcParams.update({'font.family':'Arial', 'font.size':10, 'pdf.fonttype':42,
                         'axes.spines.top':False, 'axes.spines.right':False,
                         'axes.labelcolor':'#252525', 'text.color':'#252525'})
    fig = plt.figure(figsize=(8, 6.9), dpi=100)
    grid = fig.add_gridspec(2,2, left=.095,right=.875,bottom=.09,top=.965,
                            width_ratios=[1,1], height_ratios=[1.08,1],hspace=.55,wspace=.66)
    axes = [fig.add_subplot(grid[0,:]), fig.add_subplot(grid[1, 0]), fig.add_subplot(grid[1, 1])]
    panels = [[(a, 'all', a[:-1].replace('-', '–'), c, m) for a, c, m in zip(AGE, AGE_COLORS, AGE_MARKERS)]]
    panels.extend([[(age, *item) for item in CLASSES] for age in ('25-29歳', '45-49歳')])
    boxes = {}
    for i, (ax, series) in enumerate(zip(axes, panels)):
        ax.set(xlabel='Fiscal year',ylabel='Population-equivalent use (%)',xlim=(2013.8,2024.25),
               ylim=(0,[9.5,9.5,3.6][i]),xticks=list(range(2014,2025,2)),
               yticks=[0,2,4,6,8] if i<2 else [0,1,2,3])
        ax.tick_params(labelsize=9)
        ax.set_title('ABC' [i], loc='left', fontsize=12, fontweight='bold', pad=7)
        if i:
            ax.text(.12,1.025,['','Ages 25–29 years','Ages 45–49 years'][i],
                    transform=ax.transAxes,fontsize=9,va='bottom')
        ax.set_axisbelow(True)
        ax.grid(axis='y', color='#e6e6e6', lw=0.6)
        for age, cls, label, color, marker in series:
            data = sorted((int(r['year']),float(Decimal(r['pop_equiv_use'])*100)) for r in rows
                          if r['age']==age and r['class']==cls and (cls!='DNG0.5' or int(r['year'])>=2020))
            x, y = zip(*data)
            ax.plot(x,y,color=color,marker=marker,ms=3.3,lw=1.6,label=label,
                    gid=f'{age}/{cls}')
        boxes['ABC' [i]] = label_ends(fig, ax)
    # The heading shares the left edge of the age labels, above their highest extent.
    ax = axes[0]
    label_x, label_top = boxes['A'][-1][:2]
    label_top += boxes['A'][-1][3]
    heading = ax.annotate('Age (years)', (label_x, label_top), xycoords='figure pixels',
                          xytext=(0, 3), textcoords='offset points', fontsize=8.5,
                          ha='left', va='bottom', color='#252525')
    # Convert display pixels to figure fractions so export DPI does not move the heading.
    heading.xy = fig.transFigure.inverted().transform((label_x, label_top))
    heading.xycoords = 'figure fraction'
    fig.canvas.draw()
    hb = heading.get_window_extent(fig.canvas.get_renderer())
    assert abs(hb.x0 - label_x) < 0.01 and hb.y0 > max(y + h for x, y, w, h in boxes['A'])
    assert all(fig.bbox.contains(x, y) for x, y in hb.get_points())
    tick_gaps = {}
    for panel, axis in zip('ABC', axes):
        assert list(axis.get_xticks()) == list(range(2014, 2025, 2))
        labels = axis.get_xticklabels()
        assert [label.get_text() for label in labels] == [str(y) for y in range(2014, 2025, 2)]
        extents = [label.get_window_extent(fig.canvas.get_renderer()) for label in labels]
        gaps = [b.x0 - a.x1 for a, b in zip(extents, extents[1:])]
        assert min(gaps) > 2 and all(fig.bbox.contains(*xy) for e in extents for xy in e.get_points()), panel
        tick_gaps[panel] = min(gaps)
    # Independent reconstruction from exact decimal cells and prescribed series keys, in artist order.
    lookup = {(int(r['year']), r['age'], r['class']): Decimal(r['pop_equiv_use']) for r in rows}
    assert len(lookup) == len(rows)
    v14 = json.loads((QA / 'figure_values_v14.json').read_text(encoding="utf-8"))
    records = {}
    for i, ax in enumerate(axes):
        expected = [(a, 'all') for a in AGE] if i == 0 else [
            (['', '25-29歳', '45-49歳'][i], c)
            for c, *_ in CLASSES
        ]
        assert len(ax.lines) == len(expected)
        for line, (age, cls) in zip(ax.lines, expected):
            years = list(range(2020 if cls == 'DNG0.5' else 2014, 2025))
            assert list(line.get_xdata()) == years and line.get_gid() == f'{age}/{cls}'
            np.testing.assert_array_equal(line.get_ydata(), [float(lookup[y, age, cls] * 100) for y in years])
            if i:
                assert line.get_color() == v14['styles']['FS2/' + cls]['color']
            records['ABC' [i] + '/' + line.get_gid()] = {
                'fy': years,
                'percent': line.get_ydata().tolist(),
                'color': line.get_color()
            }
        assert not any(ax.spines[s].get_visible() for s in ['top', 'right'])
        assert all(l.get_visible() and l.get_color() == '#e6e6e6' for l in ax.get_ygridlines())
    assert all(t.get_fontfamily() == ['Arial'] for t in fig.findobj(Text))
    assert plt.rcParams['font.size'] == 10 and plt.rcParams['pdf.fonttype'] == 42
    for ext in ('png', 'pdf', 'tif'):
        fig.savefig(
            FIGURE.with_suffix('.' + ext),
            dpi=300,
            **({'pil_kwargs': {'compression': 'tiff_lzw'}} if ext == 'tif' else {})
        )
    for ext in ('png', 'tif'):
        with Image.open(FIGURE.with_suffix('.' + ext)) as im:
            assert im.size == (2400, 2070) and min(im.info['dpi']) >= 299.99
            if ext == 'tif':
                assert im.info['compression'] == 'tiff_lzw'
    with Image.open(RENDERED / 'fig2_age_ushape.tif') as old:
        assert old.width == 2400
    pdf = FIGURE.with_suffix('.pdf')
    # Check the exported PDF with the same Poppler suite used for font inspection.
    info = subprocess.check_output(["pdfinfo", "-box", str(pdf)], text=True)
    assert re.search(r"^Pages:\s+1\s*$", info, re.MULTILINE), info
    box = next(line for line in info.splitlines() if line.startswith("MediaBox:"))
    x0, y0, x1, y1 = map(float, box.split()[1:])
    assert np.allclose([x1 - x0, y1 - y0], [576, 496.8])
    text = subprocess.check_output(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"],
                                   encoding="utf-8")
    assert text.count("Age (years)") == 1
    fonts = subprocess.check_output(["pdffonts", str(pdf)], text=True)
    entries = fonts.splitlines()[2:]
    assert len(entries) >= 2
    assert all("Arial" in s and "CID TrueType" in s and s.split()[-5] == "yes" for s in entries)
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == digest
    log={'source_sha256':digest,'font':Path(findfont(FontProperties(family='Arial'),fallback_to_default=False)).name,
         'fiscal_year_ticks':list(range(2014,2025,2)), 'min_tick_gap_px_at_100dpi':tick_gaps,
         'pdf_fonts':fonts,'series':records,'direct_label_boxes_px_at_100dpi':boxes,
         'age_heading_box_px_at_100dpi':hb.bounds, 'raster_px':[2400,2070],'dpi':300,'tiff_compression':'LZW','pdf_size_pt':[576,496.8]}
    (QA / 'figure3_artists.json').write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding='utf-8')
    print(
        'PASS:',
        len(records),
        'series;',
        sum(len(v['fy']) for v in records.values()),
        'FY/value pairs independently matched to t13. All direct labels disjoint; B/C hues match S2.'
    )
    print('Fiscal years 2014–2024 in two-year steps; minimum tick-label gaps at 100 dpi:', tick_gaps)
    print('8 × 6.9 in; PNG/TIFF 2400 × 2070 px, 300 dpi; TIFF LZW; base Arial 10 pt; PDF Type 42.\n' + fonts)
    plt.close(fig)


if __name__ == '__main__':
    main()
