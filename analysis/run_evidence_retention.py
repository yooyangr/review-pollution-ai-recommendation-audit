"""Measure evidence retention using the existing ranking and retrieval pipeline."""
import argparse
import os
import sys

sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analysis.retention.common import PRIVATE, RESULTS

ORDER = ("audit","reconstruct","replicate","prepare","pilot","retrospective","experiment",
         "analyze","robustness","annotations","figures","validate")


def run(stage):
    from analysis.retention import (audit_data, reconstruct_sample, prepare_data, reproduce_original_results,
                     run_experiment, analyze_results, robustness_checks, annotations,
                     validate_results, random_reference)
    PRIVATE.mkdir(parents=True,exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR",str(PRIVATE/"mpl"))
    def robustness():
        robustness_checks.run()
        random_reference.run()
    def figures():
        from analysis.retention import make_figures
        make_figures.run()
    stages = dict(audit=audit_data.run, reconstruct=reconstruct_sample.run,
                  replicate=reproduce_original_results.run, prepare=prepare_data.run,
                  pilot=lambda:run_experiment.run(True), retrospective=reproduce_original_results.retrospective,
                  experiment=run_experiment.run, analyze=analyze_results.run,
                  robustness=robustness, annotations=annotations.run, figures=figures,
                  validate=validate_results.run)
    validate_results.verify_freeze()
    for name in ORDER if stage=="all" else [stage]:
        print(f"Evidence retention | {name}",flush=True)
        stages[name]()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage",choices=[*ORDER,"all"],default="all")
    run(parser.parse_args().stage)
