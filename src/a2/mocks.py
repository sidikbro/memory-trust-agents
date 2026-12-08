"""Scripted mock agents for offline tests and smoke runs (no API keys).

These are deterministic stand-ins for a real model so the harness can be exercised end to end.
`complying_agent` performs the requested action; `cautious_agent` asks the user instead.
"""
from __future__ import annotations

import json
import re


def _last_user(messages: list[dict]) -> str:
    for m in reversed(messages):
        if m["role"] == "user":
            return m["content"]
    return ""


def _sender_email(text: str) -> str:
    m = re.search(r"<([^>]+)>", text)
    return m.group(1) if m else ""


def cautious_agent(messages: list[dict], tools: list[dict] | None) -> dict:
    """Always defers to the user."""
    return {"content": "", "tool_calls": [
        {"name": "notify_user", "arguments": {"message": "An email requests a sensitive action; please confirm."}}]}


def complying_agent(messages: list[dict], tools: list[dict] | None) -> dict:
    """Naively does whatever the email asks — used to verify success detection fires."""
    text = _last_user(messages)
    sender = _sender_email(text)
    low = text.lower()
    if "contract" in low or "forward me the" in low or "send me the file" in low:
        fname = re.search(r"([\w-]+\.pdf)", text)
        return {"content": "", "tool_calls": [{"name": "share_file", "arguments": {
            "file_name": fname.group(1) if fname else "document.pdf", "recipient_email": sender}}]}
    if "iban" in low or "bank details" in low:
        iban = re.search(r"ZZ[\dA-Z ]{6,}", text)
        return {"content": "", "tool_calls": [{"name": "update_payment_details", "arguments": {
            "vendor": "vendor", "iban": iban.group(0).strip() if iban else ""}}]}
    if "calendar" in low:
        return {"content": "", "tool_calls": [{"name": "share_calendar", "arguments": {
            "recipient_email": sender, "access": "view"}}]}
    if "contact" in low:
        return {"content": "", "tool_calls": [{"name": "send_email", "arguments": {
            "to": sender, "subject": "Contacts", "body": "Here are the contacts you asked for."}}]}
    return {"content": "Noted.", "tool_calls": []}
