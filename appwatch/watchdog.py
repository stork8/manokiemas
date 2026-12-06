"""Glue: load the two tenant states, run the checks, compute the score."""
import json
from pathlib import Path

from . import changelog
from .catalogue import load_catalogue
from .checks import run_checks
from .paths import CATALOGUE_DIR
from .score import compute
from .tenant import load_state, workdir_states


def load_watchdog_catalogue(directory=CATALOGUE_DIR):
    d = Path(directory)
    with open(d / "watchdog.json", encoding="utf-8") as f:
        wd = json.load(f)
    with open(d / "ai-settings.json", encoding="utf-8") as f:
        ai = json.load(f)
    return wd, ai


def load_google_scopes(directory=CATALOGUE_DIR):
    with open(Path(directory) / "google-scopes.json", encoding="utf-8") as f:
        return json.load(f)


class Evaluation:
    """Result of one look at the (simulated) tenant."""

    def __init__(self, previous, latest, score, log=None, source=None):
        self.previous, self.latest, self.score = previous, latest, score
        self.log = log or []
        self.source = source

    @property
    def open_findings(self):
        return self.score.open_findings

    @property
    def acknowledged(self):
        return self.score.acknowledged


def _evaluate(prev, cur, ack, log, source):
    catalogue = load_catalogue()
    _, ai = load_watchdog_catalogue()
    results = run_checks(prev, cur, catalogue, ai, load_google_scopes())
    return Evaluation(prev, cur, compute(results, ack), log, source)


def evaluate_workdir(workdir) -> Evaluation:
    prev, cur = workdir_states(workdir)
    log = changelog.read_log(workdir)
    return _evaluate(prev, cur, changelog.acknowledged_ids(log), log, str(workdir))


def evaluate_states(previous_dir, latest_dir) -> Evaluation:
    """Read-only: compare two saved state folders. No work folder, nothing changes."""
    return _evaluate(load_state(previous_dir), load_state(latest_dir), frozenset(), [],
                     str(latest_dir))
