from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class AppConfig:
    title: str
    dataset: str
    instructions: str
    draft: Callable[[str, list[dict]], str]
