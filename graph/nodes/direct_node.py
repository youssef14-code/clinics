from langchain_core.messages import HumanMessage, SystemMessage
from llm.llm import get_gemini
from graph.prompts.direct_prompt import DIRECT_PROMPT
from graph.schemas.outputs import NodeOutput
from graph.nodes.helpers import extract_usage, format_history, format_patient_context


def direct_node(state: dict) -> dict:
    llm = get_gemini().with_structured_output(NodeOutput, include_raw=True)

    system_msg = DIRECT_PROMPT.format(
        patient_context=format_patient_context(state),
        summary=state.get("summary") or "None",
        history=format_history(state.get("chat_history") or []),
    )

    result = llm.invoke([
        SystemMessage(content=system_msg),
        HumanMessage(content=state["user_message"]),
    ])

    parsed: NodeOutput = result["parsed"]
    return {
        "response": parsed.response,
        "summary": parsed.summary,
        "direct_usage": extract_usage(result.get("raw")),
    }