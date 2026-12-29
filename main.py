
import sys
from src.agent.loop import run_agent
from src.agent.model import GroqConfigurationError, OllamaConfigurationError
def ask(question: str) -> None:
    try:
        result = run_agent(question)
    except (GroqConfigurationError, OllamaConfigurationError) as exc:
        print(f"Configuration error: {exc}")
        raise SystemExit(2) from exc

    print(result.answer)
    tools = ", ".join(result.tools_used) if result.tools_used else "(none)"
    print(f"\nTools used: {tools} | Steps: {result.steps} | Stop: {result.stop_reason}")
    print(f"Run log: {result.log_path}")

def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    if len(sys.argv) > 1:
        ask(" ".join(sys.argv[1:]))
        return 0

    print("Support assistant - ask a question ('quit' to exit).")
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if question.lower() in {"quit", "exit"}:
            return 0
        if question:
            ask(question)

if __name__ == "__main__":
    raise SystemExit(main())
