"""Coordinate model requests and validated SQL tool calls."""
from dataclasses import dataclass
import json
import time

import pandas as pd

from src.agent_scope import NO_EVIDENCE, OUT_OF_SCOPE, is_explicitly_out_of_scope
from src.agent_contract import SQL_TOOL, build_agent_messages, run_sql_tool
from src.providers import ProviderError
from src.verification import verify_numeric_claims


@dataclass
class AgentResult:
    answer: str
    evidence: list[dict]
    usage: dict[str, int]
    elapsed_ms: float
    sql_attempts: int = 0
    sql_failures: int = 0
    usage_complete: bool = False
    verification: dict | None = None
    scope_status: str = "analyzed"


def run_agent(data: pd.DataFrame, question: str, client, *, max_tool_rounds: int = 3, table_name="sales", descriptions=None, context=None) -> AgentResult:
    """Run a bounded tool-calling conversation with a chat client."""
    if not 1 <= max_tool_rounds <= 5:
        raise ValueError("max_tool_rounds must be between 1 and 5")
    messages = build_agent_messages(data, question, table_name=table_name, descriptions=descriptions, context=context)
    if is_explicitly_out_of_scope(question):
        return AgentResult(OUT_OF_SCOPE, [], {"prompt_tokens": 0, "completion_tokens": 0},
                           0, usage_complete=True, scope_status="out_of_scope")
    tools = [{"type": "function", "function": SQL_TOOL}]
    evidence = []
    sql_attempts = sql_failures = 0
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    usage_complete = True
    start = time.monotonic()

    for turn in range(max_tool_rounds + 1):
        response = client.complete(messages, tools if turn < max_tool_rounds else None)
        if not isinstance(response, dict):
            raise ProviderError("Unexpected provider response")
        reported_usage = response.get("usage") or {}
        if not isinstance(reported_usage, dict):
            reported_usage = {}
        for key in usage:
            value = reported_usage.get(key)
            if isinstance(value, int) and value >= 0:
                usage[key] += value
            else:
                usage_complete = False
        try:
            choice = response["choices"][0]
            message = choice["message"]
            if not isinstance(message, dict):
                raise TypeError("message")
            if choice.get("finish_reason") == "length":
                raise ProviderError("Model response was truncated")
            calls = message.get("tool_calls") or []
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("Unexpected provider response") from exc

        if not calls:
            answer = message.get("content")
            if not isinstance(answer, str) or not answer.strip():
                raise ProviderError("Model returned no answer or tool call")
            status = "analyzed" if evidence else "unverified"
            if not evidence:
                answer = NO_EVIDENCE
            return AgentResult(answer, evidence, usage, round((time.monotonic() - start) * 1000, 2),
                               sql_attempts, sql_failures, usage_complete,
                               verify_numeric_claims(answer, evidence), status)

        if turn == max_tool_rounds or not isinstance(calls, list) or len(calls) > 4:
            raise ProviderError("Model exceeded the tool-call limit")
        # Preserve provider metadata on tool calls for conversation replay.
        assistant = {"role": "assistant", "content": message.get("content"), "tool_calls": calls}
        if message.get("reasoning_content"):
            assistant["reasoning_content"] = message["reasoning_content"]
        messages.append(assistant)
        for call in calls:
            try:
                call_id = call["id"]
                function = call["function"]
                name, arguments = function["name"], function["arguments"]
                if not isinstance(call_id, str) or not call_id:
                    raise KeyError("id")
            except (KeyError, TypeError) as exc:
                raise ProviderError("Malformed tool call") from exc
            if name == "run_sql":
                sql_attempts += 1
            try:
                result = run_sql_tool(data, name, arguments, table_name=table_name)
                evidence.append(result)
                payload = result
            except ValueError as exc:
                if name == "run_sql":
                    sql_failures += 1
                payload = {"error": str(exc)}
            messages.append({
                "role": "tool", "tool_call_id": call_id,
                "content": json.dumps(payload, ensure_ascii=False, default=str),
            })

    raise ProviderError("Model exceeded the tool-call limit")
