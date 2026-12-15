from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class ControllerConfig:
    prediction_seconds: float = 0.050
    max_prediction_seconds: float = 0.075
    deadband_fraction_of_control: float = 0.050
    min_deadband: float = 0.0020
    max_deadband: float = 0.014
    switch_interval_seconds: float = 0.038
    lost_release_seconds: float = 0.38
    confidence_threshold: float = 0.42


class ReelSteeringController:
    """Bounded prediction + hysteresis for Fisch's hold-right / release-left input."""

    def __init__(self, config: ControllerConfig | None = None) -> None:
        self.config = config or ControllerConfig()
        self.last_fish_x: Optional[float] = None
        self.last_time: Optional[float] = None
        self.velocity = 0.0
        self.last_switch = 0.0
        self.last_valid = 0.0
        self.hold = False

    def reset(self) -> None:
        self.last_fish_x = None
        self.last_time = None
        self.velocity = 0.0
        self.last_switch = 0.0
        self.last_valid = 0.0
        self.hold = False

    def update(
        self,
        fish_x: float,
        control_left: float,
        control_right: float,
        confidence: float,
        now: float,
    ) -> Optional[bool]:
        if confidence < self.config.confidence_threshold:
            return None
        if not (0.0 <= fish_x <= 1.0):
            return None
        if not (0.0 <= control_left < control_right <= 1.0):
            return None

        if self.last_time is None:
            dt = 1.0 / 30.0
        else:
            dt = max(0.008, min(0.15, now - self.last_time))

        if self.last_fish_x is not None:
            raw_velocity = (fish_x - self.last_fish_x) / dt
            raw_velocity = max(-1.8, min(1.8, raw_velocity))
            # Slightly heavier smoothing suppresses one-frame detection spikes.
            self.velocity = 0.64 * self.velocity + 0.36 * raw_velocity

        self.last_fish_x = fish_x
        self.last_time = now
        self.last_valid = now

        lead = max(0.0, min(
            self.config.prediction_seconds,
            self.config.max_prediction_seconds,
        ))
        predicted = max(0.0, min(1.0, fish_x + self.velocity * lead))
        center = (control_left + control_right) / 2.0
        bar_width = max(0.003, control_right - control_left)
        deadband = max(
            self.config.min_deadband,
            min(
                self.config.max_deadband,
                bar_width * self.config.deadband_fraction_of_control,
            ),
        )

        error = predicted - center
        desired = self.hold
        if error > deadband:
            desired = True
        elif error < -deadband:
            desired = False

        if desired != self.hold:
            if now - self.last_switch >= self.config.switch_interval_seconds:
                self.hold = desired
                self.last_switch = now
                return self.hold
        return None

    def should_release_lost(self, now: float) -> bool:
        return self.last_valid > 0.0 and (
            now - self.last_valid >= self.config.lost_release_seconds
        )
