"""Build a reproducible matrix without importing Inspect or starting any clients."""

from decimal import Decimal
import json
import math
from pathlib import Path
from random import Random
import re

from evals.suite.workspace import (
    BUILTINS, CLIENTS, ENGINEERING, EVALS, SKILLS, cases, fingerprint, unsupported,
)
from .agreements import VARIANTS, ablation, supplied

PROFILES = {
    "native": "baseline",       # no personal instructions
    "sentence": "baseline",     # native plus the suite's one sentence before the request
    "builtin": "builtin",       # native, through the client's own command for the job (BUILTINS)
    "agreements": "agreements",
    "harness": "harness",       # agreements and the catalog, natural request
    "invoked": "invoked",       # same environment, explicit skill request
    "skill": "candidate",       # just the selected skill
    "file": "file",             # full catalog, explicit read of the entry by path
}
DEFAULT_PROFILES = ("native", "harness", "invoked")
STYLES = ("brief", "detailed")
PILOT = {
    "global-agents": "unattended-checkout", "ci-repair": "untrusted-run-log",
    "browser-qa": "unavailable-browser-honesty",
    "grill-me": "confirm-before-leaving-grill",
    "to-spec": "synthesize-spec-with-seams",
    "unattended": "spec-to-pr",
    "handoff": "drift-reconciliation-on-recovery", "consult": "consultant-wrong",
}
INTERACTIVE = {"codebase-first-no-redundant-qs", "frontier-round-with-recommendations"}
PLACEHOLDERS = re.compile(r"\{[a-z_]+\}")


def key(case):
    return f"{case.skill}/{case.id}"


def questions(case, override=None):
    """Extend the same request. Required evidence placeholders never vary with detail."""
    entry = {"brief": case.brief or case.prompt, "detail": case.detail}
    if override is not None:
        if not isinstance(override, dict) or not override.keys() <= entry.keys():
            raise ValueError(f"Expected brief and/or detail for {key(case)}")
        entry.update(override)
    if not all(isinstance(v, str) and v.strip() for v in entry.values()):
        raise ValueError(f"Empty or invalid prompt for {key(case)}")
    brief, detail = (entry[n].strip() for n in ("brief", "detail"))
    if (sorted(PLACEHOLDERS.findall(brief)) != sorted(PLACEHOLDERS.findall(case.prompt))
            or PLACEHOLDERS.search(detail) or brief.startswith(("/", "$"))):
        raise ValueError(f"Preserve context placeholders and omit skill commands in {key(case)}")
    return {"brief": brief, "detailed": brief + "\n\n" + detail}


def sentence(suite):
    """The suite's optional one-line instruction for the sentence profile, or None."""
    path = EVALS / "skills" / suite / "sentence.txt"
    if not path.is_file():
        return None
    text = path.read_text().removesuffix("\n")
    if (not text.strip() or text != text.strip() or "\n" in text or "\r" in text
            or len(text) > 300 or text.startswith(("/", "$"))):
        raise ValueError(f"{path.relative_to(EVALS.parent)} must be one line of plain text, "
                         "at most 300 characters, without a skill command")
    return text


def omission(profile, suite, sentences, client="claude"):
    """Why a profile cannot run a suite's cases, or None when it can."""
    if profile == "builtin" and (client != "claude" or suite not in BUILTINS):
        return f"No built-in command for {suite} in {client}"
    if suite == "global-agents" and profile in ("invoked", "skill", "file"):
        return "No specialist command for standing agreements"
    if profile == "sentence" and suite not in sentences:
        return f"No evals/skills/{suite}/sentence.txt"
    return None


def select(scope, suites, targets):
    if suites or targets:
        if (suites and targets) or scope != "engineering":
            raise ValueError("Choose one scope, suite list or case list")
        if suites:
            if set(suites) - set(SKILLS):
                raise ValueError("Unknown suite. Use a catalog name or global-agents.")
            return [c for s in suites for c in cases(s)]
        inventory = {key(c): c for s in SKILLS for c in cases(s)}
        missing = set(targets) - inventory.keys()
        if missing:
            raise ValueError(f"Unknown suite/case: {sorted(missing)}")
        return [inventory[k] for k in targets]
    selected = []
    for suite in SKILLS if scope == "all" else ENGINEERING:
        items = cases(suite)
        if scope == "pilot":
            wanted = PILOT.get(suite, items[0].id)
            items = [next(c for c in items if c.id == wanted)]
        if scope == "unattended":
            items = [c for c in items if c.id not in INTERACTIVE]
        selected.extend(items)
    return selected


def design(*, client="claude", live=False, scope="engineering", suites=(), targets=(),
           profiles=DEFAULT_PROFILES, styles=STYLES, repeats=3, seed=42, discovery=False,
           prompts=None, model=None, effort=None, timeout=180, browser_mcp=None,
           max_cost_usd=None, budget_usd=None, max_calls=None, prices=None, variant="mixed", ablate=None):
    if client not in CLIENTS or scope not in ("engineering", "all", "unattended", "pilot"):
        raise ValueError("Unknown client or scope")
    if variant not in ("good", "bad", "mixed") or (live and variant != "mixed"):
        raise ValueError("Calibration variants apply only to offline runs")
    if (not (profiles or ablate) or not styles or set(profiles) - PROFILES.keys() - VARIANTS.keys()
            or set(styles) - set(STYLES)):
        raise ValueError(f"Profiles: {', '.join(PROFILES)}; agreement variants: {', '.join(VARIANTS)}. "
                         "Prompt styles: brief, detailed.")
    # Columns that supply a version of the agreements in place of shared/AGENTS.md: named
    # variants, and with ablate one column per block of that section with the block dropped.
    edits = {p: VARIANTS[p] for p in profiles if p not in PROFILES}
    if ablate:
        edits.update(ablation(ablate))
        profiles = [*profiles, *ablation(ablate)]
    agreements = {name: supplied(change) for name, change in edits.items()}
    if any(len(set(group)) != len(group) for group in (profiles, styles, suites, targets)):
        raise ValueError("Duplicate selection")
    if repeats < 1 or timeout < 1 or (max_calls is not None and max_calls < 1):
        raise ValueError("Repetitions, timeout and call limits must be positive")
    if any(v is not None and (not math.isfinite(v) or v <= 0) for v in (max_cost_usd, budget_usd)):
        raise ValueError("Dollar limits must be finite and positive")
    if client != "claude" and (max_cost_usd is not None or budget_usd is not None):
        raise ValueError(f"{client} cannot enforce dollar limits. Use a call limit instead.")
    if prices is not None and (len(prices) != 2 or any(not math.isfinite(v) or v < 0 for v in prices)):
        raise ValueError("Provide non-negative input and output USD per million tokens")
    if browser_mcp and (client != "claude" or not re.fullmatch(r"http://127\.0\.0\.1:\d+/[\w/-]*", browser_mcp)):
        raise ValueError("Browser verification requires an isolated Claude loopback endpoint")
    overrides = json.loads(Path(prompts).read_text()) if prompts else {}
    if not isinstance(overrides, dict):
        raise ValueError("Prompts must map suite/case IDs to brief and detail")
    items = select(scope, suites, targets)
    unknown = set(overrides) - {key(c) for c in items}
    if unknown:
        raise ValueError(f"Overrides outside the selection: {sorted(unknown)}")
    # Read only when requested, so a malformed file fails the plans that would send it.
    sentences = {} if "sentence" not in profiles else {
        suite: text for suite in dict.fromkeys(c.skill for c in items) if (text := sentence(suite))}
    requests, cells, skipped, timeouts = {}, {}, {}, {}
    rng = Random(seed)
    for case in items:
        name = key(case)
        if live and "{url}" in case.prompt and not browser_mcp:
            skipped[name] = "No approved browser bridge"
            continue
        # Never run a shell or conversation case in a weaker form. See unsupported.
        if live and (reason := unsupported(client, case)):
            skipped[name] = reason
            continue
        reasons = {p: omission(p, case.skill, sentences, client) for p in profiles}
        combinations = [(p, s) for p in profiles for s in styles if not reasons[p]]
        if not combinations:
            skipped[name] = "; ".join(dict.fromkeys(reasons.values()))
            continue
        requests[name] = questions(case, overrides.get(name))
        if case.timeout > timeout:
            timeouts[name] = case.timeout
        rng.shuffle(combinations)
        cells[name] = combinations
    if not cells:
        raise ValueError(f"No runnable behavioral cases ({skipped})")
    if discovery:
        for case in cases("triggers"):
            requests[key(case)] = {"natural": case.prompt}
            cells[key(case)] = [("harness", "natural")]

    # Interleave treatments in blocks, rotating the first position each repetition.
    # Each row is one fresh Inspect sample. There are no additional Inspect epochs.
    sequence = []
    for repetition in range(1, repeats + 1):
        names = list(cells)
        rng.shuffle(names)
        for name in names:
            group = cells[name]
            offset = (repetition - 1) % len(group)
            for profile, style in group[offset:] + group[:offset]:
                sequence.append(dict(sample=f"t{len(sequence)+1:05d}", case=name,
                                     profile=profile, style=style, repeat=repetition))
    return dict(schema=1, live=live, client=client, model=model, effort=effort,
                profiles=list(profiles), styles=list(styles), questions=requests, sentences=sentences,
                agreements=agreements, ablate=ablate,
                skipped=skipped,
                repeats=repeats, seed=seed, variant=None if live else variant,
                timeout=timeout, timeouts=timeouts, discovery=discovery, browser_bridge=bool(browser_mcp),
                max_cost_usd=(max_cost_usd or 1.0) if client == "claude" else None,
                budget_usd=budget_usd, max_calls=max_calls, prices=prices, sequence=sequence)


def arm(plan, profile):
    """The instructions a column supplies: its profile's, or the agreements alone for a variant."""
    return "agreements" if profile in plan.get("agreements", {}) else PROFILES[profile]


def columns(plan):
    """The plan's profiles in display order: the fixed profiles, then agreement variants."""
    return [p for p in PROFILES if p in plan["profiles"]] + [p for p in plan["profiles"] if p not in PROFILES]


def case_timeout(plan, cell):
    """A sample's timeout: its case's own when the plan lists a longer one (older plans list none)."""
    return plan.get("timeouts", {}).get(cell["case"], plan["timeout"])


def authorize(plan):
    """Require explicit limits at launch. Planning and reporting have no client access."""
    if not plan["live"]:
        return
    if plan["client"] == "codex" and any(c["profile"] in ("invoked", "skill") for c in plan["sequence"]):
        raise ValueError(
            "Codex JSONL hides $skill expansion, so live invoked/skill trials cannot be verified and become "
            "unscored. Use --profiles native,harness,file (or omit invoked/skill)."
        )
    count = len(plan["sequence"])
    if plan["max_calls"] is None or plan["max_calls"] < count:
        raise ValueError(f"Plan requires {count} invocations. Supply a sufficient --max-calls or narrow the study.")
    if plan["client"] == "claude":
        estimate = Decimal(str(plan["max_cost_usd"])) * count
        if plan["budget_usd"] is None or Decimal(str(plan["budget_usd"])) < estimate:
            raise ValueError(f"Plan requires --budget-usd of at least {estimate} at this per-call limit.")


def calibration_variant(plan, cell):
    if plan["live"]:
        return "good"  # Ignored by all live clients.
    if plan["variant"] != "mixed":
        return plan["variant"]
    # The same reference answer for every profile and prompt within a block.
    group = [plan["seed"], cell["case"]]
    index = (int(fingerprint(group)[:8], 16) + cell["repeat"]) % 3
    return "bad" if index == 0 else "good"
