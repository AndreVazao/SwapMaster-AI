"""Thin PySide6 presentation for project measurement history and missing data."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
from swapmaster.domain.evidence import EvidenceLevel

_EVIDENCE_LABELS = {
    EvidenceLevel.CONFIRMED: "Medido",
    EvidenceLevel.DOCUMENTED: "Documentado",
    EvidenceLevel.ESTIMATED: "Estimado",
    EvidenceLevel.UNKNOWN: "Desconhecido",
}


class MeasurementPanel(QWidget):
    """Measurement editor, append-only history viewer and missing-data list."""

    def __init__(
        self,
        workspace: ProjectMeasurementWorkspace,
        on_change: Callable[[], None] | None = None,
    ) -> None:
        super().__init__()
        self._workspace = workspace
        self._on_change = on_change
        self.setObjectName("painelMedicoes")
        root = QVBoxLayout(self)
        heading = QLabel("Medições do projeto")
        heading.setStyleSheet("font-weight: bold; font-size: 16px;")
        root.addWidget(heading)

        columns = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(QLabel("Medições registadas"))
        self.measurement_list = QListWidget(self)
        self.measurement_list.setObjectName("listaMedicoes")
        self.measurement_list.currentItemChanged.connect(self._show_history)
        left.addWidget(self.measurement_list)
        self.history_view = QPlainTextEdit(self)
        self.history_view.setObjectName("historicoMedicao")
        self.history_view.setReadOnly(True)
        self.history_view.setPlaceholderText("Selecione uma medição para consultar o histórico.")
        left.addWidget(self.history_view)
        columns.addLayout(left, 2)

        form_box = QGroupBox("Registar medição", self)
        form = QFormLayout(form_box)
        self.description = QLineEdit(form_box)
        self.description.setObjectName("descricaoMedicao")
        self.description.setPlaceholderText("Ex.: comprimento do compartimento do motor")
        self.value = QLineEdit(form_box)
        self.value.setObjectName("valorMedicao")
        self.value.setPlaceholderText("Valor numérico (aceita vírgula)")
        self.unit = QComboBox(form_box)
        self.unit.setObjectName("unidadeMedicao")
        self.unit.addItems(["mm", "kg", "kW", "Nm", "V", "A", "rpm", "degC"])
        self.uncertainty = QLineEdit(form_box)
        self.uncertainty.setObjectName("incertezaMedicao")
        self.uncertainty.setPlaceholderText("Opcional")
        self.evidence = QComboBox(form_box)
        self.evidence.setObjectName("origemMedicao")
        self.evidence.addItems(["Medido", "Documentado", "Estimado", "Desconhecido"])
        self.source = QLineEdit(form_box)
        self.source.setObjectName("fonteMedicao")
        self.source.setPlaceholderText("Fonte ou método (obrigatório se Medido)")
        self.notes = QLineEdit(form_box)
        self.notes.setObjectName("notasMedicao")
        form.addRow("O que foi medido", self.description)
        form.addRow("Valor", self.value)
        form.addRow("Unidade", self.unit)
        form.addRow("Incerteza", self.uncertainty)
        form.addRow("Origem", self.evidence)
        form.addRow("Fonte ou método", self.source)
        form.addRow("Notas", self.notes)
        self.evidence.currentTextChanged.connect(self._evidence_changed)
        self._evidence_changed(self.evidence.currentText())
        self.record_button = QPushButton("Registar nova medição", form_box)
        self.record_button.setObjectName("registarMedicao")
        self.record_button.clicked.connect(self._record)
        form.addRow(self.record_button)
        columns.addWidget(form_box, 2)
        root.addLayout(columns)

        missing_box = QGroupBox("O que falta", self)
        missing_layout = QVBoxLayout(missing_box)
        self.missing_list = QListWidget(missing_box)
        self.missing_list.setObjectName("listaDadosEmFalta")
        missing_layout.addWidget(self.missing_list)
        root.addWidget(missing_box)

    def set_project_enabled(self, enabled: bool) -> None:
        """Enable data entry only while a project is open."""
        for widget in (
            self.description, self.value, self.unit, self.uncertainty,
            self.evidence, self.source, self.notes, self.record_button,
        ):
            widget.setEnabled(enabled)
        if enabled:
            self._evidence_changed(self.evidence.currentText())
        else:
            self.measurement_list.clear()
            self.history_view.clear()
            self.missing_list.clear()

    def refresh(self) -> None:
        """Refresh linked measurement histories and the explicit missing-data view."""
        self.measurement_list.clear()
        self.history_view.clear()
        try:
            for item in self._workspace.list_measurements():
                row = QListWidgetItem(
                    f"{item.description}: {item.value_label} {item.unit} "
                    f"({item.evidence_label}, {item.revisions} revisão(ões))"
                )
                row.setData(Qt.ItemDataRole.UserRole, item.field_path)
                self.measurement_list.addItem(row)
            self.missing_list.clear()
            for gap in self._workspace.missing_items():
                self.missing_list.addItem(f"{gap.category}: {gap.description}")
        except (ValueError, RuntimeError) as error:
            self._show_error(str(error))

    def _evidence_changed(self, value: str) -> None:
        unknown = value == "Desconhecido"
        self.value.setEnabled(not unknown)
        self.uncertainty.setEnabled(not unknown)
        self.source.setEnabled(not unknown)
        if unknown:
            self.value.clear()
            self.uncertainty.clear()
            self.source.clear()

    def _record(self) -> None:
        try:
            self._workspace.record_measurement(
                description=self.description.text(),
                value=self.value.text(),
                unit=self.unit.currentText(),
                uncertainty=self.uncertainty.text(),
                evidence=self.evidence.currentText(),
                source_or_method=self.source.text(),
                notes=self.notes.text(),
            )
        except (ValueError, RuntimeError) as error:
            self._show_error(str(error))
            return
        self.refresh()
        if self._on_change is not None:
            self._on_change()
        self.description.clear()
        self.value.clear()
        self.uncertainty.clear()
        self.source.clear()
        self.notes.clear()

    def _show_history(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        if current is None:
            self.history_view.clear()
            return
        field_path = str(current.data(Qt.ItemDataRole.UserRole))
        try:
            history = self._workspace.get_history(field_path)
        except (ValueError, RuntimeError) as error:
            self._show_error(str(error))
            return
        lines = [f"Caminho interno: {history.field_path}", ""]
        for datum in history.revisions:
            if datum.value is None:
                value = "Desconhecido"
            else:
                formatted_value = f"{datum.value:g}".replace(".", ",")
                value = f"{formatted_value} {datum.unit.value}"
            lines.append(f"Revisão {datum.revision}: {value}")
            lines.append(f"Origem: {_EVIDENCE_LABELS[datum.evidence.level]}")
            if datum.evidence.source:
                lines.append(f"Fonte: {datum.evidence.source}")
            if datum.evidence.method:
                lines.append(f"Método: {datum.evidence.method}")
            if datum.uncertainty is not None:
                formatted_uncertainty = f"{datum.uncertainty:g}".replace(".", ",")
                lines.append(
                    f"Incerteza: ±{formatted_uncertainty} {datum.unit.value}"
                )
            if datum.evidence.notes:
                lines.append(f"Notas: {datum.evidence.notes}")
            if datum.recorded_at:
                formatted = datum.recorded_at.astimezone().strftime(
                    "%d/%m/%Y %H:%M:%S %Z"
                )
                lines.append(f"Registada em: {formatted}")
            lines.append("")
        self.history_view.setPlainText("\n".join(lines))

    def _show_error(self, message: str) -> None:
        QMessageBox.warning(self, "Não foi possível registar a medição", message)
