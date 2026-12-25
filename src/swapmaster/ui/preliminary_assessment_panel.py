"""Thin Portuguese desktop panel for the preliminary project assessment."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QListWidget, QVBoxLayout, QWidget

from swapmaster.application.preliminary_assessment import (
    ProjectPreliminaryAssessmentWorkspace,
)


class PreliminaryAssessmentPanel(QWidget):
    """Displays the current assessment result and its factual reasons."""

    def __init__(self, workspace: ProjectPreliminaryAssessmentWorkspace) -> None:
        super().__init__()
        self._workspace = workspace
        self.setObjectName("painelPrimeiraAvaliacao")
        layout = QVBoxLayout(self)
        heading = QLabel("Primeira avaliação")
        heading.setStyleSheet("font-weight: bold; font-size: 16px;")
        layout.addWidget(heading)

        self.result_label = QLabel("Dados insuficientes")
        self.result_label.setObjectName("resultadoPrimeiraAvaliacao")
        self.result_label.setStyleSheet("font-weight: bold; font-size: 15px;")
        self.result_label.setWordWrap(True)
        layout.addWidget(self.result_label)

        self.reasons_list = QListWidget(self)
        self.reasons_list.setObjectName("razoesPrimeiraAvaliacao")
        layout.addWidget(self.reasons_list)

        self.disclaimer = QLabel(
            "Esta avaliação é sempre preliminar. Não prova segurança, legalidade "
            "nem prontidão para fabricar."
        )
        self.disclaimer.setObjectName("avisoPrimeiraAvaliacao")
        self.disclaimer.setWordWrap(True)
        layout.addWidget(self.disclaimer)
        self.refresh()

    def set_project_enabled(self, enabled: bool) -> None:
        self.setEnabled(enabled)
        if enabled:
            self.refresh()
        else:
            self.result_label.setText("Dados insuficientes")
            self.reasons_list.clear()

    def refresh(self) -> None:
        assessment = self._workspace.evaluate()
        self.result_label.setText(assessment.status.value)
        self.reasons_list.clear()
        for reason in assessment.reasons:
            self.reasons_list.addItem(reason)
