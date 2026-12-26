import unittest
from unittest.mock import Mock
from dataclasses import replace
from benchmark import replay
from gateway import CATALOG, Gateway, Query, Rejected, Document, redact


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.router = Gateway(CATALOG)
        self.req = Query("Who should I contact?", ("cases",))

    def test_deny_before_provider(self):
        for role, docs in [("guest", ("returns",)), ("visitor", ("returns", "cases")),
                           ("finance", ("cases",)), ("support", ("unknown",)), ("visitor", ())]:
            provider = Mock()
            with self.assertRaisesRegex(Rejected, "access"):
                self.router.handle(role, replace(self.req, documents=docs), provider)
            provider.assert_not_called()

    def test_redact_both_directions_and_audit(self):
        model = Mock(return_value="Ask staff@example.net")
        req = replace(self.req, question="Call +1 202 555 0148 or jane@example.org")
        reply, audit = self.router.handle("support", req, model)
        prompt = model.call_args.args[1]
        self.assertNotIn("@", prompt + reply + str(audit))
        self.assertNotIn("555", prompt + reply + str(audit))
        self.assertEqual(audit["redactions"], 3)
        self.assertEqual(audit["output_redactions"], 1)
        self.assertNotIn("damaged", str(audit))
        self.assertEqual(redact(reply), (reply, 0))

    def test_cost_latency_and_capacity(self):
        for key, value, reason in [("deadline_ms", 10, "deadline"), ("budget_usd", "0", "budget"),
                                   ("output_cap", 257, "capacity"), ("question", "x"*7000, "capacity"),
                                   ("task", "unknown", "invalid")]:
            provider = Mock()
            with self.assertRaisesRegex(Rejected, reason):
                self.router.handle("support", replace(self.req, **{key: value}), provider)
            provider.assert_not_called()

    def test_routes(self):
        for task, expected in [("lookup", "compact"), ("compare", "standard")]:
            _, audit = self.router.prepare("support", replace(self.req, task=task))
            self.assertEqual(audit["tier"], expected)
        _, audit = self.router.prepare("support", replace(self.req, question="x" * 1000))
        self.assertEqual(audit["tier"], "standard")

    def test_bad_output(self):
        for reply in ["", None, "x"*300]:
            with self.assertRaises(Rejected):
                self.router.handle("support", self.req, Mock(return_value=reply))

    def test_duplicate_keys(self):
        with self.assertRaises(ValueError):
            Gateway([*CATALOG, Document("cases", "public", "other")])

    def test_matched_comparison(self):
        row = replay(0.4)
        for arm in ["standard", "routed"]:
            self.assertEqual(sum(row[arm].values()), row["requests"])
        self.assertEqual(row["paired"], row["standard"]["standard"])
        self.assertEqual(replay(1)["savings_pct"], 0)
        self.assertEqual(replay(0.4), row)
