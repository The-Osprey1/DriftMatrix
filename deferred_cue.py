"""One short-lived request to bring an already published page to the front."""

from collections.abc import Callable

from panel_client import PanelClient


MAX_AGE_SECONDS = 30.0


class DeferredCue:
    """Keep only the newest transition and retry only explicit cooldowns."""

    def __init__(self, monotonic: Callable[[], float]):
        self._clock = monotonic
        self._ready_at = self._deadline = 0.0

    def start(self, visible_for: float | None = None) -> None:
        window = MAX_AGE_SECONDS if visible_for is None else min(MAX_AGE_SECONDS, visible_for)
        self._ready_at = self._clock()
        self._deadline = self._ready_at + window

    def cancel(self) -> None:
        self._ready_at = self._deadline

    @property
    def pending(self) -> bool:
        return self._ready_at < self._deadline and self._clock() < self._deadline

    @property
    def ready(self) -> bool:
        return self._ready_at <= self._clock() < self._deadline

    def activate(self, panel: PanelClient, name: str, **options) -> bool:
        if not self.ready:
            return False
        # A timeout can mean the request arrived. Only an explicit cooldown
        # proves it was not sent and that another attempt is appropriate.
        self.cancel()
        outcome = panel.activate_app(name, **options)
        if not outcome.sent and outcome.reason == "cooldown":
            self._ready_at = self._clock() + outcome.retry_after_seconds
        return outcome.sent
