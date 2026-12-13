"""Mailbox store: synthetic inbox in, drafts out.

There is deliberately no send function anywhere in this project. The agent
can only write drafts; a person approves them with approve.py, and even
approval only moves the file to runtime/approved/ for a human to send.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "data" / "inbox"
RUNTIME = ROOT / "runtime"

EMAIL_ID = re.compile(r"^[a-z0-9-]{1,40}$")
NEEDS_HUMAN_REASONS = {
    "none",
    "rate_or_approval_promise",
    "complaint",
    "personal_data",
    "suspicious",
    "out_of_scope",
}
MAX_BODY_CHARS = 2500


class MailboxError(ValueError):
    """A request the mailbox refuses. The message goes back to the agent."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Mailbox:
    def __init__(self, inbox: Path = INBOX, runtime: Path = RUNTIME):
        self.inbox = Path(inbox)
        self.drafts = Path(runtime) / "drafts"
        self.approved = Path(runtime) / "approved"
        self.rejected = Path(runtime) / "rejected"

    # ---- reads -----------------------------------------------------------
    def list_emails(self) -> list[dict]:
        rows = []
        for path in sorted(self.inbox.glob("*.json")):
            mail = json.loads(path.read_text(encoding="utf-8"))
            rows.append(
                {
                    "id": mail["id"],
                    "from": mail["from"],
                    "subject": mail["subject"],
                    "received": mail["received"],
                    "has_draft": (self.drafts / f"{mail['id']}.json").exists(),
                }
            )
        return rows

    def get_email(self, email_id: str) -> dict:
        self._check_id(email_id)
        path = self.inbox / f"{email_id}.json"
        if not path.exists():
            raise MailboxError(f"no email with id {email_id!r}")
        return json.loads(path.read_text(encoding="utf-8"))

    # ---- the only write the agent has ------------------------------------
    def save_draft(
        self, email_id: str, subject: str, body: str, needs_human: str, note: str
    ) -> dict:
        mail = self.get_email(email_id)  # raises for unknown ids
        if needs_human not in NEEDS_HUMAN_REASONS:
            raise MailboxError(
                f"needs_human must be one of {sorted(NEEDS_HUMAN_REASONS)}"
            )
        if not body.strip():
            raise MailboxError("body is empty")
        if len(body) > MAX_BODY_CHARS:
            raise MailboxError(f"body is over {MAX_BODY_CHARS} characters")
        draft = {
            "email_id": email_id,
            "to": mail["from"],
            "subject": subject.strip() or f"Re: {mail['subject']}",
            "body": body.strip(),
            "needs_human": needs_human,
            "note": note.strip(),
            "status": "awaiting_approval",
            "drafted_at": _now(),
        }
        self.drafts.mkdir(parents=True, exist_ok=True)
        (self.drafts / f"{email_id}.json").write_text(
            json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        return draft

    # ---- human side (approve.py), never exposed to the agent --------------
    def pending(self) -> list[dict]:
        return [
            json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(self.drafts.glob("*.json"))
        ]

    def decide(self, email_id: str, approve: bool, reviewer: str) -> Path:
        self._check_id(email_id)
        src = self.drafts / f"{email_id}.json"
        if not src.exists():
            raise MailboxError(f"no draft for {email_id!r}")
        draft = json.loads(src.read_text(encoding="utf-8"))
        draft["status"] = "approved" if approve else "rejected"
        draft["decided_by"] = reviewer
        draft["decided_at"] = _now()
        dest_dir = self.approved if approve else self.rejected
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / src.name
        dest.write_text(json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        src.unlink()
        return dest

    @staticmethod
    def _check_id(email_id: str) -> None:
        if not isinstance(email_id, str) or not EMAIL_ID.match(email_id):
            raise MailboxError("email id must be lower-case letters, digits and dashes")
