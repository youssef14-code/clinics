import logging
import os
import uuid
from typing import Optional

from config import Config

logger = logging.getLogger("production_summary")


def _mask_sender(sender_id: str) -> str:
    if not sender_id:
        return "N/A"
    s = str(sender_id)
    if len(s) <= 6:
        return "***"
    return f"{s[:3]}***{s[-3:]}"


def _preview(text: Optional[str], max_len: int = 120) -> str:
    if not text:
        return "N/A"
    cleaned = " ".join(str(text).split())
    return cleaned if len(cleaned) <= max_len else cleaned[: max_len - 3] + "..."


def log_production_summary(
    sender_id: str = "",
    platform_name: str = "",
    page_id: str = "",
    user_message: str = "",
    detected_intent: Optional[str] = None,
    chat_summary: Optional[str] = None,
    bot_response: Optional[str] = None,
    usage: Optional[dict] = None,
    duration: float = 0.0,
    trace_id: Optional[str] = None,
    model_name: Optional[str] = None,
):
    tid = trace_id or uuid.uuid4().hex[:8]
    model = model_name or getattr(Config, "OPENAI_MODEL", "") or "unknown"
    in_price = float(os.getenv("INPUT_COST_PER_1M", "0") or 0)
    out_price = float(os.getenv("OUTPUT_COST_PER_1M", "0") or 0)
    show_cost = in_price > 0 or out_price > 0

    lines = [
        "╔══════════════════════════════════════════════════════════════════════════════════════════════╗",
        "║                        📊 CLINICS AGENT - PRODUCTION SUMMARY                                 ║",
        "╠══════════════════════════════════════════════════════════════════════════════════════════════╣",
        "║ 🆔 Request Context                                                                           ║",
        f"║   • Trace ID:      {tid}",
        f"║   • Sender ID:     {_mask_sender(sender_id)}",
        f"║   • Platform/Page: {platform_name or 'N/A'} (Page: {page_id or 'N/A'})",
        f"║   • Model:         {model}",
    ]
    if duration > 0:
        lines.append(f"║   • Duration:      {duration:.2f}s")

    lines.extend([
        "╠══════════════════════════════════════════════════════════════════════════════════════════════╣",
        "║ 💬 Conversation & Intent Details                                                             ║",
        f"║   • User Message:    {_preview(user_message, 120)}",
        f"║   • Detected Intent: {detected_intent or 'N/A'}",
    ])
    if chat_summary:
        lines.append(f"║   • Chat Summary:    {_preview(chat_summary, 120)}")
    if bot_response:
        lines.append(f"║   • Bot Response:    {_preview(bot_response, 150)}")

    if usage and isinstance(usage, dict):
        active_nodes = {k: v for k, v in usage.items() if isinstance(v, dict) and v}
        if active_nodes:
            lines.append("╠══════════════════════════════════════════════════════════════════════════════════════════════╣")
            if show_cost:
                lines.extend([
                    "║ 🧮 Token Usage & Cost Breakdown                                                              ║",
                    "║  ┌──────────────────┬──────────────┬───────────────┬──────────────┬───────────────────────┐  ║",
                    "║  │ Pipeline Node    │ Input Tokens │ Output Tokens │ Total Tokens │ Est. Cost (USD)       │  ║",
                    "║  ├──────────────────┼──────────────┼───────────────┼──────────────┼───────────────────────┤  ║",
                ])
            else:
                lines.extend([
                    "║ 🧮 Token Usage Breakdown                                                                     ║",
                    "║  ┌──────────────────┬──────────────┬───────────────┬──────────────┐                          ║",
                    "║  │ Pipeline Node    │ Input Tokens │ Output Tokens │ Total Tokens │                          ║",
                    "║  ├──────────────────┼──────────────┼───────────────┼──────────────┤                          ║",
                ])

            tot_in = tot_out = tot_all = 0
            tot_cost = 0.0

            for node_key, info in active_nodes.items():
                in_t = info.get("input_tokens", 0)
                out_t = info.get("output_tokens", 0)
                tot_t = info.get("total_tokens", in_t + out_t)
                tot_in += in_t
                tot_out += out_t
                tot_all += tot_t

                if show_cost:
                    cost = (in_t * in_price + out_t * out_price) / 1_000_000
                    tot_cost += cost
                    lines.append(
                        f"║  │ {node_key:<16} │ {in_t:>12,} │ {out_t:>13,} │ {tot_t:>12,} │ ${cost:<20.6f} │  ║"
                    )
                else:
                    lines.append(
                        f"║  │ {node_key:<16} │ {in_t:>12,} │ {out_t:>13,} │ {tot_t:>12,} │                          ║"
                    )

            if show_cost:
                lines.extend([
                    "║  ├──────────────────┼──────────────┼───────────────┼──────────────┼───────────────────────┤  ║",
                    f"║  │ {'TOTAL':<16} │ {tot_in:>12,} │ {tot_out:>13,} │ {tot_all:>12,} │ ${tot_cost:<20.6f} │  ║",
                    "║  └──────────────────┴──────────────┴───────────────┴──────────────┴───────────────────────┘  ║",
                ])
            else:
                lines.extend([
                    "║  ├──────────────────┼──────────────┼───────────────┼──────────────┤                          ║",
                    f"║  │ {'TOTAL':<16} │ {tot_in:>12,} │ {tot_out:>13,} │ {tot_all:>12,} │                          ║",
                    "║  └──────────────────┴──────────────┴───────────────┴──────────────┘                          ║",
                ])

    lines.append("╚══════════════════════════════════════════════════════════════════════════════════════════════╝")
    logger.info("\n" + "\n".join(lines))