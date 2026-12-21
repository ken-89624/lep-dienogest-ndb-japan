# Insured estrogen–progestin and dienogest use and list-price-based copayments in Japan, 2014–2024: a descriptive study of national insurance claims aggregates

This repository reproduces the study's aggregate analyses and figures from Japanese public workbooks. It includes 30 CSV files, so readers can inspect the estimates without downloading the workbooks. The pipeline renders seven figures, six of which the article reports (Figures 1–4, S1 and S2). Figure files are generated locally and are not stored in the repository. The seventh belongs to an analysis described under [Analyses outside the article](#analyses-outside-the-article).

The annual series covers fiscal years (FY) 2014–2024. A Japanese fiscal year runs from April through the following March. Annual estimates use female outpatient tablet quantities for low-dose estrogen–progestin combinations (LEP) and dienogest (DNG) 0.5 mg and 1 mg. The FY2024 monthly analysis, which the article does not report, uses both sexes. The April–June 2025 reference data are separate.

## Run the analysis

To check the included tables against the recorded checksums, run this command from the repository root. It needs only Python's standard library.

```sh
python run_pipeline.py --check-tables
```

For a full rebuild, use a virtual environment with Python 3.15.1, the tested version. The direct dependencies are pinned in [requirements.txt](requirements.txt). The tested environment used pandas 3.1.0, NumPy 2.5.4, openpyxl 3.1.5, Matplotlib 3.11.2 and Pillow 13.0.0.

Install **Arial** (regular and bold) where Matplotlib can find it and put the Poppler commands `pdfinfo`, `pdftotext` and `pdffonts` on `PATH` (tested with Poppler 26.10.0). The figures use the noninteractive Agg backend. No desktop applications are needed. The following setup example uses a POSIX shell.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Obtain the workbooks below, then run the entire pipeline with the default input locations.

```sh
python run_pipeline.py
```

For files stored elsewhere, point each variable to the directory containing its own set of workbooks. Replace the example paths with local paths. Relative paths are resolved from the working directory.

```sh
NDB_DATA_DIR="../inputs/ndb" POPULATION_DATA_DIR="../inputs/population" python run_pipeline.py
```

The pipeline is offline. It verifies 39 workbook hashes before analysis, reads the workbooks without modifying them, rebuilds the tables, renders the figures and runs all seven validators. It can start with no `output/` directory. A rerun replaces the generated files there. Keep assertions enabled. Do not use Python optimization flags or set `PYTHONOPTIMIZE`.

## Input workbooks

[config/inputs.json](config/inputs.json) lists **every required filename, relative subdirectory and SHA-256 digest**. Use its `ndb` paths relative to `NDB_DATA_DIR` (default `data/raw/`) and its `population` paths relative to `POPULATION_DATA_DIR` (default `data/population/`). Download the original workbooks, extract the selected files from any ZIP archives and rename them to match the inventory. Preserve the Japanese characters and parentheses. Do not resave the workbooks in a spreadsheet editor. A revised or resaved workbook can have a different hash.

```text
data/
├── raw/
│   ├── r01_FY2014_院内.xlsx
│   ├── r01_FY2014_院外.xlsx
│   ├── ...                         (releases 2–9, two files per year)
│   ├── r10_FY2023_院内.xlsx
│   ├── r10_FY2023_院外.xlsx
│   ├── r10_FY2023_公費含まない/       (two workbooks)
│   ├── r11_FY2024_内服_公費含まない/  (four workbooks)
│   ├── r11_FY2024_内服_公費含む/      (four workbooks)
│   ├── r12_2025-04_公費含む/          (two workbooks)
│   ├── r12_2025-05_公費含む/          (two workbooks)
│   └── r12_2025-06_公費含む/          (two workbooks)
└── population/
    ├── pop_longterm2000-2020_t3_000013168603.xlsx
    ├── pop2024_t3_000040268912.xlsx
    └── pop2020_t3_000032166841.xlsx
```

### Ministry of Health, Labour and Welfare (MHLW) — NDB Open Data

Start at the [MHLW NDB Open Data release index](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000177182.html). Select outpatient oral prescription drugs (処方薬, 内服 or 内服薬) for both in-house dispensing (外来・院内) and out-of-hospital dispensing (外来・院外). Use **tablet quantity** tables by sex, age and therapeutic class (性年齢別薬効分類別数量). The FY2024 monthly files give quantities by month of care and therapeutic class (診療月別薬効分類別数量). Patient-count and prefecture tables are outside the analysis.

| Release and period | Workbooks | Use |
| --- | ---: | --- |
| [1–9](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000177182.html), FY2014–2022 | 18 | Two sex/age tables per FY, in order from release 1 (FY2014) to 9 (FY2022). Main series. |
| [10](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000177221_00016.html), FY2023 | 2 | [Archive excluding public-expense-only claims](https://www.mhlw.go.jp/content/12400000/001499737.zip). Place both sex/age tables in the `公費含まない` subdirectory for the main series. |
| [10](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000177221_00016.html), FY2023 | 2 | Inclusive [out-of-hospital](https://www.mhlw.go.jp/content/12400000/001495390.xlsx) and [in-house](https://www.mhlw.go.jp/content/12400000/001495396.xlsx) sex/age tables at the root of the NDB directory. Sensitivity analysis only. |
| [11](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000177221_00017.html), FY2024 | 4 | Excluding public-expense-only claims. Two sex/age tables for the main analyses and two monthly tables for the monthly analysis outside the article. |
| [11](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000177221_00017.html), FY2024 | 4 | Including public-expense-only claims. Two sex/age tables for sensitivity analysis. The two monthly tables enter only the manifest and worksheet-note checks. |
| [12](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000177182.html) (`r12` in the study manifest), April, May and June 2025 | 6 | Two inclusive sex/age tables per month for the separate three-month reference. |

The annual series excludes claims billed solely to public-expense programs. See the [NDB FAQ, Q003](https://www.mhlw.go.jp/content/12400000/001568663.pdf) and the explanatory notes for [release 10](https://www.mhlw.go.jp/content/12400000/001492909.pdf) and [release 11](https://www.mhlw.go.jp/content/12400000/001742571.pdf). The links come from archived source records. For releases 1–9 and the April–June reference files, the records identify the index and input filenames but do not provide individual release-page URLs. Link availability was not tested during offline packaging.

### Statistics Bureau of Japan — Population Estimates

Use [Population Estimates](https://www.stat.go.jp/data/jinsui/2.html), Table 3, total female population including foreign residents on October 1. The analysis converts thousands to persons. The input hashes identify the exact data vintages.

| e-Stat workbook | Role |
| --- | --- |
| [Long-term series, 2000–2020, Table 3](https://www.e-stat.go.jp/stat-search/file-download?statInfId=000013168603&fileKind=4) | 2014 from the 2000–2015 total-female sheet and 2015–2020 from the 2015–2020 sheet. |
| [2024 edition, Table 3](https://www.e-stat.go.jp/stat-search/file-download?statInfId=000040268912&fileKind=0) | 2021–2024 from sheet 第３表. The overlapping 2020 values are checked against the long-term series. |
| [2020 edition, Table 3](https://www.e-stat.go.jp/stat-search/file-download?statInfId=000032166841&fileKind=0) | Required for the recorded cross-check file and hash. It supplies no denominators. |

### Fee scenario

[config/fee_points_scenario_v14.csv](config/fee_points_scenario_v14.csv) contains the 19 fixed point values and item locators, including alternatives. The driver verifies all 19 rows. For FY2014, dispensing_21 and dispensing_28 apply to 21 and 28 dosing days. No fee-schedule PDFs are needed at runtime. The source records identify the FY2014 [medical schedule, Part 1](https://www.mhlw.go.jp/file/06-Seisakujouhou-12400000-Hokenkyoku/0000041341.pdf), [Part 5](https://www.mhlw.go.jp/file/06-Seisakujouhou-12400000-Hokenkyoku/0000041347.pdf) and [dispensing schedule](https://www.mhlw.go.jp/file/06-Seisakujouhou-12400000-Hokenkyoku/0000039461.pdf), and the FY2024 [medical](https://www.mhlw.go.jp/content/12404000/001251499.pdf) and [dispensing](https://www.mhlw.go.jp/content/12404000/001218733.pdf) schedules.

The scenario applies standardized follow-up and out-of-hospital dispensing fees to combined-setting drug estimates. It assumes one oral drug, the outpatient management add-on, no other add-ons or tests, JPY 10 per point and a 30% patient share. It uses the June 2024 schedule for the FY2024 scenario without weighting by month. The gynecological management fee is a separate reference calculation and is excluded from totals.

The [FY2014 dispensing instructions](https://www.mhlw.go.jp/file/06-Seisakujouhou-12400000-Hokenkyoku/0000041239.pdf#page=5) specify actual dosing days for prescriptions with tablet-free intervals (item 01, oral drugs). In t14 and its supporting detail t16 we use the scheduled dosing days for each FY2014 LEP formulation. Both NET/EE formulations have 21 dosing days and 7 tablet-free days (71 points for 15–21 days). We count the four placebo tablets in cyclic DRSP/EE as dosing days (28 days, 81 points for 22–30 days). These are modeled schedules. The aggregate data do not identify actual intake or billing.

We weight these points by FY2014 combined-setting LEP treatment-month shares in t7. Only the FY2014 28-day dispensing component changes. Three NET/EE cycles provide 63 dosing days, in the same FY2014 band as 84 days (at least 31 days, 89 points). Under the June 2024 schedule, 21 and 28 days both carry 50 management points (15–28 days), and 63 and 84 days both carry 60 (at least 29 days).

In [t16_dispensing_days_sensitivity.csv](output/tables/t16_dispensing_days_sensitivity.csv), the three ingredient rows give tablet counts, dosing days, dispensing points, treatment-months and shares. The weighted row reports the mean dispensing points, the full pharmacy copayment (including basic and medication history fees), the total and the unchanged FY2024 comparator. `total_change_pct` is 100 × (FY2024 total / weighted FY2014 total − 1). Neither the treatment-month denominator nor the t4 drug estimates change. Calculations use unrounded payments.

## Execution order and outputs

[run_pipeline.py](run_pipeline.py) runs each stage in a fresh Python process and stops at the first failure. [scripts/paths.py](scripts/paths.py) resolves inputs and outputs, loads the checksums and configures headless rendering. The version numbers in filenames identify the analysis or rendering step that introduced them.

| Step | Script in `scripts/` | Inputs and role |
| --- | --- | --- |
| 1 | `run_all.py` | Reads NDB source rows in therapeutic classes 248 and 249, assigns products, converts tablets to treatment-months and produces t1–t8, reference shares and quality checks. Calls both modules below. |
| 1a | `sensitivity_additions.py` | Reads the FY2024 inclusive release, compares it with the main series (t9), evaluates suppression scenarios (t10) and records cell A1 for all 36 NDB files. |
| 1b | `fy2023_switch.py` | Produces the FY2023 parallel-release comparison (t11), reconstructs the previous inclusive series and checks the effect of changing the FY2023 source. |
| 2 | `selective_by_setting_v8.py` | Uses t6 for October 2024 through March 2025 to build t12. Computes in-house quantities as combined minus out-of-hospital quantities. |
| 3 | `population_rates_v12.py` | Uses t1, t2 and population workbooks to build t13 and check quantities outside ages 10–54. |
| 4 | `total_copay_scenario_v14.py` | Uses t4, t7 and the fixed fee points to build six scenarios and a reference-only row in t14. |
| 4 (called by t14) | `dispensing_days_sensitivity.py` | Uses t4, t7 and the full fee configuration to build t16 for the FY2014 28-day LEP prescription. |
| 5 | `make_figure4_cost_v19.py` | Joins t3 and t4 to build t15 and Figure 4. Run before the next step so the complete CSV inventory is available for hashing. |
| 6 | `restyle_figures_v14.py` | Uses t1, t2, t4, t6, t7 and t13. Renders Figures 1, 2, S1 and S2, the `Figure5_selective_care` plot outside the article and a legacy cost plot for quality control. Records plotted values and styles. |
| 7 | `make_figure3_population_use_v18.py` | Uses t13, Figure 2 dimensions and the S2 style record from step 6. Renders Figure 3 and checks 175 plotted points, labels, dimensions and PDF fonts. |
| 8 | `run_pipeline.py` at the root | Exports the seven figures under numbered filenames and runs the seven checks below. |

### Reading the CSVs

The files in [output/tables](output/tables/) retain the original numerical precision. Table prefixes are analysis identifiers. Use the following map for manuscript numbering.

| Manuscript item | Source tables or code |
| --- | --- |
| Table 1 and Table S2 | Product rules and conversions in `classify` and `DOSES` in `run_all.py`, observed product rows in t5. Approval histories and clinical indications come from external references. |
| Table 2 and Figure 1 | t1 annual quantities, treatment-months and shares. Use `scope=combined`. |
| Table 3 | t3 generic shares and t4 costs. Use `scope=combined`, `ingredient=all`, `regimen=all`. |
| Figure 2 | t2 age-specific shares and t13 population-equivalent use. |
| Figure 3, Figure S2 and Table S7 | t13 annual population-equivalent use by age and class. |
| Figure 4 and Table S8 | t15 class and formulation estimates, with blanks for unavailable estimates. |
| Figure S1 and Table S4 | t7 LEP composition by ingredient and regimen. |
| Table S1 | Dispensing-setting rows from t1, t3, t4, t7 and t8. |
| Table S3 | `reference_2025AprJun_shares.csv`. |
| Table S5 | t14 standardized total copayment scenarios and the reference-only gynecological management fee. |
| Dosing-day calculation for Table S5 | `t16_dispensing_days_sensitivity.csv` gives the FY2014 28-day LEP calculation underpinning t14 and the change to FY2024. |
| Table S6 | `qc_masked_cells.csv` (the annual series, the FY2023 inclusive release and the April–June 2025 reference). |
| Table S9 | t8 alternative conversions. |
| Table S10 | t11 and t9 for the two parallel releases. |
| Table S11 | t10 suppression scenarios. |
| Not in the article | t6 monthly tablet quantities and originator shares (both sexes), t12 selective-care fractions, `qc_monthly_masked_cells.csv` and the `Figure5_selective_care` files. |

The repository rebuilds the analytical tables and figures. Manuscript layout, product-history text and a formatted supplementary workbook are outside the pipeline. The article's supplementary workbook shows English renderings of the Japanese product names, source filenames and worksheet notes, while the CSVs here keep the original Japanese text. [docs/supplementary_workbook_translations.tsv](docs/supplementary_workbook_translations.tsv) lists the 129 pairs. In the workbook, the setting labels read In-house and Out-of-hospital (院内 and 院外 in the CSVs), and the Table S8 label for the flexible regimen reads Flexible DRSP/EE. The two `long_*.csv` files retain product-by-age aggregate rows. The `qc_*.csv` files cover exclusions, source totals, suppression, list-price notes, the FY2023 switch and age coverage. The three `source_manifest*.csv` files record relative workbook names and SHA-256 digests. The CSVs use UTF-8 with a byte-order mark except for t15, which uses plain UTF-8. The fee configuration, its copy in `output/tables/` and t14 use CRLF. The other CSVs, including t16, use LF. Git attributes preserve these bytes.

### Interpretation

- For annual estimates filter `long_product_age.csv` to `population=main`. The inclusive FY2023 observations and the 2025 reference are stored separately within that file. The `combined` scope pools both settings. Avoid summing it with the two setting strata or adding nested class and formulation totals in t3 or t4.
- Divide each product's tablet quantity by its specified tablet count per 28 days to obtain treatment-months. The primary DNG 0.5 mg share uses LEP plus DNG 0.5 mg. The all-class denominator also includes DNG 1 mg. Shares are fractions unless marked as percentages or percentage points. Undefined shares are blank.
- Population-equivalent use is treatment-months multiplied by 28 and divided by fiscal-year days and the matching female population. The figures multiply the fraction by 100. The measures describe dispensing volume. Individual patients, diagnoses, adherence and switching cannot be identified.
- For each product row, multiply tablet quantity by the listed price. Sum these amounts, divide by total treatment-months and multiply by 0.30 to estimate the drug copayment per treatment-month. The source price basis varies by year. This measure cannot recover actual payments or within-year price histories. It excludes special charges. t14 adds only the specified scenario fees.
- The main analysis assigns zero tablets to suppressed cells. t10 varies suppressed LEP and DNG 0.5 mg quantities separately using 0 and 999 tablets per cell. Additional suppression can hide larger values, so the scenario range does not bound the true share.

### Figures and validation

The pipeline writes the final files to `output/figures/` as PNG, PDF and LZW-compressed TIFF. Raster files are 300 dpi. These files, the intermediate renderings in `output/rendered/`, plot records and diagnostic copies in `output/qc/`, and `output/run_log.txt` are generated locally and ignored by Git. The driver discards its temporary Matplotlib font cache.

| Validator | Checks |
| --- | --- |
| `validate_outputs.py` | All 30 CSV hashes and encodings, annual totals, denominators, weighted costs, monthly shares, source hashes, FY2023 separation and 21 figure exports including PNG/TIFF pixel equality. |
| `validate_sensitivities.py` | Independent extraction of the FY2024 inclusive data, 297 suppression rows, price-basis checks, fixed FY2023 expectations and the separate all-fixed DRSP/EE scenario. The latter uses 24 tablets for flexible DRSP/EE only and prints results for FY2023–2024. |
| `validate_population_rates_v12.py` | Independent fixed-cell population extraction, 440 t13 rows, 33 age-coverage checks, input digests and 45 final Figure 2A points. |
| `validate_total_copay_scenario_v14.py` | Independent fee-point configuration and recalculation of six scenarios, changes and the reference-only fee. |
| `validate_dispensing_days_sensitivity.py` | Checks the additional fee row and independently reconstructs t16 from t5 tablet quantities, t4 drug copayments and fixed fee points. |
| `validate_figures_v14.py` | Independent comparisons of 29 plotted series, styles, 18 local exports, raster properties and unchanged CSV input hashes. |
| `validate_figure4_cost_v19.py` | All 99 t15 rows, 495 numeric or blank cells, 154 plotted points, 19 rounded reference values and weighted estimates for LEP formulations with generics. |

[config/reference.json](config/reference.json) records SHA-256 digests of all 30 tables in this revision. For the FY2023 change, five annual tables are also regenerated in memory using the inclusive inputs and checked against the historical full-table hashes. For 20 historical tables, the validator removes FY2023 by year or source name where applicable, sorts the remaining CSV records, and hashes a compact UTF-8 JSON array of the header and rows. This preserves field strings and duplicate rows. No historical output directory is required.

### Rendering history

The final set was identified by comparing all 21 figure files (18 for the article and 3 for `Figure5_selective_care`) to the exports made at that time. `regenerate_figures_v8.py` only replayed the earlier five-figure plotting block for PNG and PDF. `regenerate_figures_v9.py` replayed the same block for TIFF. Neither produced the final renderings. Both helpers and the superseded drawing passes in the main and population scripts were omitted. Figure 2A is now checked against the actual final plotted coordinates. Figure 3 PDF checks use Poppler for page count, dimensions, text and embedded fonts.

The v14 renderer remains necessary. Its selective-care plot is exported as `Figure5_selective_care`, which the article does not include. Its former cost plot goes only to quality control. The current Figures 3 and 4 use the v18 and v19 renderers, respectively. The original file-copy checks compare the local renderings to the numbered exports and the diagnostic cost copy, so they need no external distribution folder.

### Analyses outside the article

The monthly FY2024 analysis of originator shares around the introduction of selective care was removed from the article before submission. Its code and tables remain because the validators and recorded checksums cover them: `selective_by_setting_v8.py`, t6, t12 and `qc_monthly_masked_cells.csv`. The pipeline still renders the `Figure5_selective_care` files locally. The article does not cite these outputs.

## License

The code is released under the [MIT License](LICENSE). The CSV tables in `output/tables/` are derived from the NDB Open Data published by the Ministry of Health, Labour and Welfare and the Population Estimates of the Statistics Bureau of Japan; please cite those sources and the article when you use them.

The Figure 4D legend displays Flexible DRSP/EE. The t15 category and plotted-series identifiers keep the original product-specific label for compatibility with the data checks.
