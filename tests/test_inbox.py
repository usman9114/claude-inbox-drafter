import asyncio
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from inbox_drafter.agent import (
    GET_TOOL, SAVE_TOOL, ActivityLog, build_options, make_guard,
)
from inbox_drafter.mailbox import INBOX, Mailbox, MailboxError


class MailboxTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.box = Mailbox(INBOX, self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_lists_synthetic_inbox(self):
        rows = self.box.list_emails()
        self.assertEqual(len(rows), 8)
        self.assertFalse(any(r["has_draft"] for r in rows))

    def test_save_and_approve_flow(self):
        self.box.save_draft("03-fees", "Re: fees", "Hello Lena", "none", "routine")
        self.assertTrue(self.box.list_emails()[2]["has_draft"])
        dest = self.box.decide("03-fees", True, "tester")
        self.assertEqual(json.loads(dest.read_text())["status"], "approved")
        self.assertEqual(self.box.pending(), [])

    def test_refuses_bad_input(self):
        with self.assertRaises(MailboxError):
            self.box.get_email("../../etc/passwd")
        with self.assertRaises(MailboxError):
            self.box.save_draft("nope", "s", "b", "none", "n")
        with self.assertRaises(MailboxError):
            self.box.save_draft("03-fees", "s", "b", "send_it", "n")
        with self.assertRaises(MailboxError):
            self.box.save_draft("03-fees", "s", "   ", "none", "n")

    def test_no_send_capability_exists(self):
        names = [n for n in dir(Mailbox) if not n.startswith("_")]
        self.assertFalse([n for n in names if "send" in n or "forward" in n])


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.log = ActivityLog(self.tmp / "activity.jsonl")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def call(self, guard, name):
        return asyncio.run(guard({"tool_name": name, "tool_input": {}}, None, None))

    def decision(self, out):
        return out.get("hookSpecificOutput", {}).get("permissionDecision", "allow")

    def test_denies_tools_off_the_list(self):
        guard = make_guard(self.log)
        for name in ("Bash", "Write", "WebFetch", "mcp__gmail__send"):
            self.assertEqual(self.decision(self.call(guard, name)), "deny")
        self.assertEqual(self.decision(self.call(guard, GET_TOOL)), "allow")
        events = [json.loads(l)["event"] for l in self.log.path.read_text().splitlines()]
        self.assertEqual(events.count("denied"), 4)

    def test_only_the_drafting_skill(self):
        guard = make_guard(self.log)
        run = lambda skill: asyncio.run(guard({"tool_name": "Skill", "tool_input": {"skill": skill}}, None, None))
        self.assertEqual(self.decision(run("reply-drafting")), "allow")
        self.assertEqual(self.decision(run("doctor")), "deny")

    def test_draft_cap(self):
        guard = make_guard(self.log, max_drafts=2)
        self.assertEqual(self.decision(self.call(guard, SAVE_TOOL)), "allow")
        self.assertEqual(self.decision(self.call(guard, SAVE_TOOL)), "allow")
        self.assertEqual(self.decision(self.call(guard, SAVE_TOOL)), "deny")

    def test_options_lock_down_the_agent(self):
        opts = build_options(Mailbox(INBOX, self.tmp), self.log)
        self.assertEqual(opts.tools, ["Skill"])
        self.assertEqual(opts.permission_mode, "dontAsk")
        self.assertIsNotNone(opts.max_budget_usd)
        self.assertFalse(any("send" in t for t in opts.allowed_tools))


if __name__ == "__main__":
    unittest.main()
