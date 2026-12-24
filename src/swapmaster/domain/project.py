"""Domain model for a locally persisted engine-swap project."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

from swapmaster.domain.catalog import PowerUnit, Transmission, VehiclePlatform


@dataclass(frozen=True, slots=True)
class SwapProject:
    """A work-in-progress swap project; vehicle and powertrain records may be absent."""

    name: str
    vehicle: VehiclePlatform | None = None
    power_unit: PowerUnit | None = None
    transmission: Transmission | None = None
    notes: str = ""
    measurement_field_paths: tuple[str, ...] = ()
    identifier: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Project name cannot be empty.")
        if not self.identifier.strip():
            raise ValueError("Project identifier cannot be empty.")
        if not isinstance(self.notes, str):
            raise ValueError("Project notes must be text.")
        for label, value in (("created_at", self.created_at), ("updated_at", self.updated_at)):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"{label} must be timezone-aware.")
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at.")
        if any(not path.strip() for path in self.measurement_field_paths):
            raise ValueError("Measurement field paths cannot be empty.")
        if len(self.measurement_field_paths) != len(set(self.measurement_field_paths)):
            raise ValueError("Measurement field paths must be unique.")
