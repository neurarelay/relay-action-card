# MCP Blocked-Call Conformance Kit

MCP Blocked-Call Conformance Kit v0.1 is a small, dependency-free Python reference for one lifecycle question: what should an implementation prove when policy blocks a tool call before the handler runs?

The kit separates the policy decision from the execution outcome and makes the no-dispatch boundary testable:

```text
policy decision -> dispatch boundary -> execution disposition
```

## Run the reference

```bash
python3 -m unittest discover \
  -s examples/mcp/blocked_call_conformance \
  -p 'test_*.py' \
  -v
```

The tests prove that a blocked call returns `not_executed`, does not attempt dispatch, and never invokes the handler. They also prove that a handler failure after dispatch remains distinguishable from a call that never executed.

## Minimal receipt shape

```json
{
  "schema_id": "mcp-blocked-call-conformance.v0.1",
  "tool_call": {
    "id": "call-blocked-1",
    "name": "read_private_file",
    "args_hash": "sha256:<digest>"
  },
  "policy_decision": {
    "decision": "block",
    "reason_code": "filesystem_root_not_allowed",
    "policy_ref": "policy:filesystem-root"
  },
  "execution": {
    "dispatch_attempted": false,
    "handler_invoked": false,
    "disposition": "not_executed"
  }
}
```

The shape preserves the original tool-call identity, policy decision, dispatch status, and execution disposition. It does not define policy semantics, a sandbox, an authority service, a transport extension, or a final tool-result format.

## Python SDK integration seam

An MCP host or SDK adapter can map its existing pre-handler decision point to `PolicyDecision`, call `dispatch_tool_call`, and retain the returned receipt alongside its own result handling. The adapter remains responsible for enforcement and transport; this kit only makes the lifecycle contract explicit and regression-testable.

The intended first upstream contribution is a small docs-and-tests slice. A native SDK API should follow only if maintainers confirm that the lifecycle shape belongs in the SDK.

## Boundary and claim posture

This is a local synthetic reference artifact. It does not call a real MCP server, execute a real tool, store raw arguments, issue credentials, claim provider approval, claim MCP endorsement, or claim upstream adoption. The public repository remains the proof surface; any upstream contribution requires separate approval.
