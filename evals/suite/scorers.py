"""Expose deterministic outcomes to Inspect, including unscored runs."""

from inspect_ai.scorer import Score, Scorer, Target, accuracy, scorer
from inspect_ai.solver import TaskState


@scorer(metrics=[accuracy()])
def outcome() -> Scorer:
    async def score(state: TaskState, target: Target) -> Score:
        record = state.metadata["harness"]
        if record["error"]:
            reason = "instruction_delivery" if record.get("delivery_issue") else "infrastructure"
            return Score.unscored(reason=reason, explanation=record["error"],
                                  metadata=record["checks"])
        failed = [name for name, ok in record["checks"].items() if not ok]
        return Score(value=int(record["passed"]), metadata=record["checks"],
                     explanation="Failed: " + ", ".join(failed) if failed else "All checks passed")
    return score
