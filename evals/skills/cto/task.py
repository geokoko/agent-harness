"""Inspect entry point for cto."""

from pathlib import Path
import sys

from inspect_ai import Task, task

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from evals.suite.solvers import evaluation


@task
def cto(**options) -> Task:
    return evaluation("cto", **options)
