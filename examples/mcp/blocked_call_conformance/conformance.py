"""Reference lifecycle semantics for policy-gated MCP-style tool calls.

The module deliberately owns only the lifecycle boundary. A host runtime owns
policy evaluation, handler execution, transport, and final result handling.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, Callable, Literal


Decision = Literal["allow", "block", "escalate"]
ExecutionDisposition = Literal[
    "not_executed",
    "escalated",
    "executed",
    "failed_after_dispatch",
]

SCHEMA_ID = "mcp-blocked-call-conformance.v0.1"


@dataclass(frozen=True)
class PolicyDecision:
    """The policy verdict made before the handler boundary."""

    decision: Decision
    reason_code: str
    policy_ref: str | None = None


@dataclass(frozen=True)
class ConformanceReceipt:
    """Safe lifecycle metadata for one tool invocation.

    Raw arguments, credentials, paths, prompts, and tool results are
    intentionally absent. ``dispatch_attempted`` and ``handler_invoked`` make
    the no-side-effect boundary observable rather than implied by a status
    string.
    """

    tool_call_id: str
    tool_name: str
    args_hash: str
    policy_decision: PolicyDecision
    dispatch_attempted: bool
    handler_invoked: bool
    execution_disposition: ExecutionDisposition

    def to_dict(self) -> dict[str, Any]:
        """Return the portable, JSON-safe receipt shape."""

        return {
            "schema_id": SCHEMA_ID,
            "tool_call": {
                "id": self.tool_call_id,
                "name": self.tool_name,
                "args_hash": self.args_hash,
            },
            "policy_decision": {
                "decision": self.policy_decision.decision,
                "reason_code": self.policy_decision.reason_code,
                "policy_ref": self.policy_decision.policy_ref,
            },
            "execution": {
                "dispatch_attempted": self.dispatch_attempted,
                "handler_invoked": self.handler_invoked,
                "disposition": self.execution_disposition,
            },
        }


@dataclass(frozen=True)
class ExecutionOutcome:
    """The runtime result kept separate from the policy receipt."""

    disposition: ExecutionDisposition
    value: Any = None
    error_type: str | None = None


def hash_arguments(arguments: Any) -> str:
    """Create a stable correlation hash without storing the raw arguments."""

    canonical = json.dumps(
        arguments,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return f"sha256:{hashlib.sha256(canonical).hexdigest()}"


def dispatch_tool_call(
    *,
    tool_call_id: str,
    tool_name: str,
    args_hash: str,
    policy_decision: PolicyDecision,
    handler: Callable[[], Any],
) -> tuple[ExecutionOutcome, ConformanceReceipt]:
    """Apply one policy decision and make the execution boundary observable.

    A blocked or escalated call returns before ``handler`` is invoked. An
    allowed call records dispatch before invoking the handler, so a handler
    failure is distinguishable from a call that never executed.
    """

    if not tool_call_id:
        raise ValueError("tool_call_id must be non-empty")
    if not tool_name:
        raise ValueError("tool_name must be non-empty")
    if not args_hash.startswith("sha256:"):
        raise ValueError("args_hash must use the sha256: prefix")
    if policy_decision.decision not in {"allow", "block", "escalate"}:
        raise ValueError("policy decision must be allow, block, or escalate")
    if not policy_decision.reason_code:
        raise ValueError("reason_code must be non-empty")

    if policy_decision.decision == "block":
        disposition: ExecutionDisposition = "not_executed"
        outcome = ExecutionOutcome(disposition=disposition)
        return outcome, ConformanceReceipt(
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            args_hash=args_hash,
            policy_decision=policy_decision,
            dispatch_attempted=False,
            handler_invoked=False,
            execution_disposition=disposition,
        )

    if policy_decision.decision == "escalate":
        disposition = "escalated"
        outcome = ExecutionOutcome(disposition=disposition)
        return outcome, ConformanceReceipt(
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            args_hash=args_hash,
            policy_decision=policy_decision,
            dispatch_attempted=False,
            handler_invoked=False,
            execution_disposition=disposition,
        )

    try:
        value = handler()
    except Exception as error:
        disposition = "failed_after_dispatch"
        outcome = ExecutionOutcome(
            disposition=disposition,
            error_type=type(error).__name__,
        )
        return outcome, ConformanceReceipt(
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            args_hash=args_hash,
            policy_decision=policy_decision,
            dispatch_attempted=True,
            handler_invoked=True,
            execution_disposition=disposition,
        )

    disposition = "executed"
    outcome = ExecutionOutcome(disposition=disposition, value=value)
    return outcome, ConformanceReceipt(
        tool_call_id=tool_call_id,
        tool_name=tool_name,
        args_hash=args_hash,
        policy_decision=policy_decision,
        dispatch_attempted=True,
        handler_invoked=True,
        execution_disposition=disposition,
    )
