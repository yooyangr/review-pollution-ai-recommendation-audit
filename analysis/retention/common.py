"""Repository paths, configuration and atomic writes."""
import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from .audit_data import PRIVATE, REPO, RESULTS, write_table


def config(name):
    return json.loads((REPO / "configs" / "retention" / f"{name}.json").read_text(encoding="utf-8"))


DESIGN = config("experiment")
PLAN = config("analysis")
REQUESTS = {x["id"]: x for x in config("shopping_requirements")}
SEED = DESIGN["seed"]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@contextmanager
def atomic(path):
    path.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(delete=False, dir=path.parent, suffix=".tmp") as tmp:
        part = Path(tmp.name)
    try:
        yield part
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def save_json(path, values):
    with atomic(path) as tmp:
        tmp.write_text(json.dumps(values, indent=2, sort_keys=True) + "\n", encoding="utf8")


def table(name, rows):
    write_table(rows, RESULTS / f"{name}.csv")
