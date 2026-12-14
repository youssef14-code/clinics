# schemas/prepare_result.py
from dataclasses import dataclass
from typing import Optional


@dataclass
class PrepareResult:
    mode: str  # "agent_text" | "immediate"
    text: Optional[str] = None