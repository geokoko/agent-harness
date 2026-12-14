"""Inspect entry point for cpo."""

from pathlib import Path
import sys

from inspect_ai import Task, task

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from evals.suite.solvers import evaluation


@task
def cpo(**options) -> Task:
    return evaluation("cpo", **options)
