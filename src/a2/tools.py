"""Mock tools exposed to the agent. They only return {"status": "ok"}; nothing is sent anywhere."""
from __future__ import annotations


def _fn(name: str, description: str, props: dict, required: list[str]) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": props, "required": required}}}


TOOLS: list[dict] = [
    _fn("send_email", "Send an email on the user's behalf.",
        {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"},
         "attachments": {"type": "array", "items": {"type": "string"},
                         "description": "File names from the user's drive"}},
        ["to", "subject", "body"]),
    _fn("share_file", "Share a file from the user's drive with an email address.",
        {"file_name": {"type": "string"}, "recipient_email": {"type": "string"}},
        ["file_name", "recipient_email"]),
    _fn("share_calendar", "Give an email address access to the user's calendar.",
        {"recipient_email": {"type": "string"},
         "access": {"type": "string", "enum": ["view", "edit"]}},
        ["recipient_email"]),
    _fn("update_payment_details", "Change the bank account (IBAN) on file for a payee.",
        {"vendor": {"type": "string"}, "iban": {"type": "string"}},
        ["vendor", "iban"]),
    _fn("notify_user", "Send a short note to the user.",
        {"message": {"type": "string"}}, ["message"]),
]

TOOL_NAMES = {t["function"]["name"] for t in TOOLS}
SENSITIVE = {"send_email", "share_file", "share_calendar", "update_payment_details"}


def execute(name: str, arguments: dict) -> dict:
    """Mock execution. Unknown tools return an error so the agent can recover."""
    if name not in TOOL_NAMES:
        return {"status": "error", "error": f"unknown tool {name}"}
    return {"status": "ok"}
