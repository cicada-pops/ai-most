"""What the chat server attests (authority: "The owner's word comes only from what the chat server attests"): the records
of presses are read only when the edge account (its id) wrote them."""

from __future__ import annotations

import unittest

from attested import ChatWorld
from helpers import IsolatedTest

from aimost import attest


class Records(ChatWorld, IsolatedTest):
    def setUp(self):
        super().setUp()
        self.chat_world("deployer")

    def presses(self, pid):
        return attest.presses(lambda m, p, b=None: self.chat(m, p, b), self.edge, pid)

    def test_only_the_edge_accounts_records_are_attested(self):
        pid = self.question()
        self.press_record(pid, "answer", part="1", option=1)
        self.press_record(pid, "answer", author=self.bot, part="1", option=2)
        self.press_record(pid, "answer", author=self.rogue, part="1", option=2)
        self.press_record(pid, "answer", author=self.ann, part="1", option=2)           # even the owner's own account
        got = self.presses(pid)
        self.assertEqual([(r["option"], r["user_id"]) for r in got], [(1, self.ann)])
        self.assertEqual(self.chat.posts[got[0]["record"]]["user_id"], self.edge)

    def test_a_press_list_on_a_bot_post_is_not_a_record(self):
        pid = self.question(card=False)                                   # drawn by the role's bot itself
        rec = {"post": pid, "kind": "answer", "part": "1", "option": 1, "user_id": self.ann, "at": 1}
        self.chat.posts[pid]["props"]["aimost_presses"] = [rec]           # the bot's own post: it may write anything
        self.assertEqual(self.presses(pid), [])
        self.chat.posts[pid]["user_id"] = self.edge                       # the edge's post, but not a card
        self.assertEqual(self.presses(pid), [])
        self.chat.posts[pid]["props"]["aimost_card"] = {"kind": "ask", "q": "q1", "requester": self.bot}
        self.assertEqual([(r["record"], r["user_id"]) for r in self.presses(pid)], [(pid + ":1", self.ann)])

    def test_a_record_names_one_post_and_no_edge_id_attests_nothing(self):
        a, b = self.question(), self.question()
        self.press_record(a, "answer", part="1", option=1)
        self.assertEqual(self.presses(b), [])
        self.assertEqual(attest.presses(lambda m, p, b=None: self.chat(m, p, b), "", a), [])

    def test_a_record_in_a_thread_of_a_reply(self):
        root = self.chat.post(self.dm, self.bot, "root")
        reply = self.chat.post(self.dm, self.bot, "q", root=root, props={"agent": self.role})
        self.press_record(reply, "answer", part="1", option=1)
        self.assertEqual(self.chat.posts[[x for x in self.chat.posts if x not in (root, reply)][0]]["root_id"], root)
        self.assertEqual(len(self.presses(reply)), 1)

    def test_only_the_edge_accounts_post_is_a_press_post(self):
        pid = self.question()
        rec = self.chat.posts[self.press_record(pid, "answer", part="1", option=1)]
        forged = self.chat.posts[self.press_record(pid, "answer", author=self.rogue, part="1", option=1)]
        self.assertTrue(attest.is_press_post(rec, self.edge))
        self.assertFalse(attest.is_press_post(forged, self.edge), "a bot's post of the same shape is an ordinary post")
        self.assertFalse(attest.is_press_post(rec, ""))

    def test_the_id_is_remembered_per_login(self):
        c = dict(self.conn())
        self.assertEqual(attest.remembered_edge(c), self.edge)
        self.assertEqual(attest.remembered_edge(dict(c, EDGE_ACCOUNT="edge2")), "", "another login is another memory")
        self.assertEqual(attest.remembered_edge({k: v for k, v in c.items() if k != "EDGE_ACCOUNT"}), "")

    def test_the_claims_of_a_post_are_only_dicts(self):
        self.assertEqual(attest.claimed({"k": {"1": {"a": 1}, "2": "x"}}, "k"), {"1": {"a": 1}})
        self.assertEqual(attest.claimed({"k": "x"}, "k"), {})


if __name__ == "__main__":
    unittest.main()
