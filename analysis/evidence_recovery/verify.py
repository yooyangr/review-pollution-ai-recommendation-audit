"""Compare two fresh analysis directories with the public aggregate inventory."""
import argparse
import json
from pathlib import Path

from analysis.retention.common import REPO, digest
from analysis.retention.validate_results import checksum
from analysis.run_wording_checks import sources
from .inputs import require
from .specification import SPECIFICATION

PUBLIC = REPO / "results/evidence_recovery"
FIGURES = REPO / "figures/evidence_recovery"
VALIDATION = {"validation_checks.csv", "baseline_validation.csv", "independent_estimates.csv"}


def inventory(core, supplement):
    first = json.loads((core/"run_manifest.json").read_text(encoding="utf8"))
    second = json.loads((supplement/"manifest.json").read_text(encoding="utf8"))
    for key in ("baseline", "stage", "families", "reviews", "seed", "packages", "python"):
        require(first[key] == second[key], f"Inconsistent runs for {key}")
    require(first["stage"] == "all" and first["baseline"] == SPECIFICATION["baseline"],
            "Two full runs are required")
    require(second["source"] == sources(), "Source changed after execution")
    require(all(second["source"].get(k) == v for k, v in first["source"].items()), "Different sources")
    files = {}
    for folder, report in ((core, first), (supplement, second)):
        for name, expected in report["outputs"].items():
            path = folder/name
            require(path.parent == folder and digest(path) == expected, f"Changed file {name}")
            if name in VALIDATION or path.suffix == ".json":
                continue
            require(path.suffix in {".csv", ".svg"} and name not in files, "Unexpected output")
            files[name] = path
    return second, files


def verify(core, supplement):
    frozen = json.loads((PUBLIC/"manifest.json").read_text(encoding="utf8"))
    run, files = inventory(core, supplement)
    require(run["input_sha256_uncompressed"] == frozen["input_sha256_uncompressed"],
            "Uncompressed inputs differ from the reference")
    require(set(files) == set(frozen["outputs"]), "Different canonical file list")
    for name, path in files.items():
        public = (FIGURES if path.suffix == ".svg" else PUBLIC)/name
        require(checksum(path) == checksum(public) == frozen["outputs"][name], f"Mismatch in {name}")
    for name, expected in frozen["source"].items():
        require(checksum(REPO/name) == expected, f"Changed source {name}")
    print(f"Verified {len(files)} aggregate tables and figures against the published inventory.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("supplement", type=Path)
    verify(**vars(parser.parse_args()))
