# MCP Blocked-Call Conformance Proposal

MCP implementations can converge on a shared lifecycle contract without sharing one policy engine, sandbox, authority service, or transport design.

This repository now includes a small Python reference in [`examples/mcp/blocked_call_conformance`](../examples/mcp/blocked_call_conformance/). It turns the issue’s central invariant into executable proof:

```text
blocked policy decision -> no dispatch -> handler not invoked -> not_executed
```

## The proposed contract

The reference receipt preserves four interoperable facts:

1. the original tool-call identity;
2. the policy decision outcome;
3. whether dispatch was attempted;
4. the execution disposition, such as `not_executed` versus `failed_after_dispatch`.

Safe correlation metadata includes an arguments hash, a reason code, and an optional policy reference. Raw arguments, credentials, filesystem paths, prompts, and tool results remain outside the receipt.

## Why the first slice is a reference and test contract

The Python SDK can adopt the lifecycle semantics without accepting a new authority model. The reference keeps runtime ownership explicit:

| Concern | Owner |
| --- | --- |
| Policy evaluation | Host or runtime policy layer |
| Dispatch enforcement | Host or SDK integration boundary |
| Handler execution | Runtime-owned tool path |
| Lifecycle receipt | Adapter or SDK integration |
| Final tool result | Runtime-owned result path |

The first contribution should therefore be a runnable example and regression tests. A native SDK hook or receipt type should follow only after maintainers confirm the desired API seam.

## Review command

```bash
npm run verify:mcp-blocked-call-conformance
```

The command uses only the Python standard library and runs the blocked, escalated, allowed, post-dispatch failure, and safe-metadata cases.

## Review boundary

The artifact is a reviewable local candidate. It does not call a real MCP server, alter the Python SDK, create an upstream branch, open a pull request, claim MCP endorsement, or claim adoption. Any public contribution remains separately approval-gated.
