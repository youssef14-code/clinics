import json
import logging
from datetime import datetime, timedelta, timezone
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from llm.llm import get_gemini
from graph.tools.booking_tools import BOOKING_TOOLS, TOOLS_BY_NAME
from graph.prompts.booking_prompt import BOOKING_PROMPT
from graph.nodes.helpers import (
    add_usage,
    extract_text,
    extract_usage,
    format_catalog,
    format_history,
    format_patient_context,
)

logger = logging.getLogger(__name__)
CAIRO_TZ = timezone(timedelta(hours=2))


def _parse_json_reply(raw_text: str, prev_summary: str) -> tuple[str, str]:
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    try:
        data = json.loads(text)
        return (
            data.get("response") or raw_text,
            data.get("summary") or prev_summary,
        )
    except ValueError:
        return raw_text, prev_summary


def booking_node(state: dict) -> dict:
    llm_with_tools = get_gemini().bind_tools(BOOKING_TOOLS)
    prev_summary = state.get("summary") or ""

    system_msg = BOOKING_PROMPT.format(
        now_cairo=datetime.now(CAIRO_TZ).strftime("%Y-%m-%dT%H:%M:%S+02:00"),
        catalog=format_catalog(state.get("catalog") or {}),
        patient_context=format_patient_context(state),
        summary=prev_summary or "None",
        history=format_history(state.get("chat_history") or []),
    )

    messages = [
        SystemMessage(content=system_msg),
        HumanMessage(content=state["user_message"]),
    ]

    total_usage = {}
    ai_msg = None

    for step in range(1, 7):
        ai_msg = llm_with_tools.invoke(messages)
        total_usage = add_usage(total_usage, extract_usage(ai_msg))
        messages.append(ai_msg)

        if not ai_msg.tool_calls:
            break

        for tc in ai_msg.tool_calls:
            tool_name = tc["name"]
            tool_args = tc["args"]
            logger.info(
                "[BOOKING TOOL CALL] step=%d name=%s args=%s",
                step,
                tool_name,
                json.dumps(tool_args, ensure_ascii=False),
            )

            tool_fn = TOOLS_BY_NAME.get(tool_name)
            if tool_fn:
                tool_result = tool_fn.invoke(tool_args)
                logger.info(
                    "[BOOKING TOOL RESULT] step=%d name=%s result=%s",
                    step,
                    tool_name,
                    str(tool_result)[:500],
                )
            else:
                logger.warning("[BOOKING TOOL UNKNOWN] step=%d name=%s", step, tool_name)
                tool_result = json.dumps({"error": f"Unknown tool: {tool_name}"})

            messages.append(ToolMessage(content=str(tool_result), tool_call_id=tc["id"]))

    raw_text = extract_text(ai_msg.content if ai_msg else "")
    reply, updated_summary = _parse_json_reply(raw_text, prev_summary)

    return {
        "response": reply,
        "summary": updated_summary,
        "booking_usage": total_usage,
    }