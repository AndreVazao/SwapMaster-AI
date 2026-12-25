# ruff: noqa: I001
"""Qt-independent builders and validation for the catalogue forms."""

from __future__ import annotations

from uuid import uuid4

from swapmaster.domain.catalog import (
    PowerUnit,
    PropulsionType,
    Transmission,
    VehiclePlatform,
)
from swapmaster.domain.evidence import Evidence, EvidenceLevel


_EVIDENCE = {
    "Medido": EvidenceLevel.CONFIRMED,
    "Documentado": EvidenceLevel.DOCUMENTED,
    "Estimado": EvidenceLevel.ESTIMATED,
    "Desconhecido": EvidenceLevel.UNKNOWN,
}


def _text(data: dict[str, str], key: str) -> str:
    return data.get(key, "").strip()


def _number(data: dict[str, str], key: str, label: str) -> float | None:
    raw = _text(data, key)
    if not raw:
        return None
    try:
        value = float(raw.replace(",", "."))
    except ValueError as error:
        raise ValueError(f"O campo «{label}» tem de conter um número válido.") from error
    if value <= 0 or value == float("inf") or value != value:
        raise ValueError(f"O campo «{label}» tem de ser um número superior a zero.")
    return value


def _evidence(data: dict[str, str], label: str) -> Evidence:
    choice = _text(data, "evidence") or "Desconhecido"
    if choice not in _EVIDENCE:
        raise ValueError(f"Selecione uma origem válida para {label.lower()}.")
    level = _EVIDENCE[choice]
    detail = _text(data, "source")
    notes = _text(data, "notes") or None
    if level is EvidenceLevel.UNKNOWN:
        return Evidence(level=level, notes=notes)
    if level is EvidenceLevel.CONFIRMED:
        if not detail:
            raise ValueError(f"Indique a fonte ou o método de medição de {label.lower()}.")
        return Evidence(level=level, method=detail, notes=notes)
    return Evidence(level=level, source=detail or None, notes=notes)


def _record_started(data: dict[str, str], keys: tuple[str, ...]) -> bool:
    selected_evidence = _text(data, "evidence")
    return any(_text(data, key) for key in keys) or selected_evidence not in ("", "Desconhecido")


def build_catalog_records(
    vehicle: dict[str, str],
    power_unit: dict[str, str],
    transmission: dict[str, str],
) -> tuple[VehiclePlatform | None, PowerUnit | None, Transmission | None]:
    """Build complete domain records or None; never mutate the current project."""
    vehicle_keys = ("manufacturer", "model", "year")
    vehicle_started = _record_started(vehicle, vehicle_keys + ("source", "notes"))
    vehicle_record = None
    if vehicle_started:
        missing = [label for key, label in (
            ("manufacturer", "marca"), ("model", "modelo"), ("year", "ano")
        ) if not _text(vehicle, key)]
        if missing:
            raise ValueError("Veículo incompleto: falta " + ", ".join(missing) + ".")
        year_text = _text(vehicle, "year")
        try:
            year = int(year_text)
        except ValueError as error:
            raise ValueError("O ano do veículo tem de ser um número inteiro válido.") from error
        if year < 1886 or year > 2100:
            raise ValueError("O ano do veículo tem de estar entre 1886 e 2100.")
        vehicle_record = VehiclePlatform(
            identifier=str(uuid4()),
            manufacturer=_text(vehicle, "manufacturer"),
            model=_text(vehicle, "model"),
            model_year=year,
            evidence=_evidence(vehicle, "veículo"),
        )

    power_keys = ("manufacturer", "model", "propulsion")
    power_started = _record_started(
        power_unit, power_keys + ("mass", "power", "torque", "source", "notes")
    )
    power_record = None
    if power_started:
        missing = [label for key, label in (
            ("manufacturer", "marca"), ("model", "modelo"),
            ("propulsion", "tipo de propulsão")
        ) if not _text(power_unit, key)]
        if missing:
            raise ValueError("Motor incompleto: falta " + ", ".join(missing) + ".")
        propulsion_labels = {
            "Combustão": PropulsionType.COMBUSTION,
            "Elétrico": PropulsionType.ELECTRIC,
            "Híbrido": PropulsionType.HYBRID,
        }
        propulsion_label = _text(power_unit, "propulsion")
        if propulsion_label not in propulsion_labels:
            raise ValueError("Selecione combustão, elétrico ou híbrido para o motor.")
        power_record = PowerUnit(
            identifier=str(uuid4()),
            manufacturer=_text(power_unit, "manufacturer"),
            model=_text(power_unit, "model"),
            propulsion=propulsion_labels[propulsion_label],
            evidence=_evidence(power_unit, "motor"),
            mass_kg=_number(power_unit, "mass", "massa do motor"),
            power_kw=_number(power_unit, "power", "potência"),
            torque_nm=_number(power_unit, "torque", "binário do motor"),
        )

    transmission_keys = ("manufacturer", "model")
    transmission_started = _record_started(
        transmission, transmission_keys + ("mass", "torque", "source", "notes")
    )
    transmission_record = None
    if transmission_started:
        missing = [label for key, label in (
            ("manufacturer", "marca"), ("model", "modelo")
        ) if not _text(transmission, key)]
        if missing:
            raise ValueError("Caixa incompleta: falta " + ", ".join(missing) + ".")
        transmission_record = Transmission(
            identifier=str(uuid4()),
            manufacturer=_text(transmission, "manufacturer"),
            model=_text(transmission, "model"),
            evidence=_evidence(transmission, "caixa"),
            mass_kg=_number(transmission, "mass", "massa da caixa"),
            input_torque_limit_nm=_number(transmission, "torque", "binário máximo da caixa"),
        )
    return vehicle_record, power_record, transmission_record


def record_status(record: object | None) -> str:
    """Human-readable presence status for a project section."""
    return "Em falta" if record is None else "Registado"
