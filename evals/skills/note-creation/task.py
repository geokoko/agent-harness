"""Inspect entry point for note-creation."""

from pathlib import Path
import sys

from inspect_ai import Task, task

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from evals.suite.solvers import evaluation


@task
def note_creation(**options) -> Task:
    return evaluation("note-creation", **options)
