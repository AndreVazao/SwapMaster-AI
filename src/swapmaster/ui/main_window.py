# ruff: noqa: I001
"""Thin PySide6 widgets for the Portuguese project workspace."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from swapmaster.application.example_project import create_or_open_example_project
from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
from swapmaster.application.preliminary_assessment import (
    ProjectPreliminaryAssessmentWorkspace,
)
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.domain.catalog import (
    PowerUnit,
    PropulsionType,
    Transmission,
    VehiclePlatform,
)
from swapmaster.domain.evidence import EvidenceLevel
from swapmaster.ui.measurement_panel import MeasurementPanel
from swapmaster.ui.preliminary_assessment_panel import PreliminaryAssessmentPanel


SAFETY_NOTICE = (
    "AVALIAÇÃO PRELIMINAR — não prova que a troca é segura, legal ou pronta "
    "a fabricar. NOT FOR MANUFACTURE até revisão independente por profissional qualificado."
)


class MainWindow(QMainWindow):
    """Project list and evidence-aware vehicle/powertrain forms."""

    def __init__(
        self,
        workspace: ProjectWorkspace,
        measurement_workspace: ProjectMeasurementWorkspace | None = None,
    ) -> None:
        super().__init__()
        self._workspace = workspace
        self._measurement_workspace = measurement_workspace
        self.measurement_panel: MeasurementPanel | None = None
        self.assessment_panel: PreliminaryAssessmentPanel | None = None
        self._fields: dict[str, dict[str, QWidget]] = {}
        self._status_labels: dict[str, QLabel] = {}
        self.setWindowTitle("SwapMaster AI")
        self.resize(1180, 820)
        self._build_ui()
        self._refresh_projects()
        self._show_current_project()

    def _build_ui(self) -> None:
        central = QWidget(self)
        root = QVBoxLayout(central)
        safety = QLabel(SAFETY_NOTICE)
        safety.setWordWrap(True)
        safety.setObjectName("avisoSeguranca")
        safety.setStyleSheet(
            "QLabel#avisoSeguranca { background: #7a2020; color: white; "
            "font-weight: bold; padding: 10px; }"
        )
        root.addWidget(safety)
        heading = QLabel("Projetos de troca")
        heading.setStyleSheet("font-size: 22px; font-weight: bold;")
        root.addWidget(heading)

        splitter = QSplitter(Qt.Orientation.Horizontal, central)
        left = QWidget(splitter)
        left_layout = QVBoxLayout(left)
        self.project_list = QListWidget(left)
        self.project_list.setObjectName("listaProjetos")
        self.project_list.itemDoubleClicked.connect(self._open_selected)
        left_layout.addWidget(self.project_list)
        actions = QHBoxLayout()
        self.new_button = QPushButton("Novo projeto", left)
        self.open_button = QPushButton("Abrir", left)
        self.new_button.clicked.connect(self._create_project)
        self.open_button.clicked.connect(self._open_selected)
        actions.addWidget(self.new_button)
        actions.addWidget(self.open_button)
        left_layout.addLayout(actions)
        self.example_button: QPushButton | None = None
        if self._measurement_workspace is not None:
            self.example_button = QPushButton("Criar projeto de exemplo (inventado)", left)
            self.example_button.setObjectName("criarProjetoExemploInventado")
            self.example_button.clicked.connect(self._create_example_project)
            left_layout.addWidget(self.example_button)

        right = QWidget(splitter)
        right_layout = QVBoxLayout(right)
        self.project_heading = QLabel("Nenhum projeto aberto", right)
        self.project_heading.setStyleSheet("font-size: 18px; font-weight: bold;")
        right_layout.addWidget(self.project_heading)
        right_layout.addWidget(QLabel("Nome do projeto", right))
        self.name_edit = QLineEdit(right)
        self.name_edit.setObjectName("nomeProjeto")
        right_layout.addWidget(self.name_edit)
        right_layout.addWidget(QLabel("Notas do projeto", right))
        self.notes_edit = QPlainTextEdit(right)
        self.notes_edit.setObjectName("notasProjeto")
        self.notes_edit.setMaximumHeight(72)
        self.notes_edit.setPlaceholderText("Notas livres sobre este projeto…")
        right_layout.addWidget(self.notes_edit)

        scroll = QScrollArea(right)
        scroll.setWidgetResizable(True)
        forms = QWidget(scroll)
        forms_layout = QVBoxLayout(forms)
        self._add_record_form(forms_layout, "vehicle", "Veículo", [
            ("manufacturer", "Marca"), ("model", "Modelo"), ("year", "Ano"),
        ], False)
        self._add_record_form(forms_layout, "power_unit", "Motor", [
            ("manufacturer", "Marca"), ("model", "Modelo"),
            ("propulsion", "Tipo de propulsão"), ("power", "Potência (kW)"),
            ("torque", "Binário (Nm)"), ("mass", "Massa (kg)"),
        ], True)
        self._add_record_form(forms_layout, "transmission", "Caixa", [
            ("manufacturer", "Marca"), ("model", "Modelo"),
            ("mass", "Massa (kg)"), ("torque", "Binário máximo (Nm)"),
        ], False)
        forms_layout.addStretch(1)
        scroll.setWidget(forms)
        right_layout.addWidget(scroll, 1)
        if self._measurement_workspace is not None:
            self.assessment_workspace = ProjectPreliminaryAssessmentWorkspace(
                self._workspace, self._measurement_workspace
            )
            self.assessment_panel = PreliminaryAssessmentPanel(self.assessment_workspace)
            self.measurement_panel = MeasurementPanel(
                self._measurement_workspace, on_change=self._refresh_assessment
            )
            right_layout.addWidget(self.measurement_panel, 2)
            right_layout.addWidget(self.assessment_panel, 1)

        self.save_button = QPushButton("Guardar alterações", right)
        self.save_button.clicked.connect(self._save_project)
        right_layout.addWidget(self.save_button)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        root.addWidget(splitter, 1)
        footer = QLabel(
            "Os dados são guardados localmente neste computador. "
            "Esta versão não utiliza contas, serviços cloud nem envia dados."
        )
        footer.setWordWrap(True)
        root.addWidget(footer)
        self.setCentralWidget(central)

    def _add_record_form(
        self, parent: QVBoxLayout, key: str, title: str,
        fields: list[tuple[str, str]], has_propulsion: bool,
    ) -> None:
        group = QGroupBox(title)
        layout = QFormLayout(group)
        controls: dict[str, QWidget] = {}
        status = QLabel("Em falta", group)
        self._status_labels[key] = status
        layout.addRow("Estado", status)
        for field_key, label in fields:
            if field_key == "propulsion":
                combo = QComboBox(group)
                combo.addItems(["", "Combustão", "Elétrico", "Híbrido"])
                control: QWidget = combo
            else:
                line_edit = QLineEdit(group)
                line_edit.setPlaceholderText("Em falta" if field_key in {
                    "power", "torque", "mass"
                } else "")
                control = line_edit
            control.setObjectName(f"{key}_{field_key}")
            controls[field_key] = control
            layout.addRow(label, control)
        evidence = QComboBox(group)
        evidence.addItems(["Desconhecido", "Medido", "Documentado", "Estimado"])
        evidence.setObjectName(f"{key}_evidence")
        source = QLineEdit(group)
        source.setObjectName(f"{key}_source")
        source.setPlaceholderText("Fonte ou método (obrigatório se Medido)")
        notes = QLineEdit(group)
        notes.setObjectName(f"{key}_evidence_notes")
        notes.setPlaceholderText("Nota sobre a origem (opcional)")
        controls["evidence"] = evidence
        controls["source"] = source
        controls["notes"] = notes
        layout.addRow("Origem da informação", evidence)
        layout.addRow("Fonte ou método", source)
        layout.addRow("Nota da evidência", notes)
        evidence.currentTextChanged.connect(
            lambda value, field=source: self._evidence_changed(value, field)
        )
        self._evidence_changed(evidence.currentText(), source)
        parent.addWidget(group)
        self._fields[key] = controls

    @staticmethod
    def _evidence_changed(value: str, source: QLineEdit) -> None:
        unknown = value == "Desconhecido"
        source.setEnabled(not unknown)
        if unknown:
            source.clear()

    def _read_form(self, key: str) -> dict[str, str]:
        result: dict[str, str] = {}
        for name, widget in self._fields[key].items():
            if isinstance(widget, QComboBox):
                result[name] = widget.currentText()
            elif isinstance(widget, QLineEdit):
                result[name] = widget.text()
        return result

    def _write_form(
        self, key: str, record: VehiclePlatform | PowerUnit | Transmission | None
    ) -> None:
        controls = self._fields[key]
        for widget in controls.values():
            if isinstance(widget, QLineEdit):
                widget.clear()
        propulsion_control = controls.get("propulsion")
        if isinstance(propulsion_control, QComboBox):
            propulsion_control.setCurrentIndex(0)
        evidence = controls["evidence"]
        if isinstance(evidence, QComboBox):
            evidence.setCurrentText("Desconhecido")
        status = self._status_labels[key]
        status.setText("Em falta" if record is None else "Registado")
        if record is None:
            return

        values: dict[str, str] = {}
        if isinstance(record, VehiclePlatform):
            values = {
                "manufacturer": record.manufacturer,
                "model": record.model,
                "year": str(record.model_year),
            }
        elif isinstance(record, PowerUnit):
            propulsion = {
                PropulsionType.COMBUSTION: "Combustão",
                PropulsionType.ELECTRIC: "Elétrico",
                PropulsionType.HYBRID: "Híbrido",
            }
            values = {
                "manufacturer": record.manufacturer,
                "model": record.model,
                "propulsion": propulsion[record.propulsion],
                "mass": self._format_number(record.mass_kg),
                "power": self._format_number(record.power_kw),
                "torque": self._format_number(record.torque_nm),
            }
        else:
            values = {
                "manufacturer": record.manufacturer,
                "model": record.model,
                "mass": self._format_number(record.mass_kg),
                "torque": self._format_number(record.input_torque_limit_nm),
            }
        for name, value in values.items():
            widget = controls[name]
            if isinstance(widget, QComboBox):
                widget.setCurrentText(value)
            elif isinstance(widget, QLineEdit):
                widget.setText(value)
        evidence_data = record.evidence
        level_labels = {
            EvidenceLevel.CONFIRMED: "Medido",
            EvidenceLevel.DOCUMENTED: "Documentado",
            EvidenceLevel.ESTIMATED: "Estimado",
            EvidenceLevel.UNKNOWN: "Desconhecido",
        }
        if isinstance(evidence, QComboBox):
            evidence.setCurrentText(level_labels[evidence_data.level])
        source = controls["source"]
        if isinstance(source, QLineEdit):
            source.setText(evidence_data.method or evidence_data.source or "")
        notes = controls["notes"]
        if isinstance(notes, QLineEdit):
            notes.setText(evidence_data.notes or "")

    @staticmethod
    def _format_number(value: float | None) -> str:
        return "" if value is None else str(value)

    def _refresh_projects(self, selected_identifier: str | None = None) -> None:
        self.project_list.clear()
        for project in self._workspace.list_projects():
            item = QListWidgetItem(project.name)
            item.setData(Qt.ItemDataRole.UserRole, project.identifier)
            item.setToolTip(f"Última alteração: {project.updated_at}")
            self.project_list.addItem(item)
            if project.identifier == selected_identifier:
                self.project_list.setCurrentItem(item)

    def _show_current_project(self) -> None:
        project = self._workspace.current_project
        enabled = project is not None
        self.name_edit.setEnabled(enabled)
        self.notes_edit.setEnabled(enabled)
        self.save_button.setEnabled(enabled)
        if self.measurement_panel is not None:
            self.measurement_panel.set_project_enabled(enabled)
        if self.assessment_panel is not None:
            self.assessment_panel.set_project_enabled(enabled)
        for controls in self._fields.values():
            for widget in controls.values():
                widget.setEnabled(enabled)
        if project is None:
            self.project_heading.setText("Nenhum projeto aberto")
            self.name_edit.clear()
            self.notes_edit.clear()
            for key in self._fields:
                self._write_form(key, None)
            return
        self.project_heading.setText("Projeto aberto")
        self.name_edit.setText(project.name)
        self.notes_edit.setPlainText(project.notes)
        self._write_form("vehicle", project.vehicle)
        self._write_form("power_unit", project.power_unit)
        self._write_form("transmission", project.transmission)
        if self.measurement_panel is not None:
            self.measurement_panel.refresh()
        self._refresh_assessment()
        self._refresh_projects(project.identifier)

    def _refresh_assessment(self) -> None:
        if self.assessment_panel is not None:
            self.assessment_panel.refresh()

    def _create_project(self) -> None:
        name, accepted = QInputDialog.getText(self, "Novo projeto", "Nome do projeto:")
        if not accepted:
            return
        try:
            project = self._workspace.create_project(name)
        except (ValueError, RuntimeError) as error:
            self._show_error(str(error))
            return
        self._show_current_project()
        self.statusBar().showMessage(f"Projeto «{project.name}» criado.", 5000)

    def _create_example_project(self) -> None:
        if self._measurement_workspace is None:
            self._show_error("A criação do exemplo requer o serviço de medições.")
            return
        try:
            result = create_or_open_example_project(
                self._workspace, self._measurement_workspace
            )
        except (ValueError, RuntimeError) as error:
            self._show_error(str(error))
            return
        self._show_current_project()
        action = "reaberto" if result.reused else "criado"
        self.statusBar().showMessage(
            f"Projeto de exemplo inventado {action}: «{result.project.name}».", 7000
        )

    def _open_selected(self, _item: QListWidgetItem | None = None) -> None:
        item = self.project_list.currentItem()
        if item is None:
            self._show_error("Selecione um projeto na lista.")
            return
        try:
            self._workspace.open_project(str(item.data(Qt.ItemDataRole.UserRole)))
        except (ValueError, RuntimeError) as error:
            self._show_error(str(error))
            self._refresh_projects()
            return
        self._show_current_project()

    def _save_project(self) -> None:
        try:
            self._workspace.update_draft(
                name=self.name_edit.text(), notes=self.notes_edit.toPlainText()
            )
            self._workspace.update_catalog_records(
                vehicle=self._read_form("vehicle"),
                power_unit=self._read_form("power_unit"),
                transmission=self._read_form("transmission"),
            )
            project = self._workspace.save_current()
        except (ValueError, RuntimeError) as error:
            self._show_error(str(error))
            return
        self._show_current_project()
        self.statusBar().showMessage(f"Projeto «{project.name}» guardado.", 5000)

    def _show_error(self, message: str) -> None:
        QMessageBox.warning(self, "Não foi possível guardar", message)
