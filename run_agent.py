"""Run the draft-only agent once over data/inbox. Nothing is ever sent."""
import asyncio
import sys

from claude_agent_sdk import ClaudeSDKError

from inbox_drafter.agent import run


def main() -> int:
    try:
        result = asyncio.run(run())
    except ClaudeSDKError as exc:
        # The spend cap and turn cap end the run this way; the log has details.
        print(f"run stopped: {exc}", file=sys.stderr)
        print("See runtime/activity.jsonl. Drafts saved so far are in runtime/drafts/.")
        return 1
    if result is None:
        print("no result message from the agent", file=sys.stderr)
        return 1
    cost = f"${result.total_cost_usd:.4f}" if result.total_cost_usd is not None else "unknown"
    print(f"\n[{result.subtype}] turns={result.num_turns} cost={cost}")
    print("Drafts are in runtime/drafts/. Review them with: python approve.py")
    return 1 if result.is_error else 0


if __name__ == "__main__":
    sys.exit(main())
