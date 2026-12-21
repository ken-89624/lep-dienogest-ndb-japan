"""Derive selective-care fractions among originator tablets for each setting."""
import pandas as pd

from paths import TABLES as T

d = pd.read_csv(T / 't6_monthly_fy2024.csv')
d = d[d.month.between('2024-10', '2025-03')]
rows = []
for group in ['NET/EE', 'DNG0.5', 'DNG1']:
    for scope in ['院外', '院内', 'combined']:
        b = d[(d.group == group) & (d.scope == scope)]
        # If the in-house stratum is absent, derive it by subtraction.

        def total(status):
            if scope != '院内':
                return b.loc[b.status == status, 'quantity'].sum()
            return d.loc[
                (d.group == group) & (d.scope == 'combined') & (d.status == status),
                'quantity'
            ].sum() - d.loc[(d.group == group) & (d.scope == '院外') & (d.status == status), 'quantity'].sum()
        ordinary = total('originator')
        selective = total('selective_originator')
        rows.append(dict(
            group=group,
            scope=scope,
            period='2024-10_to_2025-03',
            ordinary_tablets=ordinary,
            selective_tablets=selective,
            all_originator_tablets=ordinary + selective,
            selective_fraction=selective / (ordinary + selective)
        ))
pd.DataFrame(rows).to_csv(T / 't12_selective_by_setting_v8.csv', index=False, encoding='utf-8-sig', lineterminator='\n')
print("Created t12 with nine group and setting combinations.")
