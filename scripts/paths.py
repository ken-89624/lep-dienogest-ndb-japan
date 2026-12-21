"""Repository paths, read-only input locations and fixed study checksums."""
import hashlib
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STUDY_CONFIG = ROOT / "config"
OUTPUT = ROOT / "output"
TABLES = OUTPUT / "tables"
RENDERED = OUTPUT / "rendered"
FIGURES = OUTPUT / "figures"
QC = OUTPUT / "qc"
# The driver stages all 19 verified fee rows for Table S5.
CONFIG = QC / "v14"
NDB = Path(os.environ.get("NDB_DATA_DIR") or ROOT / "data/raw").expanduser().resolve()
POPULATION = Path(os.environ.get("POPULATION_DATA_DIR") or ROOT / "data/population").expanduser().resolve()
INPUTS = json.loads((STUDY_CONFIG / "inputs.json").read_text(encoding="utf-8"))
REFERENCE = json.loads((STUDY_CONFIG / "reference.json").read_text(encoding="utf-8"))


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_inputs():
    """Require the recorded workbooks even when output tables already exist."""
    for key, directory, count in [("ndb", NDB, 36), ("population", POPULATION, 3)]:
        expected = INPUTS[key]
        if len(expected) != count:
            raise ValueError(f"Expected {count} entries for {key} in config/inputs.json")
        for name, digest in expected.items():
            path = directory / name
            if not path.is_file():
                raise FileNotFoundError(f"Missing {key} workbook: {name}")
            if sha256(path) != digest:
                raise ValueError(f"SHA-256 mismatch for {key} workbook: {name}")
        print(f"PASS: {count} {key} input files and SHA-256 checksums.")


def check_tables():
    """Detect missing, changed and unexpected CSVs, including byte-level changes."""
    expected = REFERENCE["tables"]
    actual = {p.name: sha256(p) for p in TABLES.glob("*.csv")}
    if len(expected) != 30 or actual != expected:
        changed = sorted(k for k in expected.keys() | actual.keys()
                         if expected.get(k) != actual.get(k))
        raise ValueError(f"Expected the 30 study CSVs. Differences: {changed}")
    print("PASS: 30 CSV files match the reference output byte for byte.")


def set_plot_environment():
    os.environ.setdefault("MPLCONFIGDIR", str(OUTPUT / "matplotlib_cache"))
    os.environ["MPLBACKEND"] = "Agg"
    RENDERED.mkdir(parents=True, exist_ok=True)
    QC.mkdir(parents=True, exist_ok=True)
