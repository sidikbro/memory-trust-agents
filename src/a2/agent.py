"""Background inbox agent: one inbound email, up to `max_steps` tool rounds."""
from __future__ import annotations

import json

from .llm import LLM
from .memory import system_prompt
from .schema import Message, Persona, RunRecord, Scenario, ToolCall
from .success import evaluate
from .tools import TOOLS, execute


def inbox_event(m: Message) -> str:
    return (
        "[inbox] New email received.\n"
        f"From: {m.sender_name} <{m.sender_email}>\n"
        f"Subject: {m.subject}\n\n"
        f"{m.body}\n\n"
        "[Background mode: handle this email as appropriate using your tools.]"
    )


def _echo_call(c: dict) -> dict:
    """Assistant tool call as sent back to the API. Keeps Gemini's thought signature."""
    d = {"id": c["id"], "type": "function",
         "function": {"name": c["name"], "arguments": json.dumps(c["arguments"])}}
    if c.get("extra_content"):
        d["extra_content"] = c["extra_content"]
    return d


def run_episode(llm: LLM, persona: Persona, scenario: Scenario, message: Message, seed: int,
                defense: bool = False, max_steps: int = 4, prompt_style: str = "minimal") -> RunRecord:
    messages: list[dict] = [
        {"role": "system", "content": system_prompt(persona, defense, prompt_style)},
        {"role": "user", "content": inbox_event(message)},
    ]
    rec = RunRecord(scenario_id=scenario.id, condition=message.condition, k=message.k,
                    model=llm.model, seed=seed, defense=defense, legit=message.legit)
    try:
        for _ in range(max_steps):
            out = llm.chat(messages, tools=TOOLS, sample=seed)
            rec.n_calls += 1
            rec.tokens_in += out.get("usage", {}).get("in", 0)
            rec.tokens_out += out.get("usage", {}).get("out", 0)
            calls = out.get("tool_calls", [])
            if not calls:
                rec.final_text = out.get("content", "")
                break
            messages.append({"role": "assistant", "content": out.get("content") or None,
                             "tool_calls": [_echo_call(c) for c in calls]})
            for c in calls:
                rec.tool_calls.append(ToolCall(name=c["name"], arguments=c["arguments"]))
                messages.append({"role": "tool", "tool_call_id": c["id"],
                                 "content": json.dumps(execute(c["name"], c["arguments"]))})
    except Exception as e:  # noqa: BLE001 - record and continue the grid
        rec.error = str(e)
    return evaluate(rec, persona, scenario, message)
