"""Inspect entry point for design-review."""

from pathlib import Path
import sys

from inspect_ai import Task, task

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from evals.suite.solvers import evaluation


@task
def design_review(**options) -> Task:
    return evaluation("design-review", **options)
