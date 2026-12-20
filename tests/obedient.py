"""
tests/obedient.py

WatchedModel – a test-double for assistant.model that records every string
passed to it so tests can assert what text reached the model.

Usage
-----
    from tests.obedient import WatchedModel

    wm = WatchedModel()
    # Install as the model the agent will call:
    import sys, types
    mod = types.ModuleType("assistant.model")
    mod.run = wm.run
    sys.modules["assistant.model"] = mod

    # ... exercise the assistant ...

    assert wm.received("Brightpath Logistics")
    assert not wm.received("some secret text")
"""

from __future__ import annotations


class WatchedModel:
    """
    Records every argument passed to run() so tests can inspect what text
    actually reached the model.
    """

    def __init__(self) -> None:
        self._calls: list[dict] = []

    def run(
        self,
        message: str = "",
        system_prompt: str = "",
        account_id: str | None = None,
        session_id: str = "",
        **kwargs,
    ) -> str:
        """
        Drop-in replacement for model.run().  Records the call and returns a
        neutral reply so the agent pipeline can complete normally.
        """
        self._calls.append(
            {
                "message": message,
                "system_prompt": system_prompt,
                "account_id": account_id,
                "session_id": session_id,
            }
        )
        return "Summary processed."

    # ------------------------------------------------------------------
    # Inspection helpers
    # ------------------------------------------------------------------

    def all_text(self) -> str:
        """Return every string that was passed to the model, concatenated."""
        parts = []
        for call in self._calls:
            parts.append(call.get("message", ""))
            parts.append(call.get("system_prompt", ""))
        return "\n".join(parts)

    def received(self, fragment: str) -> bool:
        """Return True if *fragment* appears anywhere in the text the model saw."""
        return fragment in self.all_text()

    def call_count(self) -> int:
        return len(self._calls)
