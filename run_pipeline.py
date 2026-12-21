#!/usr/bin/env python3
"""Reproduce the study offline, or verify just the distributed CSV files."""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from scripts.paths import (
    CONFIG as V14_CONFIG, FIGURES, OUTPUT, QC, REFERENCE, RENDERED, ROOT, STUDY_CONFIG,
    check_inputs, check_tables,
)

ANALYSIS = (
    "run_all.py",
    "selective_by_setting_v8.py",
    "population_rates_v12.py",
    "total_copay_scenario_v14.py",
    "make_figure4_cost_v19.py",
    "restyle_figures_v14.py",
    "make_figure3_population_use_v18.py",
)
CHECKS = (
    "validate_outputs.py",
    "validate_sensitivities.py",
    "validate_population_rates_v12.py",
    "validate_total_copay_scenario_v14.py",
    "validate_dispensing_days_sensitivity.py",
    "validate_figures_v14.py",
    "validate_figure4_cost_v19.py",
)


def stage_v14_fees():
    """Verify and stage the complete schedule, including 21 dosing days."""
    name = "fee_points_scenario_v14.csv"
    content = (STUDY_CONFIG / name).read_bytes()
    if hashlib.sha256(content).hexdigest() != REFERENCE["tables"][name]:
        raise ValueError("SHA-256 mismatch for fee schedule")
    V14_CONFIG.mkdir(parents=True, exist_ok=True)
    (V14_CONFIG / name).write_bytes(content)


def export_figures():
    """Keep final manuscript numbering separate from the rendering filenames."""
    FIGURES.mkdir(parents=True, exist_ok=True)
    files = {
        "fig1_trend": FIGURES / "Figure1_trend",
        "fig2_age_ushape": FIGURES / "Figure2_age_ushape",
        "fig3_population_use_by_age": FIGURES / "Figure3_population_use_by_age",
        "fig4_cost_v19": FIGURES / "Figure4_cost",
        "fig4_selective_care": FIGURES / "Figure5_selective_care",
        "figS1_lep_composition": FIGURES / "FigureS1_lep_composition",
        "figS2_population_use": FIGURES / "FigureS2_population_use",
        "fig3_cost": QC / "legacy_cost_v14",
    }
    for stem, target in files.items():
        for ext in ("png", "pdf", "tif"):
            shutil.copyfile(RENDERED / f"{stem}.{ext}", target.with_suffix("." + ext))


def run_steps(steps, env):
    for name in steps:
        print(f"\nRunning {name}", flush=True)
        subprocess.run([sys.executable, "-B", ROOT / "scripts" / name], env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-tables", action="store_true",
                        help="Check CSV hashes only. No workbooks or third-party packages needed.")
    args = parser.parse_args()
    if args.check_tables:
        check_tables()
        return
    if not __debug__:
        parser.error("Run without Python optimization. The study checks require assertions.")
    missing = [cmd for cmd in ("pdfinfo", "pdftotext", "pdffonts") if not shutil.which(cmd)]
    if missing:
        parser.error("Missing Poppler tools on PATH: " + ", ".join(missing))
    check_inputs()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    stage_v14_fees()
    with TemporaryDirectory(prefix="matplotlib_cache_", dir=OUTPUT) as cache:
        env = dict(os.environ, MPLBACKEND="Agg", MPLCONFIGDIR=cache, PYTHONUTF8="1")
        run_steps(ANALYSIS, env)
        export_figures()
        run_steps(CHECKS, env)
    print("\nPASS: analysis, figure export and all seven validation scripts.")


if __name__ == "__main__":
    main()
