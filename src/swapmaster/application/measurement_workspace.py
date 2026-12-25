"""Qt-independent project measurement workflow and readiness presentation."""
# ruff: noqa: I001

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime

from swapmaster.application.measurement_service import MeasurementService
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.measurement import (
    EngineeringDatum,
    MeasurementHistory,
    MeasurementUnit,
)
from swapmaster.domain.project import SwapProject


_EVIDENCE_LABELS = {
    "Medido": EvidenceLevel.CONFIRMED,
    "Documentado": EvidenceLevel.DOCUMENTED,
    "Estimado": EvidenceLevel.ESTIMATED,
    "Desconhecido": EvidenceLevel.UNKNOWN,
}
_UNIT_LABELS = {unit.value: unit for unit in MeasurementUnit}


@dataclass(frozen=True, slots=True)
class MeasurementListItem:
    """Human-readable projection of the latest value and its revision count."""

    field_path: str
    description: str
    value_label: str
    unit: str
    evidence_label: str
    revisions: int


@dataclass(frozen=True, slots=True)
class MissingItem:
    """One explicit gap in the current project data."""

    category: str
    description: str


def _clean(value: str) -> str:
    return value.strip()


def _parse_number(raw: str, label: str, *, allow_zero: bool = True) -> float | None:
    value_text = _clean(raw)
    if not value_text:
        return None
    try:
        value = float(value_text.replace(",", "."))
    except ValueError as error:
        raise ValueError(f"O campo «{label}» tem de conter um número válido.") from error
    if not math.isfinite(value) or (value < 0 if allow_zero else value <= 0):
        qualifier = "não negativo" if allow_zero else "superior a zero"
        raise ValueError(f"O campo «{label}» tem de ser um número {qualifier}.")
    return value


def _slug(description: str) -> str:
    normalized = unicodedata.normalize("NFKD", description)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")
    if not slug:
        raise ValueError("A descrição da medição tem de conter letras ou números.")
    return slug[:64]


class ProjectMeasurementWorkspace:
    """Coordinates append-only measurements and project links without Qt or SQL."""

    def __init__(
        self, projects: ProjectWorkspace, measurements: MeasurementService
    ) -> None:
        self._projects = projects
        self._measurements = measurements

    def _project(self) -> SwapProject:
        project = self._projects.current_project
        if project is None:
            raise ValueError("Abra primeiro um projeto.")
        return project

    def record_measurement(
        self,
        *,
        description: str,
        value: str,
        unit: str,
        uncertainty: str = "",
        evidence: str,
        source_or_method: str = "",
        notes: str = "",
    ) -> MeasurementHistory:
        """Append a new revision and link its generated path to the open project."""
        project = self._project()
        clean_description = _clean(description)
        if not clean_description:
            raise ValueError("Indique o que foi medido, em linguagem simples.")
        if unit not in _UNIT_LABELS:
            raise ValueError("Selecione uma unidade válida.")
        if evidence not in _EVIDENCE_LABELS:
            raise ValueError("Selecione uma origem válida.")
        level = _EVIDENCE_LABELS[evidence]
        detail = _clean(source_or_method)
        clean_notes = _clean(notes) or None

        if level is EvidenceLevel.UNKNOWN:
            if _clean(value) or _clean(uncertainty) or detail:
                raise ValueError(
                    "Uma medição desconhecida não pode indicar valor, incerteza, fonte ou método."
                )
            numeric_value = None
            numeric_uncertainty = None
            evidence_record = Evidence(level=level, notes=clean_notes)
        else:
            numeric_value = _parse_number(value, "valor")
            if numeric_value is None:
                raise ValueError("Indique um valor para esta medição.")
            numeric_uncertainty = _parse_number(uncertainty, "incerteza")
            if level is EvidenceLevel.CONFIRMED:
                if not detail:
                    raise ValueError("Indique a fonte ou o método da medição.")
                evidence_record = Evidence(
                    level=level, method=detail, notes=clean_notes
                )
            else:
                evidence_record = Evidence(
                    level=level, source=detail or None, notes=clean_notes
                )

        path = f"project.{project.identifier}.measurements.{_slug(clean_description)}"
        history = self._measurements.get_history(path)
        if history is not None and history.current.unit is not _UNIT_LABELS[unit]:
            raise ValueError(
                "A unidade desta medição não pode ser alterada; registe outra medição "
                "com uma descrição distinta."
            )
        revision = history.current.revision + 1 if history is not None else 1
        if path not in project.measurement_field_paths:
            self._projects.link_measurement_field_path(path)
            self._projects.save_current()

        datum = EngineeringDatum(
            field_path=path,
            value=numeric_value,
            unit=_UNIT_LABELS[unit],
            evidence=evidence_record,
            uncertainty=numeric_uncertainty,
            revision=revision,
            recorded_at=datetime.now(UTC),
        )
        return self._measurements.record(datum)

    def list_measurements(self) -> tuple[MeasurementListItem, ...]:
        """List only measurement paths linked to the open project."""
        project = self._project()
        items: list[MeasurementListItem] = []
        for path in project.measurement_field_paths:
            history = self._measurements.get_history(path)
            if history is None:
                continue
            current = history.current
            value_label = "Desconhecido" if current.value is None else (
                f"{current.value:g}".replace(".", ",")
            )
            labels = {
                EvidenceLevel.CONFIRMED: "Medido",
                EvidenceLevel.DOCUMENTED: "Documentado",
                EvidenceLevel.ESTIMATED: "Estimado",
                EvidenceLevel.UNKNOWN: "Desconhecido",
            }
            items.append(
                MeasurementListItem(
                    field_path=path,
                    description=path.rsplit(".", 1)[-1].replace("_", " "),
                    value_label=value_label,
                    unit=current.unit.value,
                    evidence_label=labels[current.evidence.level],
                    revisions=len(history.revisions),
                )
            )
        return tuple(items)

    def get_history(self, field_path: str) -> MeasurementHistory:
        """Return full history only for a path associated with the open project."""
        project = self._project()
        if field_path not in project.measurement_field_paths:
            raise ValueError("Esta medição não está associada ao projeto aberto.")
        history = self._measurements.get_history(field_path)
        if history is None:
            raise ValueError("Ainda não existe histórico para esta medição.")
        return history

    def missing_items(self) -> tuple[MissingItem, ...]:
        """Describe absent records, unknown provenance and linked-but-unrecorded fields."""
        project = self._project()
        missing: list[MissingItem] = []
        records = (
            ("Veículo", project.vehicle),
            ("Motor", project.power_unit),
            ("Caixa", project.transmission),
        )
        for label, record in records:
            if record is None:
                missing.append(MissingItem("Registo", f"{label}: registo em falta."))
            elif record.evidence.level is EvidenceLevel.UNKNOWN:
                missing.append(
                    MissingItem("Origem", f"{label}: origem da informação desconhecida.")
                )

        for path in project.measurement_field_paths:
            history = self._measurements.get_history(path)
            if history is None:
                missing.append(
                    MissingItem(
                        "Medição",
                        f"Medição «{path.rsplit('.', 1)[-1].replace('_', ' ')}»: "
                        "ainda não registada.",
                    )
                )
                continue
            if history.current.value is None:
                missing.append(
                    MissingItem(
                        "Medição",
                        f"Medição «{path.rsplit('.', 1)[-1].replace('_', ' ')}»: "
                        "valor desconhecido.",
                    )
                )
            if history.current.evidence.level is EvidenceLevel.UNKNOWN:
                missing.append(
                    MissingItem(
                        "Origem",
                        f"Medição «{path.rsplit('.', 1)[-1].replace('_', ' ')}»: "
                        "origem desconhecida.",
                    )
                )
        if not project.measurement_field_paths:
            missing.append(
                MissingItem(
                    "Medição",
                    "Ainda não existem medições associadas. O projeto não define uma lista "
                    "de medições obrigatórias; não são presumidas dimensões nem interfaces.",
                )
            )
        return tuple(missing)
