"""Portuguese, evidence-aware first assessment for an open swap project."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.domain.catalog import (
    InterfaceKind,
    MechanicalInterface,
    PowerUnit,
    Transmission,
    VehiclePlatform,
)
from swapmaster.domain.compatibility import (
    CompatibilityAssessment,
    CompatibilityStatus,
    CriterionStatus,
    assess_powertrain_candidate,
)
from swapmaster.domain.evidence import EvidenceLevel
from swapmaster.domain.project import SwapProject


class PreliminaryAssessmentStatus(StrEnum):
    INSUFFICIENT_DATA = "Dados insuficientes"
    ENGINEERING_REVIEW = "Precisa de revisão de engenharia"
    PRELIMINARY_CANDIDATE = "Candidato preliminar"


@dataclass(frozen=True, slots=True)
class PreliminaryAssessment:
    """User-facing assessment projection; never an engineering approval."""

    status: PreliminaryAssessmentStatus
    reasons: tuple[str, ...]
    measurement_count: int
    measurement_revisions: int


_EVIDENCE_LABELS = {
    EvidenceLevel.CONFIRMED: "Medido",
    EvidenceLevel.DOCUMENTED: "Documentado",
    EvidenceLevel.ESTIMATED: "Estimado",
    EvidenceLevel.UNKNOWN: "Desconhecido",
}


def _bellhousing(unit: PowerUnit | Transmission) -> MechanicalInterface | None:
    return next(
        (item for item in unit.interfaces if item.kind is InterfaceKind.BELLHOUSING),
        None,
    )


def _evidence_reason(label: str, level: EvidenceLevel) -> str | None:
    if level is EvidenceLevel.CONFIRMED:
        return None
    description = {
        EvidenceLevel.DOCUMENTED: "tem origem documentada, ainda sem confirmação independente",
        EvidenceLevel.ESTIMATED: "tem origem estimada e requer confirmação",
        EvidenceLevel.UNKNOWN: "tem origem desconhecida",
    }[level]
    return f"{label}: {description}."


def _criterion_reasons(assessment: CompatibilityAssessment) -> tuple[str, ...]:
    reasons: list[str] = []
    for criterion in assessment.criteria:
        if criterion.status is CriterionStatus.PASS:
            if criterion.name == "engine_bay_envelope":
                reasons.append(
                    "As dimensões declaradas do motor cabem no espaço declarado do veículo "
                    "para a folga considerada; isto não valida a instalação."
                )
            elif criterion.name == "bellhousing_interface":
                reasons.append(
                    "Os identificadores declarados da interface entre motor e caixa coincidem; "
                    "a geometria e a fixação continuam por validar."
                )
            elif criterion.name == "input_torque_limit":
                reasons.append(
                    "O binário declarado do motor não excede o limite declarado da caixa."
                )
            continue

        if criterion.name == "engine_bay_envelope":
            if criterion.status is CriterionStatus.FAIL:
                reasons.append(
                    "As dimensões declaradas do motor excedem pelo menos uma dimensão "
                    "do espaço declarado do veículo."
                )
            elif criterion.status is CriterionStatus.NOT_ASSESSED:
                reasons.append("A comparação das dimensões do compartimento não foi avaliada.")
            else:
                reasons.append(
                    "A comparação entre as dimensões do motor e o espaço do veículo "
                    "requer revisão."
                )
        elif criterion.name == "bellhousing_interface":
            if criterion.status is CriterionStatus.FAIL:
                reasons.append(
                    "Os identificadores declarados da interface entre motor e caixa são diferentes."
                )
            elif criterion.status is CriterionStatus.NOT_ASSESSED:
                reasons.append("A interface entre motor e caixa não foi avaliada.")
            else:
                reasons.append(
                    "Falta informação confirmada sobre a interface entre motor e caixa."
                )
        elif criterion.name == "input_torque_limit":
            if criterion.status is CriterionStatus.FAIL:
                reasons.append(
                    "O binário declarado do motor excede o limite declarado da caixa."
                )
            elif criterion.status is CriterionStatus.NOT_ASSESSED:
                reasons.append("A comparação dos valores de binário não foi avaliada.")
            else:
                reasons.append(
                    "Falta o binário do motor ou o limite de entrada da caixa."
                )
        elif criterion.name == "mounting_geometry":
            reasons.append(
                "A geometria dos pontos de fixação do motor ao veículo não foi avaliada."
            )
        elif criterion.name == "transmission_packaging":
            reasons.append(
                "Não existe uma avaliação da posição instalada da caixa nem do espaço "
                "disponível para o respetivo túnel."
            )
        else:
            reasons.append("Existe um critério de engenharia que requer revisão.")
    return tuple(reasons)


class ProjectPreliminaryAssessmentWorkspace:
    """Builds a deterministic, Qt-independent assessment from saved project data."""

    def __init__(
        self,
        projects: ProjectWorkspace,
        measurements: ProjectMeasurementWorkspace,
    ) -> None:
        self._projects = projects
        self._measurements = measurements

    def evaluate(self) -> PreliminaryAssessment:
        project = self._projects.current_project
        if project is None:
            return PreliminaryAssessment(
                PreliminaryAssessmentStatus.INSUFFICIENT_DATA,
                ("Abra um projeto para avaliar os dados existentes.",),
                0,
                0,
            )
        return assess_project(project, self._measurements)

    @staticmethod
    def _compatibility_inputs_missing(
        vehicle: VehiclePlatform,
        power_unit: PowerUnit,
        transmission: Transmission,
    ) -> tuple[str, ...]:
        missing: list[str] = []
        if vehicle.engine_bay is None:
            missing.append("dimensões declaradas do espaço do compartimento do veículo")
        if power_unit.envelope is None:
            missing.append("dimensões externas declaradas do motor")
        if _bellhousing(power_unit) is None:
            missing.append("identificação da interface do lado do motor")
        if _bellhousing(transmission) is None:
            missing.append("identificação da interface do lado da caixa")
        if power_unit.torque_nm is None:
            missing.append("valor de binário declarado do motor")
        if transmission.input_torque_limit_nm is None:
            missing.append("limite de binário de entrada declarado da caixa")
        return tuple(missing)


def assess_project(
    project: SwapProject,
    measurements: ProjectMeasurementWorkspace,
) -> PreliminaryAssessment:
    """Assess only facts and domain compatibility inputs already present in a project."""
    reasons: list[str] = []
    review_required = False
    measurement_count = 0
    measurement_revisions = 0

    records = (
        ("Veículo", project.vehicle),
        ("Motor", project.power_unit),
        ("Caixa", project.transmission),
    )
    for label, record in records:
        if record is None:
            reasons.append(f"{label}: registo em falta.")
            continue
        evidence_reason = _evidence_reason(label, record.evidence.level)
        if evidence_reason:
            reasons.append(evidence_reason)
            review_required = True

    for field_path in project.measurement_field_paths:
        description = field_path.rsplit(".", 1)[-1].replace("_", " ")
        try:
            history = measurements.get_history(field_path)
        except ValueError:
            reasons.append(
                f"Medição «{description}»: ainda não existe registo no histórico."
            )
            continue
        measurement_count += 1
        measurement_revisions += len(history.revisions)
        current = history.current
        evidence_label = _EVIDENCE_LABELS[current.evidence.level]
        reasons.append(
            f"Medição «{description}»: {len(history.revisions)} "
            f"revisão(ões); origem mais recente: {evidence_label}."
        )
        evidence_reason = _evidence_reason(
            f"Medição «{description}»", current.evidence.level
        )
        if evidence_reason:
            reasons.append(evidence_reason)
            review_required = True
        if current.value is None:
            reasons.append(f"Medição «{description}»: o valor é desconhecido.")

    if not project.measurement_field_paths:
        reasons.append(
            "Não existem medições associadas ao projeto. Não está definida uma lista "
            "de medições obrigatórias; não se presumem dimensões nem interfaces."
        )

    if project.vehicle is None or project.power_unit is None or project.transmission is None:
        return PreliminaryAssessment(
            PreliminaryAssessmentStatus.INSUFFICIENT_DATA,
            tuple(reasons),
            measurement_count,
            measurement_revisions,
        )

    missing = ProjectPreliminaryAssessmentWorkspace._compatibility_inputs_missing(
        project.vehicle, project.power_unit, project.transmission
    )
    if missing:
        reasons.append("Para executar a avaliação existente, faltam:")
        reasons.extend(f"Falta {item}." for item in missing)
        return PreliminaryAssessment(
            PreliminaryAssessmentStatus.INSUFFICIENT_DATA,
            tuple(reasons),
            measurement_count,
            measurement_revisions,
        )

    compatibility = assess_powertrain_candidate(
        project.vehicle, project.power_unit, project.transmission
    )
    reasons.extend(_criterion_reasons(compatibility))
    reasons.append(
        "A avaliação integrada da instalação não pode ser executada: o projeto ainda não "
        "guarda posições explícitas do motor e da caixa, volume de acondicionamento, "
        "pontos de fixação do motor e transformação entre referenciais."
    )

    if compatibility.status is CompatibilityStatus.INSUFFICIENT_DATA:
        status = PreliminaryAssessmentStatus.INSUFFICIENT_DATA
    elif (
        compatibility.status is CompatibilityStatus.PRELIMINARY_CANDIDATE
        and not review_required
        and all(
            item.status is CriterionStatus.PASS for item in compatibility.criteria
        )
    ):
        status = PreliminaryAssessmentStatus.PRELIMINARY_CANDIDATE
        reasons.append(
            "A avaliação existente sustenta apenas um candidato preliminar nos critérios "
            "que efetivamente analisou."
        )
    else:
        status = PreliminaryAssessmentStatus.ENGINEERING_REVIEW
        if compatibility.status is CompatibilityStatus.INCOMPATIBLE:
            reasons.append(
                "A avaliação encontrou uma divergência declarada que exige revisão de engenharia."
            )
        if review_required:
            reasons.append(
                "Uma ou mais origens não estão confirmadas; os dados requerem revisão."
            )

    return PreliminaryAssessment(
        status,
        tuple(dict.fromkeys(reasons)),
        measurement_count,
        measurement_revisions,
    )
