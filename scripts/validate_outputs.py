"""Check aggregate identities, release separation and final figure files."""
import hashlib
import numpy as np
import pandas as pd
from PIL import Image, ImageChops

from paths import TABLES as T, FIGURES, RENDERED, NDB, check_tables
from fy2023_switch import compare_other_years

check_tables()
a = pd.read_csv(T / 'long_product_age.csv')
a = a[a.population == 'main']
t = pd.read_csv(T / 't1_class_by_year.csv')
for y, b in a.groupby('year'):
    for scope in ['combined', '院外', '院内']:
        c = b if scope == 'combined' else b[b.setting == scope]
        d = t[(t.year == y) & (t.scope == scope)]
        assert np.isclose(c.quantity.sum(), d.quantity.sum())
        assert np.isclose(c.person_months.sum(), d.person_months.sum())
        assert np.isclose(d.share_all.sum(), 1)
        assert np.isclose(d.share_LEP_DNG05.sum(), 1)
for f in T.glob("*.csv"):
    # t15 was introduced as plain UTF-8. All earlier CSVs have a BOM.
    assert f.read_bytes().startswith(b"\xef\xbb\xbf") == (f.name != "t15_formulation_copay_v19.csv"), f.name
for _, r in pd.read_csv(T / 'source_manifest.csv').iterrows():
    p = NDB / r.file
    assert hashlib.sha256(p.read_bytes()).hexdigest() == r.sha256
c = pd.read_csv(T / 't4_cost.csv')
assert np.allclose(c.copay_30pct, c.mean_cost_28days * 0.3, equal_nan=True)
for _, r in c.iterrows():
    b = a[a.year == r.year]
    if r.scope != 'combined':
        b = b[b.setting == r.scope]
    b = b[b['class'] == r['class']]
    if r.ingredient != 'all':
        b = b[b.ingredient == r.ingredient]
    if r.regimen != 'all':
        b = b[b.regimen == r.regimen]
    expected = (b.quantity * b.price).sum() / b.person_months.sum() if b.person_months.sum() else np.nan
    assert np.isclose(expected, r.mean_cost_28days, equal_nan=True)
m = pd.read_csv(T / 't6_monthly_fy2024.csv')
for _, b in m.groupby(['scope', 'month', 'group']):
    expected = b.loc[b.status != 'generic', 'quantity'].sum() / b.quantity.sum()
    assert np.allclose(b.originator_share, expected)
print("PASS: annual reconciliation, denominators, cost formulas, monthly originator shares, encodings and source hashes.")
compare_other_years(T, print)
assert set(a[a.year == 2023].source.str.contains('r10_FY2023_公費含まない/')) == {True}
inc = pd.read_csv(T / 'long_product_age.csv')
inc = inc[inc.population == 'fy2023_public_included']
assert set(inc.year) == {2023} and inc.source.nunique() == 2
s = pd.read_csv(T / 't11_fy2023_public_expense_sensitivity.csv')
assert len(s) == 57 and set(s.year) == {2023}
assert np.allclose(s.including_public - s.main_excluding_public, s.difference, equal_nan=True)
print('PASS: FY2023 population separation and sensitivity differences')

# Verify the final numbering separately from the renderer and the export step.
expected = {
    "Figure1_trend": "fig1_trend",
    "Figure2_age_ushape": "fig2_age_ushape",
    "Figure3_population_use_by_age": "fig3_population_use_by_age",
    "Figure4_cost": "fig4_cost_v19",
    "Figure5_selective_care": "fig4_selective_care",
    "FigureS1_lep_composition": "figS1_lep_composition",
    "FigureS2_population_use": "figS2_population_use",
}
for ext in ("png", "pdf", "tif"):
    assert {p.stem for p in FIGURES.glob("*." + ext)} == set(expected)
    for label, source in expected.items():
        data = (FIGURES / f"{label}.{ext}").read_bytes()
        assert data and data == (RENDERED / f"{source}.{ext}").read_bytes(), label
        if ext == "pdf":
            assert data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF"), label
for label in expected:
    with Image.open(FIGURES / f"{label}.png") as png, Image.open(FIGURES / f"{label}.tif") as tif:
        assert png.size == tif.size, label
        assert min(png.info["dpi"]) >= 299.99 and min(tif.info["dpi"]) >= 300, label
        assert tif.info["compression"] == "tiff_lzw", label
        assert ImageChops.difference(png.convert("RGB"), tif.convert("RGB")).getbbox() is None, label
print("PASS: 5 main and 2 supplementary figures, 21 matching exports, 300 dpi, LZW TIFF and equal RGB pixels.")
