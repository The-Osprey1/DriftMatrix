"""When a sender may animate its icon, shared by every sender that decides alone."""
from __future__ import annotations

from dataclasses import dataclass


# A page the panel refuses is evidence that animation is too heavy for it right
# now. A dropped packet is not. A refusal holds static icons for this long,
# doubling each time, and then one animated probe decides whether to stay.
STATIC_HOLD_SECONDS = 300
STATIC_HOLD_MAX_SECONDS = 3_600
# A page the panel accepts is not yet proof it can render one. The 200 only
# means the page was stored; the GIF is decoded later, when the app next comes
# up in rotation, so an accept-then-reboot cycle answers 200 and then falls
# over. Keep the backoff at its current rung until the panel has stayed up long
# enough for such a reboot to have shown up in a health probe.
ANIMATION_PROBATION_SECONDS = 180


@dataclass
class AnimationGuard:
    """Decide whether icons animate, and recover once the panel proves they can.

    v1 latched static icons after five consecutive sync failures and never
    unlatched. Five failures is twenty-five seconds of unreachable panel, which
    on this LAN is an ordinary WiFi dropout and says nothing about whether the
    panel can render a GIF -- so a routine blip permanently downgraded the art
    until the PC was restarted, and nothing ever reported that it had.

    Only the panel answering with an error is evidence against animation, and so
    is a reboot right after an animated push landed. Either holds static icons
    at once. A transport failure holds nothing. The hold then expires into a
    single animated probe: if the panel takes it the guard clears, and if it
    refuses again the wait doubles, up to the cap.
    """

    hold_seconds: float = STATIC_HOLD_SECONDS
    max_hold_seconds: float = STATIC_HOLD_MAX_SECONDS
    probation_seconds: float = ANIMATION_PROBATION_SECONDS
    held_until: float | None = None
    probation_until: float | None = None
    wait_seconds: float = 0.0
    probing: bool = False

    @property
    def holding(self) -> bool:
        return self.held_until is not None

    def animate(self, now: float) -> bool:
        """Whether the next push may animate, recording probes so success clears."""
        self.probing = self.held_until is not None and now >= self.held_until
        return self.held_until is None or self.probing

    def refused(self, now: float) -> None:
        """The panel answered and would not take the page, or it rebooted."""
        self.wait_seconds = (
            self.hold_seconds
            if self.wait_seconds <= 0
            else min(self.wait_seconds * 2, self.max_hold_seconds)
        )
        self.held_until = now + self.wait_seconds
        self.probation_until = None
        self.probing = False

    def unreachable(self) -> None:
        """The panel never answered. That is the LAN's problem, not the GIF's."""

    def succeeded(self, now: float) -> None:
        """An animated page landed. Resume animation, but keep the backoff.

        Clearing the ladder here was wrong: the panel stores a page and decodes
        its GIF later, so a probe that is accepted and then brings the panel
        down still reports 200 first. Zeroing on that 200 restarted the wait at
        its shortest rung every time, which would have rebooted the panel every
        few minutes forever instead of backing off toward the cap.
        """
        if not self.probing:
            return
        self.probing = False
        self.held_until = None
        self.probation_until = now + self.probation_seconds

    def settle(self, now: float) -> None:
        """The panel carried the animation through probation; the trouble is over."""
        if self.probation_until is not None and now >= self.probation_until:
            self.probation_until = None
            self.wait_seconds = 0.0
