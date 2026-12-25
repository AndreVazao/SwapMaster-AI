"""Thin PySide6 window for the first project-workspace increment."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from swapmaster.application.project_workspace import ProjectWorkspace


class MainWindow(QMainWindow):
    """Portuguese (Portugal) project list and basic project editor."""

    def __init__(self, workspace: ProjectWorkspace) -> None:
        super().__init__()
        self._workspace = workspace
        self.setWindowTitle("SwapMaster AI")
        self.resize(1100, 720)
        self._build_ui()
        self._refresh_projects()
        self._show_current_project()

    def _build_ui(self) -> None:
        central = QWidget(self)
        root = QVBoxLayout(central)

        safety = QLabel(
            "AVALIAÇÃO PRELIMINAR — não prova que a troca é segura, legal ou pronta "
            "a fabricar. NOT FOR MANUFACTURE até revisão independente por profissional "
            "qualificado."
        )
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

        right = QWidget(splitter)
        right_layout = QVBoxLayout(right)
        self.project_heading = QLabel("Nenhum projeto aberto", right)
        self.project_heading.setStyleSheet("font-size: 18px; font-weight: bold;")
        right_layout.addWidget(self.project_heading)

        right_layout.addWidget(QLabel("Nome do projeto", right))
        self.name_edit = QPlainTextEdit(right)
        self.name_edit.setObjectName("nomeProjeto")
        self.name_edit.setMaximumHeight(48)
        right_layout.addWidget(self.name_edit)

        right_layout.addWidget(QLabel("Notas do projeto", right))
        self.notes_edit = QPlainTextEdit(right)
        self.notes_edit.setObjectName("notasProjeto")
        self.notes_edit.setPlaceholderText("Notas livres sobre este projeto…")
        right_layout.addWidget(self.notes_edit)

        self.save_button = QPushButton("Guardar alterações", right)
        self.save_button.clicked.connect(self._save_project)
        right_layout.addWidget(self.save_button)
        right_layout.addStretch(1)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        root.addWidget(splitter, 1)

        footer = QLabel(
            "Os dados são guardados localmente neste computador. "
            "Esta versão não utiliza contas, serviços cloud nem envia dados."
        )
        footer.setWordWrap(True)
        root.addWidget(footer)
        self.setCentralWidget(central)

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
        if project is None:
            self.project_heading.setText("Nenhum projeto aberto")
            self.name_edit.clear()
            self.notes_edit.clear()
            return
        self.project_heading.setText("Projeto aberto")
        self.name_edit.setPlainText(project.name)
        self.notes_edit.setPlainText(project.notes)
        self._refresh_projects(project.identifier)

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

    def _open_selected(self, _item: QListWidgetItem | None = None) -> None:
        item = self.project_list.currentItem()
        if item is None:
            self._show_error("Selecione um projeto na lista.")
            return
        identifier = item.data(Qt.ItemDataRole.UserRole)
        try:
            self._workspace.open_project(str(identifier))
        except (ValueError, RuntimeError) as error:
            self._show_error(str(error))
            self._refresh_projects()
            return
        self._show_current_project()

    def _save_project(self) -> None:
        try:
            self._workspace.update_draft(
                name=self.name_edit.toPlainText(),
                notes=self.notes_edit.toPlainText(),
            )
            project = self._workspace.save_current()
        except (ValueError, RuntimeError) as error:
            self._show_error(str(error))
            return
        self._show_current_project()
        self.statusBar().showMessage(f"Projeto «{project.name}» guardado.", 5000)

    def _show_error(self, message: str) -> None:
        QMessageBox.warning(self, "Não foi possível concluir", message)
