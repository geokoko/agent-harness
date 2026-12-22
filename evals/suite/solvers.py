"""Inspect integration only. The selected CLI owns the model call and usage."""

from dataclasses import asdict

from anyio import to_thread
from inspect_ai import Task
from inspect_ai.dataset import Sample
from inspect_ai.log import transcript
from inspect_ai.model import ChatMessageAssistant, ChatMessageUser, ModelOutput
from inspect_ai.scorer import model_graded_qa
from inspect_ai.solver import Generate, Solver, TaskState, solver

from .scorers import outcome
from .trials import Options, trial
from .workspace import cases


def record_output(state, record):
    """Use the same Inspect transcript and scorer for single tasks and surveys."""
    state.metadata["harness"] = record
    for action in record["actions"]:
        transcript().info(action, source=record["client"])
    # Remote cases also show what reached the fake origin and every stand-in gh call. Cases with
    # turns show the files changed after each reply. Each action names its turn.
    keys = ("changed", "artifacts", "test_output", "checks", "remote", "gh_calls", "service_calls", "turn_changes")
    transcript().info({key: record[key] for key in keys if key in record}, source="grader")
    text = record["response_text"]
    # The whole conversation in order. One that ended early shows its later messages unanswered.
    replies = record.get("replies", [text])
    state.messages[:] = []
    for turn, message in enumerate([record["prompt"], *record.get("turns", [])]):
        state.messages.append(ChatMessageUser(content=message))
        if turn < len(replies):
            state.messages.append(ChatMessageAssistant(content=replies[turn]))
    state.output = ModelOutput.from_content(
        model=record["reported_model"] or record["client"], content=text,
    )
    return state


@solver
def cli_solver(skill: str, config: dict) -> Solver:
    options = Options(**config)
    dataset = {c.id: c for c in cases(skill)}

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        record = await to_thread.run_sync(trial, dataset[state.sample_id], options)
        return record_output(state, record)
    return solve


def evaluation(skill, *, case=None, judge=None, **config):
    options = Options(**config)
    items = [c for c in cases(skill) if case is None or c.id == case]
    if not items:
        raise ValueError(f"No case {case!r} in {skill}")
    rubric = (items[0].directory / "rubric.md").read_text()
    scorers = [outcome()]
    if judge:
        if not options.live or not isinstance(judge, str) or skill == "triggers":
            raise ValueError("A rubric judge requires a live behavioral task and a named grader model")
        # Give the secondary judge the original request, answer and rubric only.
        scorers.append(model_graded_qa(model=judge, include_history=lambda s: s.metadata["harness"]["request"]))
    return Task(
        dataset=[Sample(id=c.id, input=c.prompt, target=rubric) for c in items],
        solver=cli_solver(skill, asdict(options)), scorer=scorers,
        model="mockllm/model", max_samples=1, epochs=1,
    )
