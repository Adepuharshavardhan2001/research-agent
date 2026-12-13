import argparse
import sys
from pathlib import Path

# Add project root to Python path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent import research_agent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the autonomous research agent on a given topic."
    )
    parser.add_argument(
        "topic",
        nargs="?",
        default="RAG evaluation methods",
        help="Research topic to investigate (default: 'RAG evaluation methods').",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Optional file path to save the generated report.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    topic = args.topic.strip()

    print("=" * 60)
    print(f"Running agent on: {topic}")
    print("=" * 60)

    report = research_agent(topic)

    print()
    print("=" * 60)
    print("FINAL REPORT")
    print("=" * 60)
    print(report)
    print()
    print(f"Report length: {len(report)} characters")

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"Saved report to: {args.output}")


if __name__ == "__main__":
    main()