"""`LLMProvider` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class LLMProvider(Protocol):
    """The language model used by the LLM layer (CVA-SPEC §14, ADR-0009).

    No methods yet: they are added by the first change that uses this port.
    """
