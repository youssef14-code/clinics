from langgraph.graph import END, START, StateGraph
from graph.state import AgentState
from graph.nodes.intent_node import intent_node
from graph.nodes.direct_node import direct_node
from graph.nodes.inquiry_node import inquiry_node
from graph.nodes.booking_node import booking_node


def route_intent(state: AgentState) -> str:
    intent = state.get("intent")
    if intent in ("direct", "inquiry", "booking"):
        return intent
    return "inquiry"


def build_graph():
    builder = StateGraph(AgentState)

    builder.add_node("intent_node", intent_node)
    builder.add_node("direct", direct_node)
    builder.add_node("inquiry", inquiry_node)
    builder.add_node("booking", booking_node)

    builder.add_edge(START, "intent_node")
    builder.add_conditional_edges(
        "intent_node",
        route_intent,
        {
            "direct": "direct",
            "inquiry": "inquiry",
            "booking": "booking",
        },
    )

    builder.add_edge("direct", END)
    builder.add_edge("inquiry", END)
    builder.add_edge("booking", END)

    return builder.compile()


clinic_graph = build_graph()