"""Inspect entry point for triggers."""

from pathlib import Path
import sys

from inspect_ai import Task, task

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evals.suite.solvers import evaluation


@task
def triggers(**options) -> Task:
    return evaluation("triggers", **options)
