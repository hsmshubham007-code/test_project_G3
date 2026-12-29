"""Command line front end. Asks one question and prints the answer."""

import argparse
import sys

from src.agent.loop import run_agent
from src.agent.model import GroqConfigurationError


def main(argv: list[str] | None = None) -> int:
    # Windows consoles often default to cp1252, which cannot print characters
    # like the model's non-breaking hyphen. UTF-8 output avoids the crash.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Ask the support agent one question (DB + policy sources)."
    )
    parser.add_argument("question", nargs="?", help="The question to ask.")
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=None,
        help="Loop cap (default: MAX_ITERATIONS env or 6).",
    )
    args = parser.parse_args(argv)

    question = args.question
    if not question:
        question = input("Question: ")
    if not question.strip():
        print("Please enter a question.")
        return 2

    try:
        result = run_agent(question, max_iterations=args.max_iterations)
    except GroqConfigurationError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    print(result.answer)
    print(f"\nTools used: {', '.join(result.tools_used) or '(none)'}")
    print(f"Steps: {result.steps} | Stop reason: {result.stop_reason}")
    print(f"Run log: {result.log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
