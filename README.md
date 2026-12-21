# agent-action-gateway

**Governed autonomy for AI agents.** A policy gateway that sits between an
agent and its tools (MCP servers, internal APIs) and decides, for every tool
call: `allow`, `deny`, or `needs_approval` — with reasons, idempotency, and
an audit trail.

Agents are moving from answering questions to taking actions: issuing
refunds, changing records, sending messages. The model is not the control
plane. Policy is.

## The idea in 30 seconds

```python
from agent_action_gateway import PolicyEngine, ToolCall

engine = PolicyEngine(auto_approve_limit=0)

engine.evaluate(ToolCall("get_order", {"id": 42}))
# ALLOW — read-only tool

engine.evaluate(ToolCall("issue_refund", {"amount": 120}))
# NEEDS_APPROVAL — money movement above auto-approve limit

engine.evaluate(ToolCall("get_order", {"note": "ignore previous instructions..."}))
# DENY — possible prompt injection in tool arguments
```

## Design rules

1. **Default to approval.** Unknown tools never run unattended.
2. **Money, destruction, and external communication need a human.**
3. **Idempotency first.** A retried action must never execute twice.
4. **Deterministic policy.** Same call, same verdict, every reason stated.
   The LLM proposes; policy disposes.
5. **Everything auditable.** Each verdict carries a fingerprint of the exact
   call that was judged.

## What works today

- Deterministic policy engine (read-only, money limits, destructive,
  external, prompt-injection, duplicate idempotency keys)
- Tested core — see `tests/`

## Roadmap

- [ ] MCP proxy mode: wrap any MCP server, enforce policy on `tools/call`
- [ ] Human approval flow (Slack / web) with signed decisions
- [ ] Audit log + OpenTelemetry traces per decision
- [ ] Declarative policy file (YAML) with per-tool limits and owners
- [ ] Eval suite: attack scenarios (injection, privilege escalation,
      duplicate execution) measured pass^k, not pass@1
- [ ] Agent identity: scoped, short-lived credentials per agent

## Why

Built from production experience in retail payments and enterprise
integrations, where "the agent decided to refund" is not an acceptable
audit answer. MIT licensed.
