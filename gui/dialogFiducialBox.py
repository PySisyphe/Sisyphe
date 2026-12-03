"""
External packages/modules
-------------------------

    - PyQt5, Qt GUI, https://www.riverbankcomputing.com/software/pyqt/
"""

from __future__ import annotations
from typing import TYPE_CHECKING

from sys import platform

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QCloseEvent
from PyQt5.QtWidgets import QDialog
from PyQt5.QtWidgets import QHBoxLayout
from PyQt5.QtWidgets import QVBoxLayout
from PyQt5.QtWidgets import QPushButton
from PyQt5.QtWidgets import QApplication

from Sisyphe.core.sisypheFiducialBox import SisypheFiducialBox
from Sisyphe.widgets.basicWidgets import LabeledDoubleSpinBox
from Sisyphe.widgets.sliceViewFiducialBoxWidget import IconBarSliceViewFiducialBoxWidget

if TYPE_CHECKING:
    from PyQt5.QtWidgets import QWidget

__all__ = ['DialogFiducialBox']

"""
Class hierarchy
~~~~~~~~~~~~~~~

    - QDialog -> DialogFiducialBox
"""


class DialogFiducialBox(QDialog):
    """
    DialogFiducialBox class

    Description
    ~~~~~~~~~~~

    Generic dialog box to display statistical results.

    Inheritance
    ~~~~~~~~~~~

    QDialog -> DialogFiducialBox

    Last revision: 08/03/2025
    """

    # Special method

    """
    Private attributes

    _view       IconBarSliceViewFiducialBoxWidget
    """

    # noinspection unresolved-references
    def __init__(self, fid: SisypheFiducialBox, parent: QWidget | None = None) -> None:

        super().__init__(parent)

        self.setWindowTitle('Stereotactic frame detection')
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        screen = QApplication.primaryScreen().geometry()
        self.setMinimumSize(int(screen.width() * 0.75), int(screen.height() * 0.75))

        if isinstance(fid, SisypheFiducialBox):
            self._view = IconBarSliceViewFiducialBoxWidget(fid, parent=self)
        else: raise ValueError('No SisypheFiducialBox.')

        setattr(self, 'showErrorStatistics', self._view.showErrorStatistics)

        # Init default dialog buttons

        lyout = QHBoxLayout()
        if platform == 'win32' or platform == 'linux': lyout.setContentsMargins(10, 10, 10, 10)
        else: lyout.setContentsMargins(0, 0, 0, 0)
        lyout.setSpacing(10)
        lyout.setDirection(QHBoxLayout.RightToLeft)
        cancel = QPushButton('Cancel')
        cancel.setFixedWidth(100)
        ok = QPushButton('OK')
        ok.setFixedWidth(100)
        ok.setAutoDefault(True)
        ok.setDefault(True)
        error = QPushButton('Error statistics')
        trf = QPushButton('Calc geometric transform')
        dlt = QPushButton('Remove current slice markers')
        dlt2 = QPushButton('Remove front plate markers')
        # < Revision 27/09/2026
        self._threshold = LabeledDoubleSpinBox('Marker error threshold')
        self._threshold.setRange(0.5, 1.0)
        self._threshold.setSingleStep(0.1)
        self._threshold.setDecimals(1)
        if isinstance(fid, SisypheFiducialBox):
            self._threshold.setValue(fid.getMaximumFiducialError())
        else:
            # noinspection unreachable-code
            self._threshold.setValue(0.8)
        self._threshold.setSuffix(' mm')
        self._threshold.setToolTip('Markers with a positional error greater than this threshold are\n'
                                   'removed after clicking the “Calc geometric transform” button.')
        # Revision 27/09/2026 >
        lyout.addWidget(ok)
        lyout.addWidget(cancel)
        lyout.addStretch()
        lyout.addWidget(self._threshold)
        lyout.addWidget(error)
        lyout.addWidget(trf)
        lyout.addWidget(dlt2)
        lyout.addWidget(dlt)

        error.clicked.connect(self.showErrorStatistics)
        trf.clicked.connect(self._calcTransform)
        dlt.clicked.connect(self._removeCurrentSliceMarkers)
        dlt2.clicked.connect(self._removeFrontPlateMarkers)
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        self.accepted.connect(self._view.addTransformToVolume)
        self.rejected.connect(self._view.removeTransformFromVolume)

        # Init Layout

        self._layout = QVBoxLayout()
        self._layout.setSpacing(0)
        self._layout.setContentsMargins(5, 0, 0, 0)
        self._layout.addWidget(self._view)
        self._layout.addLayout(lyout)
        self.setLayout(self._layout)

        # < Revision 29/08/2025
        # self.setModal(True)
        # Revision 29/08/2025 >

    # Private method

    def _calcTransform(self) -> None:
        self._view.getFiducialBoxDict().setMaximumFiducialError(self._threshold.value())
        self._view.calcTransform()
        self._view.showErrorStatistics()

    def _removeCurrentSliceMarkers(self) -> None:
        self._view.removeCurrentSliceMarkers()
        self._calcTransform()

    def _removeFrontPlateMarkers(self) -> None:
        self._view.removeFrontPlateMarkers()
        self._calcTransform()

    # Qt event

    # noinspection unresolved-references
    def closeEvent(self, a0: QCloseEvent | None) -> None:
        # < Revision 10/03/2025
        # fix vtkWin32OpenGLRenderWindow error: wglMakeCurrent failed in MakeCurrent()
        super().closeEvent(a0)
        if platform == 'win32':
            if self._view is not None:
                self._view.finalize()
        # Revision 10/03/2025 >
