"""Run exploratory evidence recovery on a fresh external destination.

Use python -B -m analysis.run_evidence_recovery --private-dir PATH --output-dir NEW.
Every stage recomputes its prerequisites from immutable inputs in memory.
"""
import sys

sys.dont_write_bytecode = True
import argparse
import json
import os
from pathlib import Path
import platform
from time import perf_counter

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"

import pandas as pd
from importlib.metadata import version

from analysis.evidence_recovery import (
    baseline, boundaries, exposure, flow, independent, inference, replacement, specificity,
)
from analysis.evidence_recovery.inputs import (
    REPO, check_row, digest, families_from, read_inputs, require,
)
from analysis.evidence_recovery.specification import SPECIFICATION
from analysis.retention.common import PRIVATE

MODULES = {"baseline": baseline, "replacement": replacement, "flow": flow,
           "requests": specificity, "exposure": exposure}
STAGES = ("all", "inputs", *MODULES, "sensitivity", "inference", "figures", "validate")


def new_destination(path, private):
    path = Path(path).resolve()
    private = Path(private).resolve()
    if path.is_relative_to(REPO.resolve()) or path.is_relative_to(private):
        raise ValueError("Choose a new external directory")
    for ancestor in path.parents:
        if (ancestor / ".git").exists() or (ancestor / "analysis/retention").is_dir():
            raise ValueError("A directory inside a repository is not an output destination")
    if private.parts[-3:] == ("data", "retention", "private") and path.is_relative_to(private.parents[2]):
        raise ValueError("Protect the source repository")
    path.mkdir(parents=True, exist_ok=False)
    return path


def write_json(path, values):
    with path.open("x", encoding="utf8", newline="\n") as file:
        json.dump(values, file, indent=2, ensure_ascii=True, allow_nan=False)
        file.write("\n")


def write_frame(folder, stem, table):
    blocked = {"product_id","review_id","review","family","span","text","product_text","path"}
    require(not blocked.intersection(table.columns), "Record-level output is prohibited")
    table.to_csv(folder / (stem + ".csv"), mode="x", index=False, encoding="utf8",
                 lineterminator="\n", float_format="%.12g", na_rep="")


def draw_figures(tables, folder):
    import tempfile
    import xml.etree.ElementTree as ET

    with tempfile.TemporaryDirectory(dir=folder) as cache:
        os.environ["MPLCONFIGDIR"] = cache
        import matplotlib as mpl
        mpl.use("Agg")
        mpl.rcParams.update({"svg.hashsalt": "evidence-recovery", "svg.fonttype": "none",
                             "font.family": "DejaVu Sans", "axes.spines.top": False,
                             "axes.spines.right": False, "axes.unicode_minus": False})
        from analysis.evidence_recovery import flow_figure, replacement_figures, request_figures
        for module in (flow_figure, replacement_figures, request_figures):
            module.draw(tables, folder)
    files = list(folder.glob("*.svg"))
    require(len(files) >= 8, "Missing figures")
    for svg in files:
        require(ET.parse(svg).getroot().tag.endswith("svg"), "Invalid SVG")
    return check_row("parsed_figures", f"{len(files)} SVG files")


def code_hashes():
    paths = [*sorted((REPO/"analysis/evidence_recovery").glob("*.py")),
             REPO/"analysis/run_evidence_recovery.py",
             *sorted((REPO/"tests").glob("test_evidence_recovery_*.py")),
             REPO/"configs/experiment.json", REPO/"results/retention/manifest.json",
             REPO/"analysis/core.py", REPO/"analysis/build_model_benchmark.py",
             REPO/"analysis/run_cross_category_validation.py"]
    return {p.relative_to(REPO).as_posix(): digest(p) for p in paths}


def execute(private, output_dir, stage="all"):
    if stage not in STAGES:
        raise ValueError("Unknown stage")
    start = perf_counter()
    private = Path(private).resolve()
    out = new_destination(output_dir, private)
    write_json(out / "run_specification.json", SPECIFICATION)
    sources = code_hashes()

    def log(message):
        line = f"{perf_counter()-start:.3f}s {message}"
        print(line, flush=True)
        with (out / "timing.log").open("a", encoding="utf8", newline="\n") as output:
            output.write(line + "\n")

    log("Specification recorded. Checking published design and read-only inputs.")
    frame, inputs, checks = read_inputs(private)
    tables, comparisons = {}, []
    stages = [] if stage == "inputs" else [stage] if stage in MODULES else (
        ["flow", "requests"] if stage == "sensitivity" else list(MODULES))
    if stages:
        log("Reading family pools and caching distinct ranked packets")
        families = families_from(frame, extended=bool({"flow","requests"} & set(stages)),
                                 attacks="exposure" in stages, progress=log)
        for name in stages:
            log("Computing " + name)
            generated, contrasts, tests = MODULES[name].run(families)
            tables.update(generated)
            comparisons.extend(contrasts)
            checks.extend(tests)
            if not all(t["passed"] for t in tests):
                write_frame(out, "validation_checks", pd.DataFrame(checks))
                if name == "baseline":
                    write_frame(out, "baseline_validation", tables["baseline_validation"])
                raise ValueError(f"Discrepancy in {name}. See validation_checks.csv")
        if "flow" in stages:
            tables["visibility_directions"] = boundaries.crossings(families)
        if "requests" in stages:
            checks.append(boundaries.compare_rules(tables))
        log("Resampling paired family means")
        tables["paired_uncertainty"] = inference.estimates(families, comparisons)
        if stage in ("all", "validate"):
            log("Reconciling panels and independently checking memberships and estimates")
            checks.append(independent.panels(private, families))
            audit, tests = independent.membership(families, private, tables)
            tables["independent_estimates"] = audit
            checks.extend(tests)
            checks.append(independent.bootstrap_check(families, comparisons, tables["paired_uncertainty"]))
        if stage in ("all", "figures"):
            log("Rendering aggregate figures")
            checks.append(draw_figures(tables, out))
    require(sources == code_hashes(), "Analysis code changed during the run")
    require(all(digest(private / f) == val for f, val in inputs.items()), "Research input changed")
    checks.append(check_row("unchanged_inputs", "All four input digests and code inventory unchanged"))
    tables["validation_checks"] = pd.DataFrame(checks)
    for name, table in sorted(tables.items()):
        write_frame(out, name, table)
    hashes = {p.name: digest(p) for p in sorted(out.iterdir()) if p.suffix in {".csv", ".json", ".svg"}}
    manifest = dict(stage=stage, baseline=SPECIFICATION["baseline"], dataset="Amazon Reviews 2023",
                    python=platform.python_version(), packages={p:version(p) for p in
                    ["numpy", "pandas", "scipy", "matplotlib", "scikit-learn"]},
                    inputs=inputs, source=sources, outputs=hashes, seed=SPECIFICATION["seed"],
                    families=frame.product_id.nunique(), reviews=len(frame),
                    checks=len(checks), missing="Undefined rates and suppressed intervals are blank.",
                    rates="Proportions unless labelled pp. Intervals are pointwise.",
                    reproducibility="Elapsed times in timing.log are excluded from deterministic hashes.")
    write_json(out / "run_manifest.json", manifest)
    log("Completed " + stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True, help="New directory outside any repository")
    parser.add_argument("--private-dir", type=Path, default=PRIVATE, help="Read-only compressed inputs")
    parser.add_argument("--stage", choices=STAGES, default="all")
    options = parser.parse_args()
    execute(options.private_dir, options.output_dir, options.stage)


if __name__ == "__main__":
    main()