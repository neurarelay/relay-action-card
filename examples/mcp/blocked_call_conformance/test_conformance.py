"""Regression tests for the blocked-call conformance reference."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

try:
    from .conformance import PolicyDecision, dispatch_tool_call, hash_arguments
except ImportError:  # Supports direct unittest discovery from this directory.
    from conformance import PolicyDecision, dispatch_tool_call, hash_arguments


class BlockedCallConformanceTests(unittest.TestCase):
    def test_example_receipt_matches_the_reference_shape(self) -> None:
        example_path = Path(__file__).with_name("example-blocked-receipt.json")
        receipt = json.loads(example_path.read_text(encoding="utf-8"))

        self.assertEqual(
            "mcp-blocked-call-conformance.v0.1", receipt["schema_id"]
        )
        self.assertEqual("block", receipt["policy_decision"]["decision"])
        self.assertFalse(receipt["execution"]["dispatch_attempted"])
        self.assertFalse(receipt["execution"]["handler_invoked"])
        self.assertEqual("not_executed", receipt["execution"]["disposition"])

    def test_blocked_call_is_observable_as_not_executed(self) -> None:
        calls = []

        def handler() -> str:
            calls.append("invoked")
            return "should not happen"

        outcome, receipt = dispatch_tool_call(
            tool_call_id="call-blocked-1",
            tool_name="read_private_file",
            args_hash=hash_arguments({"path": "/private/secret.txt"}),
            policy_decision=PolicyDecision(
                decision="block",
                reason_code="filesystem_root_not_allowed",
                policy_ref="policy:filesystem-root",
            ),
            handler=handler,
        )

        self.assertEqual([], calls)
        self.assertEqual("not_executed", outcome.disposition)
        self.assertEqual("block", receipt.policy_decision.decision)
        self.assertFalse(receipt.dispatch_attempted)
        self.assertFalse(receipt.handler_invoked)
        self.assertEqual("not_executed", receipt.execution_disposition)

    def test_unknown_policy_decision_cannot_fall_through_to_execution(self) -> None:
        calls = []

        with self.assertRaises(ValueError):
            dispatch_tool_call(
                tool_call_id="call-invalid-decision-1",
                tool_name="write_record",
                args_hash=hash_arguments({"record_ref": "record:hash"}),
                policy_decision=PolicyDecision(
                    decision="unknown",  # type: ignore[arg-type]
                    reason_code="invalid_fixture",
                ),
                handler=lambda: calls.append("invoked"),
            )

        self.assertEqual([], calls)

    def test_escalated_call_does_not_cross_the_handler_boundary(self) -> None:
        calls = []

        outcome, receipt = dispatch_tool_call(
            tool_call_id="call-escalated-1",
            tool_name="send_customer_message",
            args_hash=hash_arguments({"recipient_ref": "customer:hash"}),
            policy_decision=PolicyDecision(
                decision="escalate",
                reason_code="external_message_requires_review",
            ),
            handler=lambda: calls.append("invoked"),
        )

        self.assertEqual([], calls)
        self.assertEqual("escalated", outcome.disposition)
        self.assertFalse(receipt.dispatch_attempted)
        self.assertFalse(receipt.handler_invoked)

    def test_allowed_call_separates_execution_from_policy_decision(self) -> None:
        calls = []

        outcome, receipt = dispatch_tool_call(
            tool_call_id="call-allowed-1",
            tool_name="get_order_status",
            args_hash=hash_arguments({"order_ref": "order:hash"}),
            policy_decision=PolicyDecision(
                decision="allow",
                reason_code="read_only_tool",
                policy_ref="policy:read-only",
            ),
            handler=lambda: calls.append("invoked") or {"status": "ready"},
        )

        self.assertEqual(["invoked"], calls)
        self.assertEqual({"status": "ready"}, outcome.value)
        self.assertEqual("executed", outcome.disposition)
        self.assertTrue(receipt.dispatch_attempted)
        self.assertTrue(receipt.handler_invoked)
        self.assertEqual("allow", receipt.policy_decision.decision)

    def test_handler_failure_is_not_reported_as_not_executed(self) -> None:
        def handler() -> None:
            raise RuntimeError("synthetic downstream failure")

        outcome, receipt = dispatch_tool_call(
            tool_call_id="call-failed-1",
            tool_name="write_record",
            args_hash=hash_arguments({"record_ref": "record:hash"}),
            policy_decision=PolicyDecision(
                decision="allow",
                reason_code="policy_allow",
            ),
            handler=handler,
        )

        self.assertEqual("failed_after_dispatch", outcome.disposition)
        self.assertEqual("RuntimeError", outcome.error_type)
        self.assertTrue(receipt.dispatch_attempted)
        self.assertTrue(receipt.handler_invoked)
        self.assertNotEqual("not_executed", receipt.execution_disposition)

    def test_receipt_contains_safe_metadata_only(self) -> None:
        raw_arguments = {
            "path": "/private/secret.txt",
            "token": "synthetic-secret-must-not-persist",
        }
        _, receipt = dispatch_tool_call(
            tool_call_id="call-safe-metadata-1",
            tool_name="read_private_file",
            args_hash=hash_arguments(raw_arguments),
            policy_decision=PolicyDecision(
                decision="block",
                reason_code="filesystem_root_not_allowed",
            ),
            handler=lambda: None,
        )

        serialized = json.dumps(receipt.to_dict(), sort_keys=True)
        self.assertIn("sha256:", serialized)
        self.assertNotIn("/private/secret.txt", serialized)
        self.assertNotIn("synthetic-secret-must-not-persist", serialized)


if __name__ == "__main__":
    unittest.main()
