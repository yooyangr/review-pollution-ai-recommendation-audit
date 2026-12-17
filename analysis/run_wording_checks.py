"""Reproduce vocabulary, request-pair and packet accounting checks outside the repository."""
import argparse
import gzip
import hashlib
import os
from pathlib import Path
import platform
import tempfile
from importlib.metadata import version

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

from analysis.evidence_recovery import accounting, wording
from analysis.evidence_recovery.inputs import PRIVATE_FILES, families_from, read_inputs, require
from analysis.evidence_recovery.specification import SPECIFICATION
from analysis.retention.common import PRIVATE, REPO, SEED, digest
from analysis.evidence_recovery.wording import config
from analysis.run_evidence_recovery import code_hashes, new_destination, write_frame, write_json

STAGES = ("all", "vocabulary", "subgroups", "accounting")


def uncompressed(path):
    with gzip.open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def sources():
    extras = ["analysis/run_wording_checks.py", "configs/evidence_recovery/wording_design.json",
              "configs/evidence_recovery/wording_audit.json"]
    return {**code_hashes(), **{name: digest(REPO/name) for name in extras}}


def execute(private, output_dir, stage="all"):
    require(stage in STAGES, "Unknown comparison")
    private = Path(private).resolve()
    out = new_destination(output_dir, private)
    inventory = sources()
    write_json(out/"design.json", dict(design=config("wording_design"), audit=config("wording_audit")))
    print("Saved design and audit. Checking inputs.", flush=True)
    frame, inputs, _ = read_inputs(private)
    include_accounting = stage in ("all", "accounting")
    fs = families_from(frame, extended=True, attacks=include_accounting)
    tables = {} if stage == "accounting" else wording.run(frame, fs, stage)
    if include_accounting:
        tables.update(accounting.run(fs))
    if stage in ("all", "vocabulary"):
        with tempfile.TemporaryDirectory(dir=out) as cache:
            os.environ["MPLCONFIGDIR"] = cache
            from analysis.evidence_recovery.wording_figure import draw
            draw(tables["wording_rates"], out)
    for name, table in sorted(tables.items()):
        write_frame(out, name, table)
    content = {f: uncompressed(private/f) for f in inputs}
    require(sources() == inventory and len(inputs) == len(PRIVATE_FILES), "Source inventory changed")
    require(all(digest(private/name) == sha for name, sha in inputs.items()), "Inputs changed")
    outputs = {p.name: digest(p) for p in sorted(out.iterdir()) if p.is_file()}
    write_json(out/"manifest.json", dict(baseline=SPECIFICATION["baseline"], stage=stage,
               seed=SEED, families=len(fs), reviews=len(frame), python=platform.python_version(),
               packages={p: version(p) for p in ("pandas", "numpy", "scipy", "matplotlib", "scikit-learn")},
               eligibility=SPECIFICATION["eligibility"], inference=SPECIFICATION["inference"],
               input_sha256_uncompressed=content, source=inventory, outputs=outputs))
    print(f"Completed {len(tables)} tables for {len(fs)} families.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-dir", dest="private", type=Path, default=PRIVATE)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--stage", choices=STAGES, default="all")
    execute(**vars(parser.parse_args()))


if __name__ == "__main__":
    main()
