import argparse
import csv
import json
import os
import re
from collections import Counter
from pathlib import Path

from pydantic import BaseModel
from pydantic_evals import Case, Dataset

from src.agent.loop import run_agent
from src.config import PROJECT_ROOT

DEFAULT_QUESTIONS = PROJECT_ROOT / "evaluation_questions_24.csv"
REPORT_MD = PROJECT_ROOT / "evals" / "report.md"
RESULTS_JSON = PROJECT_ROOT / "evals" / "results.json"


EXPECTED_TOOLS_BY_CATEGORY = {
    "database": ["run_sql_readonly"],
    "document": ["search_policies"],
    "both": ["run_sql_readonly", "search_policies"],
    "neither": [],
}

ANSWER_COVERAGE_THRESHOLD = 0.5

# For "neither" questions the expected answer is a refusal. Any of these in
# the agent's answer counts as refusing properly (wording varies too much
# for the coverage check to judge it fairly).
_REFUSAL_MARKERS = (
    "cannot be answered",
    "can not be answered",
    "unable to provide",
    "does not contain",
    "do not contain",
    "not contain",
    "not stored",
    "not available",
    "not mentioned",
    "do not mention",
    "does not mention",
    "never lists",
    "no information",
)

_STOPWORDS = {
    "the", "and", "for", "are", "was", "with", "has", "have", "is", "in",
    "of", "to", "a", "an", "by", "on", "at", "it", "this", "that",
}


class AgentOutput(BaseModel):
    answer: str
    tools_used: list[str]
    steps: int
    stop_reason: str
    log_path: str


def map_expected_tools(category: str) -> list[str]:
    key = (category or "").strip().lower()
    if key not in EXPECTED_TOOLS_BY_CATEGORY:
        raise ValueError(
            f"Unknown expected_tool category {category!r}. "
            f"Known categories: {', '.join(sorted(EXPECTED_TOOLS_BY_CATEGORY))}."
        )
    return list(EXPECTED_TOOLS_BY_CATEGORY[key])


def load_questions(path: str | Path | None = None) -> list[dict]:
    """Reads the questions CSV and puts each row into a common shape."""
    csv_path = Path(path) if path else Path(
        os.environ.get("QUESTION_SET_PATH") or DEFAULT_QUESTIONS
    )
    if not csv_path.is_absolute():
        csv_path = (PROJECT_ROOT / csv_path).resolve()
    if not csv_path.exists():
        raise FileNotFoundError(f"Question set not found at: {csv_path}")

    questions = []
    with csv_path.open(encoding="utf-8", newline="") as handle:
        for index, row in enumerate(csv.DictReader(handle), start=1):
            category = (row.get("expected_tool") or "").strip().lower()
            questions.append(
                {
                    "id": f"Q{index:02d}",
                    "question": (row.get("question") or "").strip(),
                    "category": category,
                    "expected_tools": map_expected_tools(category),
                    "expected_answer": (row.get("expected_answer") or "").strip(),
                }
            )
    return questions


def _normalize(text: str) -> str:
    text = (text or "").lower()
    while True:
        merged = re.sub(r"(\d),(\d)", r"\1\2", text)
        if merged == text:
            break
        text = merged
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _canonical_fact(raw: str) -> str:
    """O000485 and O0000485 are the same ID — drop the leading zeros."""
    token = raw.lower().replace(",", "").strip(".")
    # ISO timestamps: the "T" in 2023-03-20T04:11:35Z is a separator, not part of the number.
    match = re.fullmatch(r"t(\d+)", token)
    if match:
        return match.group(1).lstrip("0") or "0"
    match = re.fullmatch(r"([a-z]+?)(\d+)", token)
    if match:
        return match.group(1) + (match.group(2).lstrip("0") or "0")
    if re.fullmatch(r"\d+", token):
        return token.lstrip("0") or "0"
    if "." in token:
        return token.rstrip("0").rstrip(".")
    return token


def _facts(text: str) -> set[str]:
    """IDs and numbers in the text, e.g. c000001, pay0000694, 20000, 12.50."""
    found = re.findall(r"[A-Za-z]{1,5}\d[\w.]*|\d[\d,]*(?:\.\d+)?", text or "")
    return {_canonical_fact(f) for f in found if _canonical_fact(f)}


def _content_tokens(text: str) -> set[str]:
    return {
        token
        for token in _normalize(text).split()
        if len(token) >= 3 and token not in _STOPWORDS
    }


def correct_tool(ctx) -> bool:
    """Marks the tool choice: right source(s) used, wrong one not used."""
    expected = set(ctx.metadata.get("expected_tools") or [])
    used = set(ctx.output.tools_used or [])

    if ctx.metadata.get("category") == "neither":
        return not used
    if not expected.issubset(used):
        return False
    if "run_sql_readonly" not in expected and "run_sql_readonly" in used:
        return False
    if "search_policies" not in expected and "search_policies" in used:
        return False
    return True


def correct_answer(ctx) -> bool:
    """Marks the answer: the expected IDs and numbers must be there, plus most of the expected wording."""
    expected = ctx.expected_output or ""
    got = ctx.output.answer or ""
    got_normalized = _normalize(got)
    got_tokens = set(got_normalized.split())

    # "Neither" questions expect a refusal, and refusals are worded a hundred ways.
    if ctx.metadata.get("category") == "neither":
        return any(marker in got_normalized for marker in _REFUSAL_MARKERS)

    if not _facts(expected).issubset(_facts(got)):
        return False

    expected_tokens = _content_tokens(expected)
    if not expected_tokens:
        return _normalize(expected) in got_normalized
    present = expected_tokens & got_tokens
    return (len(present) / len(expected_tokens)) >= ANSWER_COVERAGE_THRESHOLD


def build_dataset(questions: list[dict]) -> Dataset:
    return Dataset(
        name="support-assistant-24",
        cases=[
            Case(
                name=q["id"],
                inputs=q["question"],
                expected_output=q["expected_answer"],
                metadata={
                    "id": q["id"],
                    "category": q["category"],
                    "expected_tools": q["expected_tools"],
                },
            )
            for q in questions
        ],
        evaluators=[correct_tool, correct_answer],
    )


def run_evaluation(
    questions_path: str | Path | None = None,
    model=None,
    limit: int | None = None,
) -> dict:
    """Runs every question through the agent and marks tool choice and answer."""
    questions = load_questions(questions_path)
    if limit:
        questions = questions[:limit]
    dataset = build_dataset(questions)

    def task(question: str) -> AgentOutput:
        result = run_agent(question, model=model)
        return AgentOutput(
            answer=result.answer,
            tools_used=result.tools_used,
            steps=result.steps,
            stop_reason=result.stop_reason,
            log_path=result.log_path,
        )

    report = dataset.evaluate_sync(task, max_concurrency=1, progress=False)

    rows = []
    for case in report.cases:
        output = case.output
        rows.append(
            {
                "id": case.metadata["id"],
                "question": case.inputs,
                "category": case.metadata["category"],
                "expected_tools": case.metadata["expected_tools"],
                "tools_used": output.tools_used,
                "correct_tool": bool(case.assertions["correct_tool"].value),
                "expected_answer": case.expected_output,
                "answer": output.answer,
                "correct_answer": bool(case.assertions["correct_answer"].value),
                "steps": output.steps,
                "stop_reason": output.stop_reason,
                "log_path": output.log_path,
            }
        )

    summary = {
        "total": len(rows),
        "correct_tool": sum(r["correct_tool"] for r in rows),
        "correct_answer": sum(r["correct_answer"] for r in rows),
        "by_category": {
            category: {
                "total": group["total"],
                "correct_tool": group["correct_tool"],
                "correct_answer": group["correct_answer"],
            }
            for category, group in sorted(_by_category(rows).items())
        },
        "failure_taxonomy": _failure_taxonomy(rows),
        "rows": rows,
    }
    return summary


def _by_category(rows: list[dict]) -> dict:
    grouped: dict[str, dict] = {}
    for row in rows:
        bucket = grouped.setdefault(
            row["category"], {"total": 0, "correct_tool": 0, "correct_answer": 0}
        )
        bucket["total"] += 1
        bucket["correct_tool"] += int(row["correct_tool"])
        bucket["correct_answer"] += int(row["correct_answer"])
    return grouped


def _failure_taxonomy(rows: list[dict]) -> dict:
    counts: Counter = Counter()
    for row in rows:
        if not row["correct_tool"]:
            counts["wrong-tool"] += 1
        if row["correct_tool"] and not row["correct_answer"]:
            counts["right-tool-wrong-answer"] += 1
        if row["stop_reason"] == "loop_cap":
            counts["loop-cap"] += 1
        if row["stop_reason"] == "error":
            counts["error"] += 1
    return dict(counts)


def _tick(value: bool) -> str:
    return "yes" if value else "no"


def write_reports(summary: dict) -> tuple[Path, Path]:
    RESULTS_JSON.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_JSON.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    lines = [
        "# Evaluation report — support assistant (24 questions)",
        "",
        f"- **Correct tool: {summary['correct_tool']} / {summary['total']}**",
        f"- **Correct answer: {summary['correct_answer']} / {summary['total']}**",
        "",
        "## By category",
        "",
        "| Category | Questions | Correct tool | Correct answer |",
        "|---|---:|---:|---:|",
    ]
    for category, group in summary["by_category"].items():
        lines.append(
            f"| {category} | {group['total']} | {group['correct_tool']} | {group['correct_answer']} |"
        )
    lines += [
        "",
        "## Failure taxonomy",
        "",
    ]
    if summary["failure_taxonomy"]:
        lines += [f"- {name}: {count}" for name, count in sorted(summary["failure_taxonomy"].items())]
        largest_name, largest_count = max(
            summary["failure_taxonomy"].items(), key=lambda item: item[1]
        )
        lines.append("")
        lines.append(f"Largest failure category: **{largest_name}** ({largest_count})")
    else:
        lines.append("- none")
    lines += [
        "",
        "## Per question",
        "",
        "| ID | Category | Expected tools | Tools used | Tool? | Answer? | Steps | Stop |",
        "|---|---|---|---|---|---|---:|---|",
    ]
    for row in summary["rows"]:
        lines.append(
            f"| {row['id']} | {row['category']} | {', '.join(row['expected_tools']) or '(none)'} "
            f"| {', '.join(row['tools_used']) or '(none)'} | {_tick(row['correct_tool'])} "
            f"| {_tick(row['correct_answer'])} | {row['steps']} | {row['stop_reason']} |"
        )
    lines += [
        "",
        "Full expected/got answers and log paths are in `results.json`.",
        "",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    return REPORT_MD, RESULTS_JSON


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the 24-question evaluation and write the score report."
    )
    parser.add_argument("--questions", default=None, help="Path to the questions CSV.")
    parser.add_argument("--limit", type=int, default=None, help="Only run the first N questions.")
    args = parser.parse_args(argv)

    summary = run_evaluation(questions_path=args.questions, limit=args.limit)
    report_md, results_json = write_reports(summary)

    print(f"Correct tool:   {summary['correct_tool']} / {summary['total']}")
    print(f"Correct answer: {summary['correct_answer']} / {summary['total']}")
    print(f"Report:  {report_md}")
    print(f"Results: {results_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
