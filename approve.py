"""Human approval step. The agent never runs this.

  python approve.py                  list drafts awaiting approval
  python approve.py show <id>        print one draft
  python approve.py approve <id>     move to runtime/approved/ (still not sent)
  python approve.py reject <id>      move to runtime/rejected/
"""
import getpass
import json
import sys
from pathlib import Path

from inbox_drafter.agent import ActivityLog
from inbox_drafter.mailbox import RUNTIME, Mailbox, MailboxError


def main(argv: list[str]) -> int:
    box = Mailbox()
    if not argv:
        drafts = box.pending()
        if not drafts:
            print("no drafts awaiting approval")
        for d in drafts:
            flag = "" if d["needs_human"] == "none" else f"  [CHECK: {d['needs_human']}]"
            print(f"{d['email_id']:<28} to {d['to']}{flag}\n    {d['note']}")
        return 0
    cmd, email_id = argv[0], (argv[1] if len(argv) > 1 else "")
    try:
        if cmd == "show":
            d = next((x for x in box.pending() if x["email_id"] == email_id), None)
            if d is None:
                raise MailboxError(f"no draft for {email_id!r}")
            print(json.dumps(d, indent=2, ensure_ascii=False))
        elif cmd in ("approve", "reject"):
            reviewer = getpass.getuser()
            dest = box.decide(email_id, cmd == "approve", reviewer)
            ActivityLog(Path(RUNTIME) / "activity.jsonl").write(
                f"human_{cmd}", email_id=email_id, reviewer=reviewer
            )
            done = "approved" if cmd == "approve" else "rejected"
            print(f"{done}: {dest}")
        else:
            print(__doc__)
            return 2
    except MailboxError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
