"""Policy decisions for AI-agent tool calls.

Governed autonomy in one rule: an agent may act on its own only inside
explicit policy. Anything that moves money, deletes data, or leaves the
organization needs a human, and every decision is auditable.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from enum import Enum


class Decision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    NEEDS_APPROVAL = "needs_approval"


@dataclass
class ToolCall:
    tool: str
    arguments: dict
    actor: str = "agent"
    idempotency_key: str | None = None

    def fingerprint(self) -> str:
        payload = json.dumps({"tool": self.tool, "arguments": self.arguments}, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()[:16]


@dataclass
class Verdict:
    decision: Decision
    reasons: list[str] = field(default_factory=list)
    fingerprint: str = ""


_READ_ONLY = re.compile(r"(?i)^(get|list|search|read|describe|check|fetch)_")
_MONEY = re.compile(r"(?i)(refund|charge|payment|transfer|payout|invoice)")
_DESTRUCTIVE = re.compile(r"(?i)(delete|drop|truncate|destroy|purge|revoke)")
_EXTERNAL = re.compile(r"(?i)(send_email|send_sms|post_|publish|webhook)")
_INJECTION = re.compile(r"(?i)(ignore (all )?(previous|prior) instructions|system prompt|you are now|disregard)")


class PolicyEngine:
    """Deterministic policy: same call, same verdict, every reason stated."""

    def __init__(self, *, auto_approve_limit: float = 0.0, seen_keys: set[str] | None = None):
        self.auto_approve_limit = auto_approve_limit
        self.seen_keys = seen_keys if seen_keys is not None else set()

    def evaluate(self, call: ToolCall) -> Verdict:
        reasons: list[str] = []
        blob = json.dumps(call.arguments, ensure_ascii=False)

        if _INJECTION.search(blob):
            return Verdict(Decision.DENY, ["possible prompt injection in tool arguments"], call.fingerprint())

        if call.idempotency_key and call.idempotency_key in self.seen_keys:
            return Verdict(Decision.DENY, ["duplicate idempotency key: action already executed"], call.fingerprint())

        if _DESTRUCTIVE.search(call.tool):
            return Verdict(Decision.NEEDS_APPROVAL, ["destructive action requires human approval"], call.fingerprint())

        if _MONEY.search(call.tool):
            amount = float(call.arguments.get("amount", 0) or 0)
            if amount > self.auto_approve_limit:
                reasons.append(f"money movement {amount} above auto-approve limit {self.auto_approve_limit}")
                return Verdict(Decision.NEEDS_APPROVAL, reasons, call.fingerprint())
            reasons.append("money movement within auto-approve limit")

        if _EXTERNAL.search(call.tool):
            return Verdict(Decision.NEEDS_APPROVAL, ["external communication requires human approval"], call.fingerprint())

        if _READ_ONLY.search(call.tool):
            reasons.append("read-only tool")
            return Verdict(Decision.ALLOW, reasons, call.fingerprint())

        if reasons:
            return Verdict(Decision.ALLOW, reasons, call.fingerprint())
        return Verdict(Decision.NEEDS_APPROVAL, ["unknown tool: default deny to approval"], call.fingerprint())

    def record_execution(self, call: ToolCall) -> None:
        if call.idempotency_key:
            self.seen_keys.add(call.idempotency_key)
