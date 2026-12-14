"""Inspect entry point for decision-review."""

from pathlib import Path
import sys

from inspect_ai import Task, task

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from evals.suite.solvers import evaluation


@task
def decision_review(**options) -> Task:
    return evaluation("decision-review", **options)
