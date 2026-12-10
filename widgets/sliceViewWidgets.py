"""
External packages/modules
-------------------------

    - Numpy, Scientific computing, https://numpy.org/
    - PyQt5, Qt GUI, https://www.riverbankcomputing.com/software/pyqt/
    - SimpleITK, Medical image processing, https://simpleitk.org/
    - vtk, Visualization, https://vtk.org/
"""

from __future__ import annotations
from typing import TYPE_CHECKING
from typing import Optional
from typing import Any

from os import mkdir
from os import chdir
from os import getcwd

from os.path import exists
from os.path import join
from os.path import dirname
from os.path import basename
from os.path import splitext
from os.path import abspath

import cython

from math import pow
from math import sqrt
from math import atan2
from math import degrees
from math import radians

from numpy import ones
from numpy import zeros
from numpy import array
from numpy import argmax

from PyQt5.QtCore import Qt
# < Revision 18/11/2026
# from PyQt5.QtCore import QTimer
# Revision 18/11/2026 >
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtGui import QCursor
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QMenu
from PyQt5.QtWidgets import QAction
from PyQt5.QtWidgets import QWidget
from PyQt5.QtWidgets import QActionGroup
from PyQt5.QtWidgets import QFileDialog
from PyQt5.QtWidgets import QApplication

from SimpleITK import GradientMagnitudeRecursiveGaussian

from vtk import vtkActor
from vtk import vtkActor2D
from vtk import vtkFollower
from vtk import vtkCubeSource
from vtk import vtkLineSource
from vtk import vtkPolyLineSource
from vtk import vtkRegularPolygonSource
from vtk import vtkAppendPolyData
from vtk import vtkPolyDataMapper
from vtk import vtkPolyDataMapper2D
from vtk import vtkImageSlice
from vtk import vtkImageStack
from vtk import vtkImageSliceMapper
from vtk import vtkImageResliceMapper
from vtk import vtkImageBlend
from vtk import vtkImageMapToColors
from vtk import vtkWindowToImageFilter
from vtk import vtkContourFilter
from vtk import vtkPolyData
from vtk import vtkImageData
from vtk import vtkPoints
from vtk import vtkPlane
from vtk import vtkPlaneCutter
from vtk import vtkMaskPoints
from vtk import vtkLabeledDataMapper
from vtk import vtkTransform
from vtk import vtkBMPWriter
from vtk import vtkJPEGWriter
from vtk import vtkPNGWriter
from vtk import vtkTIFFWriter
from vtk import VTK_CURSOR_HAND
from vtk import VTK_CURSOR_ARROW
from vtk import VTK_FONT_FILE
from vtk import vtkCommand
from vtk import vtkWidgetEvent

from Sisyphe.core.sisypheStatistics import tTopvalue
from Sisyphe.core.sisypheStatistics import zTopvalue
from Sisyphe.core.sisypheVolume import SisypheVolume
from Sisyphe.core.sisypheVolume import SisypheVolumeCollection
from Sisyphe.core.sisypheROI import SisypheROI
from Sisyphe.core.sisypheROI import SisypheROIDraw
from Sisyphe.core.sisypheROI import SisypheROICollection
from Sisyphe.core.sisypheMesh import SisypheMesh
from Sisyphe.core.sisypheMesh import SisypheMeshCollection
from Sisyphe.core.sisypheTransform import SisypheTransform
from Sisyphe.core.sisypheTools import LineWidget
from Sisyphe.core.sisypheTools import HandleWidget
from Sisyphe.core.sisypheTools import BoxWidget
from Sisyphe.widgets.basicWidgets import messageBox
from Sisyphe.widgets.abstractViewWidget import AbstractViewWidget
from Sisyphe.gui.dialogWait import DialogWait

# to avoid ImportError due to circular imports
if TYPE_CHECKING:
    from collections.abc import Callable
    from vtk import vtkObject
    from PyQt5.QtGui import QShowEvent
    from Sisyphe.processing.segmentation import SegmentAnything

"""
Class hierarchy
~~~~~~~~~~~~~~~

    - QFrame -> AbstractViewWidget -> SliceViewWidget -> SliceReorientViewWidget
                                                      -> SliceOverlayViewWidget -> SliceROIViewWidget
                                                                                -> SliceRegistrationViewWidget
"""

class SliceViewWidget(AbstractViewWidget):
    """
    SliceViewWidget class

    Description
    ~~~~~~~~~~~

    Base class used for displaying and interacting with 2D orthogonal slices (axial, coronal, and sagittal) from a
    SisypheVolume. It is specialized subclass of the AbstractViewWidget class.

    The main features are as follows:

    - Orthogonal slice viewing: allows users to dynamically switch between axial, coronal, and sagittal orientations, automatically reconfiguring the camera and orientation labels.
    - Interactive slice navigation: implements controls for scrolling through the volume's slices using the mouse wheel or keyboard shortcuts.
    - Advanced information display: enhances the standard information overlays with slice-specific information, including orientation markers (e.g., A/P, L/R), the voxel value at the cursor, and multiple coordinate systems (world, AC-PC, Leksell Frame, ICBM).
    - Slice and Camera Control: manages a vtkImageResliceMapper to extract and render the current slice, with the camera's focal point controlling the slice position. It also manages a narrow clipping range around the slice to optimize rendering performance.
    - Display properties: provides methods to control the visibility and opacity of the slice.
    - Synchronization: emits and receives Qt signals to synchronize the slice position (cursor), zoom/pan, and display properties across multiple linked viewports.
    - Export: includes a utility to save a series of captures, stepping through the volume along the current orientation and saving each slice as a bitmap image file.

    This widget serves as the base class for more specialized viewers, such as those for overlays, reorientation, and
    ROI editing.

    Inheritance
    ~~~~~~~~~~~

    QWidget -> AbstractViewWidget -> SliceViewWidget

    Creation: 30/03/2022
    Last revision: 18/11/2026
    """

    # Class constants

    _ABSOLUTEDEPTH, _RELATIVEDEPTH = 0, 1
    _DIM0, _DIM1, _DIM2 = 0, 1, 2
    _AXIAL, _CORONAL, _SAGITTAL, = 1, 2, 3

    # Custom Qt signals

    TransformApplied: pyqtSignal = pyqtSignal(QWidget, float, float, float, float, float, float)
    CameraPositionChanged: pyqtSignal = pyqtSignal(QWidget, float, float, float)
    RenderUpdated: pyqtSignal = pyqtSignal(QWidget)
    VisibilityChanged: pyqtSignal = pyqtSignal(QWidget, bool)
    OpacityChanged: pyqtSignal = pyqtSignal(QWidget, float)

    # Special method

    # noinspection unresolved-references
    def __init__(self, parent: QWidget | None = None) -> None:
        """
        SliceViewWidget instance constructor.

        Parameters
        ----------
        parent : QWidget | None (optional)
            parent widget (default None).
        """
        self._orient = self._DIM0

        super().__init__(parent)

        self._volumeslice = None
        self._stack = None
        self._lineh = None
        self._linev = None
        self._lines = None
        self._slicenav = True
        self._clipfactor = 2.0

        # Interaction attributes

        self._scale0 = None     # scale before event start
        self._mousepos0 = None  # mouse position before event start
        self._campos0 = None    # camera position before event start
        self._camfocal0 = None  # camera focal point before event start
        self._cursor0 = None    # cursor position before event start
        self._win0 = None       # mouse position of previous event

        # Multiview attribute

        self._offset = 0        # current slice index = first slice index + offset in multiview tool

        """
            Init window popup menu
            ->: new submenu/action added to AbstractViewWidget ancestor class

            Synchronisation
        ->  Orientation (self._menuOrientation)
            ->  Axial (self._action['axial'])
            ->  Coronal (self._action['coronal'])
            ->  Sagittal (self._action['sagittal'])
            Zoom
                Zoom in
                Zoom out
                Default zoom
            Actions
                No action
                Move
                Zoom
                Level/Window
                Cursor follows mouse
                Centered cursor
            Visibility
                Show cursor
                Show information
            ->  Show orientation labels (self._action['showorientation']) 
                Show orientation marker
                Show colorbar
                Show ruler
                Show tooltip
                Show all
                Hide all
            Information
                Identity
                Image attributes
                Acquisition attributes
                Orientation marker shape
                    Cube
                    Head
                    Bust
                    Body
                    Axes
                    Brain
            ->  Cursor world coordinates (self._action['showpos'])
            ->  Coordinates relative to AC (self._action['showac'])
            ->  Coordinates relative to PC (self._action['showpc'])
            ->  Coordinates relative to mid AC-PC (self._action['showacpc'])
            ->  Frame coordinates (self._action['showframe'])
            ->  ICBM coordinates (self._action['showicbm'])
            ->  Voxel value at mouse position (self._action['showvalue'])
            Colorbar position
                Left colorbar
                Right colorbar
                Top colorbar
                Bottom colorbar
            Ruler position
                Left ruler
                Right ruler
                Top ruler
                Bottom ruler
            Tools
                Distance
                Orthogonal distances
                Angle
                Box
                Text
                Remove all
                Target
                Trajectory
            Move to target
            Save capture...
            Copy capture to clipboard
        ->  Save captures from slice series... (self._action['captureseries'])
        """

        self._action['showorientation'] = QAction('Show orientation labels', self)
        self._action['showpos'] = QAction('Cursor world coordinates', self)
        self._action['showac'] = QAction('Coordinates relative to AC', self)
        self._action['showpc'] = QAction('Coordinates relative to PC', self)
        self._action['showacpc'] = QAction('Coordinates relative to mid AC-PC', self)
        self._action['showframe'] = QAction('Frame coordinates', self)
        self._action['showicbm'] = QAction('ICBM coordinates', self)
        self._action['showvalue'] = QAction('Voxel value at mouse position', self)

        self._action['showorientation'].setCheckable(True)
        self._action['showpos'].setCheckable(True)
        self._action['showac'].setCheckable(True)
        self._action['showpc'].setCheckable(True)
        self._action['showacpc'].setCheckable(True)
        self._action['showframe'].setCheckable(True)
        self._action['showicbm'].setCheckable(True)
        self._action['showvalue'].setCheckable(True)

        self._action['showorientation'].triggered.connect(
            lambda: self.setOrientationLabelsVisibility(self._action['showorientation'].isChecked()))
        self._action['showpos'].triggered.connect(
            lambda: self.setInfoPositionVisibility(self._action['showpos'].isChecked()))
        self._action['showac'].triggered.connect(
            lambda: self.setRelativeACCoordinatesVisibility(self._action['showac'].isChecked()))
        self._action['showpc'].triggered.connect(
            lambda: self.setRelativePCCoordinatesVisibility(self._action['showpc'].isChecked()))
        self._action['showacpc'].triggered.connect(
            lambda: self.setRelativeACPCCoordinatesVisibility(self._action['showacpc'].isChecked()))
        self._action['showframe'].triggered.connect(
            lambda: self.setFrameCoordinatesVisibility(self._action['showframe'].isChecked()))
        self._action['showicbm'].triggered.connect(
            lambda: self.setICBMCoordinatesVisibility(self._action['showicbm'].isChecked()))
        self._action['showvalue'].triggered.connect(
            lambda: self.setInfoValueVisibility(self._action['showvalue'].isChecked()))

        self._menuVisibility.insertAction(self._action['showmarker'], self._action['showorientation'])

        self._menuInformation.addAction(self._action['showpos'])
        self._menuInformation.addAction(self._action['showac'])
        self._menuInformation.addAction(self._action['showpc'])
        self._menuInformation.addAction(self._action['showacpc'])
        self._menuInformation.addAction(self._action['showframe'])
        self._menuInformation.addAction(self._action['showicbm'])
        self._menuInformation.addAction(self._action['showvalue'])

        self._action['axial'] = QAction('Axial', self)
        self._action['coronal'] = QAction('Coronal', self)
        self._action['sagittal'] = QAction('Sagittal', self)
        self._action['axial'].setCheckable(True)
        self._action['coronal'].setCheckable(True)
        self._action['sagittal'].setCheckable(True)
        self._action['axial'].triggered.connect(self.setAxialOrientation)
        self._action['coronal'].triggered.connect(self.setCoronalOrientation)
        self._action['sagittal'].triggered.connect(self.setSagittalOrientation)
        self._group_orient = QActionGroup(self)
        self._group_orient.setExclusive(True)
        self._group_orient.addAction(self._action['axial'])
        self._group_orient.addAction(self._action['coronal'])
        self._group_orient.addAction(self._action['sagittal'])
        self._action['axial'].setChecked(True)
        self._menuOrientation = QMenu('Orientation', self._popup)
        self._menuOrientation.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        self._menuOrientation.setWindowFlag(Qt.FramelessWindowHint, True)
        self._menuOrientation.setAttribute(Qt.WA_TranslucentBackground, True)
        self._menuOrientation.addAction(self._action['axial'])
        self._menuOrientation.addAction(self._action['coronal'])
        self._menuOrientation.addAction(self._action['sagittal'])
        self._popup.insertMenu(self._popup.actions()[1], self._menuOrientation)

        self._action['captureseries'] = QAction('Save captures from slice series...', self)
        self._action['captureseries'].triggered.connect(lambda dummy: self.saveSeriesCaptures())
        self._popup.addAction(self._action['captureseries'])

        self._initOrientationLabels()
        self._initSliceSettings()

        # Viewport tooltip

        self._tooltipstr = ('View controls:\n'
                            '\tMouse wheel to scroll through slices,\n'
                            '\tUp or Left key to display the previous slice,\n'
                            '\tDown or Right key to display the next slice,\n'
                            '\tMouseWheel + CTRL key (CMD key MacOS) to change the zoom,\n'
                            '\tUp or Left + CTRL key (CMD key MacOS) to zoom out,\n'
                            '\tDown or Right + CTRL key (CMD key MacOS) to zoom in,\n'
                            '\tLeft-click to move the cursor position,\n'
                            '\tLeft-click + CTRL key (CMD key MacOS) and drag to change the zoom,\n'
                            '\tLeft-click + ALT key and drag to move the viewpoint,\n'
                            '\tLeft-click + SHIFT key and drag to change window/level,\n'
                            '\tRight-click to show a popup menu.')
        if self._action['showtooltip'].isChecked(): self.setToolTip(self._tooltipstr)
        else: self.setToolTip('')

    """
    Private attributes

    _volumeslice    vtkImageSlice, slice actor of the volume
    _stack          vtkImageStack, stack of reference (layer 0) and overlays (layer > 0) volumes
    _scale          float, default zoom factor
    _lineh          vtkLineSource, horizontal line of the cursor
    _linev          vtkLineSource, vertical line of the cursor
    _lines          vtkPolyData, cursor
    _slicenav       bool, slice navigation enable flag
    _scale0         float, zoom factor before event start
    _mousepos0      tuple[float, float, float], mouse coordinate before event start
    _campos0        tuple[float, float, float], camera coordinate before event start
    _camfocal0      float, focal depth before event start
    _cursor0        bool, cursor visibility before event start
    _win0           tuple[float, float], mouse position of previous event
    _orient         int, plane orientation (0 axial, 1 coronal, 2 sagittal)
    _offset         int, current slice index = first slice index + offset in multiview tool
    _clipfactor     float, clipping before and after slice plane (distance = slice thickness x _clipfactor)
    """

    # Private methods

    def _initCursor(self):
        """
        Initializes the cross-shaped cursor actor.
        The cursor consists of two orthogonal lines (`_lineh` and `_linev`) combined into a single `vtkPolyData` and
        rendered by a `vtkFollower`. Currently, this method overrides superclass's implementation.
        """
        self._lineh = vtkLineSource()
        self._linev = vtkLineSource()
        self._lineh.SetPoint1(-500, 0, 1)
        self._lineh.SetPoint2(500, 0, 1)
        self._linev.SetPoint1(0, -500, 1)
        self._linev.SetPoint2(0, 500, 1)
        self._lines = vtkAppendPolyData()
        self._lines.AddInputConnection(self._lineh.GetOutputPort())
        self._lines.AddInputConnection(self._linev.GetOutputPort())
        mapper = vtkPolyDataMapper()
        mapper.SetInputConnection(self._lines.GetOutputPort())
        self._cursor = vtkFollower()
        self._cursor.SetCamera(self._renderer.GetActiveCamera())
        self._cursor.SetMapper(mapper)
        self._cursor.GetProperty().SetLineWidth(self._lwidth)
        self._cursor.GetProperty().SetColor(self._lcolor[0], self._lcolor[1], self._lcolor[2])
        self._cursor.GetProperty().SetOpacity(self._lalpha)
        self._cursor.SetVisibility(False)
        self._renderer.AddActor(self._cursor)

    def _addSlice(self, volume: SisypheVolume, alpha: float) -> vtkImageSlice:
        """
        Creates a new vtkImageSlice from a SisypheVolume.
        vtkImageSlice instances are internally added to a vtkImageStack.

        Parameters
        ----------
        volume : SisypheVolume
            volume from which to extract the slice.
        alpha : float
            opacity of the slice (0.0 to 1.0).

        Returns
        -------
        vtkImageSlice
            created vtkImageSlice actor.
        """
        mapper = vtkImageResliceMapper()
        mapper.BorderOff()
        mapper.SliceAtFocalPointOn()
        mapper.SliceFacesCameraOn()
        mapper.SetInputData(volume.getVTKImage())
        slc = vtkImageSlice()
        slc.SetMapper(mapper)
        prop = slc.GetProperty()
        prop.SetInterpolationTypeToLinear()
        # < Revision 23/10/2026
        # prop.SetLookupTable(volume.display.getVTKLUT())
        # prop.UseLookupTableScalarRangeOn()
        if not volume.isRGB():
            prop.SetLookupTable(volume.display.getVTKLUT())
            prop.UseLookupTableScalarRangeOn()
        # Revision 23/10/2026 >
        prop.SetOpacity(alpha)
        self._stack.AddImage(slc)
        return slc

    def _updateCameraOrientation(self) -> None:
        """
        Updates the camera's position and view-up vector based on the current slice orientation.
        Also updates the orientation labels displayed in the viewport.
        """
        p = self._getRoundedCoordinate(self._stack.GetMapper().GetCenter())
        p = self._getRoundedCoordinate(p)
        camera = self._renderer.GetActiveCamera()
        if self._scale is None:
            self._renderer.ResetCamera()
            self.zoomDefault()
            self._scale = camera.GetParallelScale()
            self.setCursorWorldPosition(p[0], p[1], p[2])
        if self._orient == self._DIM0:
            camera.SetViewUp(0, 1, 0)
            camera.SetPosition(p[0], p[1], -500)
            # < Revision 12/12/2024
            # title display
            # self._info['topcenter'].SetInput('\n\nA')
            self._info['topcenter'].SetInput('\n{}\nA'.format(self._title))
            # Revision 12/12/2024 >
            self._info['bottomcenter'].SetInput('P\n\n')
            self._info['leftcenter'].SetInput('L')
            self._info['rightcenter'].SetInput('R')
        elif self._orient == self._DIM1:
            camera.SetViewUp(0, 0, 1)
            camera.SetPosition(p[0], 500, p[2])
            # < Revision 12/12/2024
            # title display
            # self._info['topcenter'].SetInput('\n\nT')
            self._info['topcenter'].SetInput('\n{}\nT'.format(self._title))
            # Revision 12/12/2024 >
            self._info['bottomcenter'].SetInput('B\n\n')
            self._info['leftcenter'].SetInput('L')
            self._info['rightcenter'].SetInput('R')
        else:
            camera.SetViewUp(0, 0, 1)
            camera.SetPosition(-500, p[1], p[2])
            # < Revision 12/12/2024
            # title display
            # self._info['topcenter'].SetInput('\n\nT')
            self._info['topcenter'].SetInput('\n{}\nT'.format(self._title))
            # Revision 12/12/2024 >
            self._info['bottomcenter'].SetInput('B\n\n')
            self._info['leftcenter'].SetInput('P')
            self._info['rightcenter'].SetInput('A')
        self._setCameraFocalDepth(p, signal=False)
        self._updateRuler(signal=False)
        self._renderwindow.Render()

    def _setCameraFocalDepth(self, p: list[float] | tuple[float, float, float] | int, signal: bool = True) -> None:
        """
        Sets the camera's focal depth, effectively moving the slice plane.

        Parameters
        ----------
        p : list[float] | tuple[float, float, float] | int

            - If a list/tuple, it's the new absolute world coordinates for the focal point.
            - If an int, it's a relative step to move the focal point along the current slice normal.

        signal : bool (optional)
            If True, emits the `CursorPositionChanged` signal for synchronization (default True).
        """
        camera = self._renderer.GetActiveCamera()
        d = 2 - self._orient
        s = self._volume.getSpacing()[d]
        offset = s * self._offset
        if isinstance(p, (list, tuple)):
            # p = (x, y, z) absolute world coordinate of the vtkCamera focal point
            # no synchronization because call from initialization step or synchronization event
            p = list(p)
            if self._roundedenabled:
                p[d] = int(p[d] / s) * s + offset
            else: p[d] = p[d] + offset
            camera.SetFocalPoint(p)
            self.updateCursorDepthFromFocal()
        elif isinstance(p, int):
            f = list(camera.GetFocalPoint())
            cmax = self._volume.getSize()[d] * s + offset
            cmin = - offset
            # relative step = p * slice thickness
            f[d] += p * s
            if f[d] < cmin: f[d] = cmin
            elif f[d] > cmax: f[d] = cmax
            camera.SetFocalPoint(f)
            self.updateCursorDepthFromFocal()
            # synchronisation
            if self.isSynchronised() and signal:
                p = self.getCursorWorldPosition()
                # noinspection unresolved-references
                self.CursorPositionChanged.emit(self, p[0], p[1], p[2])
        else: raise TypeError('parameter type {} is not list, tuple or int.'.format(type(p)))
        self._updateCameraClipping()
        # Tools display
        if self._tools.count() > 0:
            for tool in self._tools:
                if isinstance(tool, (HandleWidget, LineWidget)):
                    tool.updateContourActor(self._volumeslice.GetMapper().GetSlicePlane())
        self._updateBottomRightInfo()

    def _updateCameraClipping(self) -> None:
        """
        Updates the camera's clipping range based on the slice thickness and '_clipfactor'.
        This ensures that only a specific depth around the current slice is rendered.
        """
        # clipping distance
        # near = slice distance to camera - (slice thickness * _clipfactor)
        # far = slice distance to camera + (slice thickness * _clipfactor)
        camera = self._renderer.GetActiveCamera()
        d = camera.GetDistance()
        # < Revision 17/10/2024
        # n = self._clipfactor * self.getVolume.getSpacing()[2 - self._orient]
        n = self._clipfactor * self._volume.getSpacing()[2 - self._orient]
        # Revision 17/10/2024 >
        camera.SetClippingRange(d - n, d + n)

    def _initSliceSettings(self) -> None:
        """
        Initializes slice-specific settings from the SisypheSettings instance.
        Loads user preferences for voxel value visibility, coordinate system visibility,
        and orientation label visibility.
        """
        # Settings -> actions
        # Voxel value
        v = self._settings.getFieldValue('Viewport', 'VoxelValueVisibility')
        if v is None: v = False
        self._action['showvalue'].setChecked(v)
        # World coordinates
        v = self._settings.getFieldValue('Viewport', 'CoorWorldVisibility')
        if v is None: v = True
        self._action['showpos'].setChecked(v)
        # AC relative coordinates
        v = self._settings.getFieldValue('Viewport', 'CoorACVisibility')
        if v is None: v = False
        self._action['showac'].setChecked(v)
        # PC relative coordinates
        v = self._settings.getFieldValue('Viewport', 'CoorPCVisibility')
        if v is None: v = False
        self._action['showpc'].setChecked(v)
        # Mid AC-PC coordinates
        v = self._settings.getFieldValue('Viewport', 'CoorACPCVisibility')
        if v is None: v = False
        self._action['showacpc'].setChecked(v)
        # Stereotactic frame coordinates
        v = self._settings.getFieldValue('Viewport', 'CoorFrameVisibility')
        if v is None: v = False
        self._action['showframe'].setChecked(v)
        # ICBM coordinates
        v = self._settings.getFieldValue('Viewport', 'CoorICBMVisibility')
        if v is None: v = False
        self._action['showicbm'].setChecked(v)
        # Orientation labels
        v = self._settings.getFieldValue('Viewport', 'OrientationLabelsVisibility')
        if v is None: v = False
        self._action['showorientation'].setChecked(v)

    def _initOrientationLabels(self) -> None:
        """
        Initializes the 'vtkTextActor' instances used to display orientation labels (A, P, L, R, T, B) in the viewport.
        Sets up text properties, positions, and initial visibility.
        """
        # Top
        info = self._info['topcenter']
        prop = info.GetTextProperty()
        if self._ffamily in ('Arial', 'Courier', 'Times'):
            prop.SetFontFamilyAsString(self._ffamily)
        else:
            prop.SetFontFamily(VTK_FONT_FILE)
            prop.SetFontFile(self._ffamily)
        prop.SetFontSize(self._fsize)
        prop.SetColor(self._lcolor)
        prop.SetOpacity(self._lalpha)
        prop.SetJustificationToCentered()
        prop.SetVerticalJustificationToTop()
        info.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        info.SetPosition(0.5, 0.99)
        # < Revision 12/12/2024
        # title display
        info.SetInput('\n{}\nA'.format(self._title))
        # Revision 12/12/2024 >
        info.SetVisibility(False)
        # Bottom
        info = self._info['bottomcenter']
        prop = info.GetTextProperty()
        if self._ffamily in ('Arial', 'Courier', 'Times'):
            prop.SetFontFamilyAsString(self._ffamily)
        else:
            prop.SetFontFamily(VTK_FONT_FILE)
            prop.SetFontFile(self._ffamily)
        prop.SetFontSize(self._fsize)
        prop.SetColor(self._lcolor)
        prop.SetOpacity(self._lalpha)
        prop.SetJustificationToCentered()
        prop.SetVerticalJustificationToBottom()
        info.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        info.SetPosition(0.5, 0.01)
        info.SetInput('P\n\n')
        info.SetVisibility(False)
        # Left
        info = self._info['leftcenter']
        prop = info.GetTextProperty()
        if self._ffamily in ('Arial', 'Courier', 'Times'):
            prop.SetFontFamilyAsString(self._ffamily)
        else:
            prop.SetFontFamily(VTK_FONT_FILE)
            prop.SetFontFile(self._ffamily)
        prop.SetFontSize(self._fsize)
        prop.SetColor(self._lcolor)
        prop.SetOpacity(self._lalpha)
        prop.SetJustificationToRight()
        prop.SetVerticalJustificationToCentered()
        info.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        info.SetPosition(0.95, 0.5)
        info.SetInput('L')
        info.SetVisibility(False)
        # Right
        info = self._info['rightcenter']
        prop = info.GetTextProperty()
        if self._ffamily in ('Arial', 'Courier', 'Times'):
            prop.SetFontFamilyAsString(self._ffamily)
        else:
            prop.SetFontFamily(VTK_FONT_FILE)
            prop.SetFontFile(self._ffamily)
        prop.SetFontSize(self._fsize)
        prop.SetColor(self._lcolor)
        prop.SetOpacity(self._lalpha)
        prop.SetJustificationToLeft()
        prop.SetVerticalJustificationToCentered()
        info.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        info.SetPosition(0.05, 0.5)
        info.SetInput('R')
        info.SetVisibility(False)

    # < Revision 30/07/2024
    # add _getFormattedValue method
    @classmethod
    def _getFormattedValue(cls, v: int | float | list | tuple) -> str:
        """
        Formats a numerical value (int or float) into a string.
        For floats, it attempts to use a concise decimal format, falling back to scientific notation for very small
        numbers.

        Parameters
        ----------
        v : int | float | list | tuple
            numerical value to format.

        Returns
        -------
        str
            formatted string representation of the value.
        """
        if isinstance(v, float):
            v2 = abs(v)
            if 0.0 < v2 <= 1.0:
                if v2 >= 1e-4:
                    try:
                        d = int('{:e}'.format(v2).split('-')[1])
                        f = '{:.' + str(d) + 'f}'
                    except:
                        f = '{:g}'
                else: f = '{:.1e}'
            else: f = '{:.1f}'
        else: f = '{}'
        return f.format(v)
    # Revision 30/07/2024 >

    # noinspection unresolved-references
    def _getInfoValuesText(self, p: list[float] | tuple[float, float, float]) -> str:
        """
        Generates the text string for the bottom-right information display, including voxel value and various
        coordinate systems.

        Parameters
        ----------
        p : list[float]
            world coordinates (x, y, z) of the mouse position.

        Returns
        -------
        str
            formatted text containing voxel value and coordinate information.
        """
        txt = ''
        if self._action['showvalue'].isChecked():
            x, y, z = p[0], p[1], p[2]
            s = self._volume.getSize()
            v = self._volume.getSpacing()
            x = int(x / v[0])
            y = int(y / v[1])
            z = int(z / v[2])
            if not (0 <= x < s[0]): return txt
            if not (0 <= y < s[1]): return txt
            if not (0 <= z < s[2]): return txt
            u = self._volume.getAcquisition().getUnit()
            acq = self._volume.getAcquisition()
            if u in ('No', 'None'): u = ''
            if u == '%':
                val = 'Value: {:.1f} {} '.format(self._volume[x, y, z] * 100.0, u)
            elif acq.isOT():
                if acq.isTMap():
                    if u == 't-value':
                        v = self._volume[x, y, z]
                        f = acq.getDegreesOfFreedom()
                        p = tTopvalue(v, f)
                        # < Revision 30/07/2024
                        v = self._getFormattedValue(v)
                        p = self._getFormattedValue(p)
                        # val = 't-value: {:.1f} p-value: {:.2g} '.format(v, p)
                        val = 't-value: {} p-value: {} '.format(v, p)
                        # Revision 30/07/2024 >
                    else:
                        v = self._getFormattedValue(self._volume[x, y, z])
                        val = 'Value: {} {} '.format(v, u)
                elif acq.isZMap():
                    if u == 'z-score':
                        v = self._volume[x, y, z]
                        p = zTopvalue(v)
                        # < Revision 30/07/2024
                        v = self._getFormattedValue(v)
                        p = self._getFormattedValue(p)
                        # val = 'z-score: {:.2g} p-value: {:.2g} '.format(v, p)
                        val = 'z-score: {} p-value: {} '.format(v, p)
                        # Revision 30/07/2024 >
                    else:
                        v = self._getFormattedValue(self._volume[x, y, z])
                        val = 'Value: {} {} '.format(v, u)
                else:
                    v = self._getFormattedValue(self._volume[x, y, z])
                    val = 'Value: {} {} '.format(v, u)
            elif acq.isLB():
                v = self._volume[x, y, z]
                label = self._volume.getAcquisition().getLabel(v)
                val = 'Label: {} '.format(label)
            else:
                # < Revision 30/07/2024
                if self._volume.isIntegerDatatype():
                    val = 'Value: {} {} '.format(self._volume[x, y, z], u)
                else:
                    v = self._getFormattedValue(self._volume[x, y, z])
                    val = 'Value: {} {} '.format(v, u)
                # Revision 30/07/2024 >
            txt = '\n{} voxel {} x {} x {}'.format(val, x, y, z)
        acpc = self._volume.getACPC()
        if acpc.hasACPC():
            if self._action['showac'].isChecked():
                p2 = acpc.getRelativeDistanceFromAC(p)
                txt += '\nAC reference LAT {:.1f} AP {:.1f} H {:.1f}'.format(p2[0], p2[1], p2[2])
            if self._action['showpc'].isChecked():
                # < Revision 20/10/2025
                # p2 = acpc.getACPC().getRelativeDistanceFromPC(p)
                p2 = acpc.getRelativeDistanceFromPC(p)
                # Revision 20/10/2025 >
                txt += '\nPC reference LAT {:.1f} AP {:.1f} H {:.1f}'.format(p2[0], p2[1], p2[2])
            if self._action['showacpc'].isChecked():
                # < Revision 20/10/2025
                # p2 = acpc.getRelativeDistanceFromACPC(p)
                p2 = acpc.getRelativeDistanceFromMidACPC(p)
                # Revision 20/10/2025 >
                txt += '\nMid AC-PC reference LAT {:.1f} AP {:.1f} H {:.1f}'.format(p2[0], p2[1], p2[2])
        # < Revision 31/01/2026
        # if self._action['showframe'].isVisible():
        if self._action['showframe'].isVisible() and self._action['showframe'].isChecked():
            p2 = self._volume.getLEKSELLfromWorld(p)
            txt += '\nLeksell {:.1f} x {:.1f} x {:.1f}'.format(p2[0], p2[1], p2[2])
        # if self._action['showicbm'].isVisible():
        if self._action['showicbm'].isVisible() and self._action['showicbm'].isChecked():
            p2 = self._volume.getICBMfromWorld(p, mni=True)
            txt += '\nICBM {:.1f} x {:.1f} x {:.1f}'.format(p2[0], p2[1], p2[2])
        # Revision 31/01/2026 >
        return txt

    def _updateBottomRightInfo(self) -> None:
        """
        Updates the content of the bottom-right information text actor.
        This includes mouse pointer world coordinates, voxel value, and other relevant information based on user
        settings.
        """
        if self._volume is not None:
            if self._action['showinfo'].isChecked():
                interactorstyle = self._window.GetInteractorStyle()
                p = interactorstyle.GetLastPos()
                p = list(self._getWorldFromDisplay(p[0], p[1]))
                txt = ''
                if self._action['showpos'].isChecked():
                    d = 2 - self._orient
                    p[d] = self._renderer.GetActiveCamera().GetFocalPoint()[d]
                    x, y, z = p[0], p[1], p[2]
                    xm, ym, zm = self._volume.getFieldOfView()
                    if (0 <= x <= xm) and (0 <= y <= ym) and (0 <= z <= zm):
                        o = self._volume.getOrigin()
                        x -= o[0]
                        y -= o[1]
                        z -= o[2]
                        txt = '{:.1f} x {:.1f} x {:.1f} mm'.format(x, y, z)
                txt = txt + self._getInfoValuesText(p)
                self.getBottomRightInfo().SetInput(txt)
            self._renderwindow.Render()

    # Public synchronization event methods

    def synchroniseTransformApplied(self, obj: QWidget,
                                    tx: float, ty: float, tz: float,
                                    rx: float, ry: float, rz: float) -> None:
        """
        Synchronizes the application of a transformation (translation and rotation) from another AbstractViewWidget
        instance.

        Parameters
        ----------
        obj : QWidget
            AbstractViewWidget instance that emitted the signal.
        tx : float
            translation along the X-axis.
        ty : float
            translation along the Y-axis.
        tz : float
            translation along the Z-axis.
        rx : float
            rotation around the X-axis (in degrees).
        ry : float
            rotation around the Y-axis (in degrees).
        rz : float
            rotation around the Z-axis (in degrees).
        """
        if self != obj and self.hasVolume():
            self.applyTransform(tx, ty, tz, rx, ry, rz, signal=False)

    def synchroniseCameraPositionChanged(self, obj: QWidget, x: float, y: float, z: float) -> None:
        """
        Synchronizes the camera's focal point (plane position) from another AbstractViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            AbstractViewWidget instance that emitted the signal.
        x : float
            x-coordinate of the camera's focal point.
        y : float
            y-coordinate of the camera's focal point.
        z : float
            z-coordinate of the camera's focal point.
        """
        if self != obj and self.hasVolume():
            if self.getOrientation() == obj.getOrientation():
                self.setCameraPlanePosition([x, y, z], signal=False)

    def synchroniseRenderUpdated(self, obj: QWidget) -> None:
        """
        Synchronizes a render update from another AbstractViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            AbstractViewWidget instance that emitted the signal.
        """
        if self != obj and self.hasVolume():
            self._renderwindow.Render()

    def synchronisedOpacityChanged(self, obj: QWidget, alpha: float) -> None:
        """
        Synchronizes the volume's opacity change from another AbstractViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            AbstractViewWidget instance that emitted the signal.
        alpha : float
            new opacity value (0.0 to 1.0).
        """
        if self != obj and self.hasVolume():
            self.setVolumeOpacity(alpha, signal=False)

    def synchronisedVisibilityChanged(self, obj: QWidget, v: bool) -> None:
        """
        Synchronizes the volume's visibility change from another AbstractViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            AbstractViewWidget instance that emitted the signal.
        v : bool
            True if the volume is visible, False otherwise.
        """
        if self != obj and self.hasVolume():
            self.setVolumeVisibility(v, signal=False)

    # Public methods

    # < Revision 12/12/2024
    # add setTitle method
    def setTitle(self, title: str) -> None:
        """
        Set the title attribute of the SliceViewWidget instance.
        This title is displayed in the middle of the top part of the view area, along with the current slice
        orientation. Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        title : str
            title attribute of the SliceViewWidget instance.
        """
        super().setTitle(title)
        if self._orient == self._DIM0: self._info['topcenter'].SetInput('\n{}\nA'.format(self._title))
        else: self._info['topcenter'].SetInput('\n{}\nT'.format(self._title))
    # Revision 12/12/2024 >

    def setClippingFactor(self, v: float = 2.0) -> None:
        """
        Set the clipping factor used to determine the camera's clipping range.
        The clipping range is calculated as slice thickness * _clipfactor.
        This ensures that only a specific depth around the current slice is rendered.

        Parameters
        ----------
        v : float (optional)
            new clipping factor (default 2.0).
        """
        if isinstance(v, float):
            self._clipfactor = v
            self._updateCameraClipping()
        else: raise TypeError('parameter type {} is not float.'.format(type(v)))

    def getClippingFactor(self) -> float:
        """
        Get the current clipping factor.
        The clipping range is calculated as slice thickness * _clipfactor.
        This ensures that only a specific depth around the current slice is rendered.

        Returns
        -------
        float
            current clipping factor.
        """
        return self._clipfactor

    def displayOn(self) -> None:
        """
        Shows the slice-specific display elements, including orientation labels and updates the visibility of
        information based on current settings. Currently, this method calls the superclass's implementation.
        """
        if self._volume is not None:
            # < Revision 31/07/2024
            # moving displayOn() from the end to the start
            super().displayOn()
            # Revision 31/07/2024 >
            # Info
            v = self._volume.getACPC().hasACPC()
            self._action['showac'].setVisible(v)
            self._action['showpc'].setVisible(v)
            self._action['showacpc'].setVisible(v)
            # < Revision 13/01/20206
            # self._action['showicbm'].setVisible(self._volume.hasICBMTransform() and
            #                                     self._action['showicbm'].isChecked())
            # self._action['showframe'].setVisible(self._volume.hasLEKSELLTransform() and
            #                                      self._action['showframe'].isChecked())
            self._action['showicbm'].setVisible(self._volume.hasICBMTransform())
            self._action['showframe'].setVisible(self._volume.hasLEKSELLTransform())
            # Revision 13/01/20206 >
            # Orientation labels
            self._info['topcenter'].SetVisibility(self._action['showorientation'].isChecked())
            self._info['leftcenter'].SetVisibility(self._action['showorientation'].isChecked())
            self._info['rightcenter'].SetVisibility(self._action['showorientation'].isChecked())
            self._info['bottomcenter'].SetVisibility(self._action['showorientation'].isChecked())

    def displayOff(self) -> None:
        """
        Hide the slice-specific display elements.
        Currently, this method calls the superclass's implementation.
        """
        # < Revision 31/07/2024
        # moving displayOff() from the end to the start
        super().displayOff()
        self._info['topcenter'].SetVisibility(False)
        self._info['leftcenter'].SetVisibility(False)
        self._info['rightcenter'].SetVisibility(False)
        self._info['bottomcenter'].SetVisibility(False)
        # Ruler
        self._ruler.SetVisibility(False)

    def getPopupOrientation(self) -> QMenu:
        """
        Get the 'Orientation' submenu of the popup menu.

        Returns
        -------
        QMenu
            'Orientation' submenu.
        """
        return self._menuOrientation

    def popupOrientationEnabled(self) -> None:
        """
        Enable the 'Orientation' submenu in the popup menu.
        """
        # noinspection unresolved-references
        self._menuOrientation.menuAction().setVisible(True)

    def popupOrientationDisabled(self) -> None:
        """
        Disable the 'Orientation' submenu in the popup menu.
        """
        # noinspection unresolved-references
        self._menuOrientation.menuAction().setVisible(False)

    def setVolume(self, volume: SisypheVolume) -> None:
        """
        Set the SisypheVolume to be displayed in the widget.
        Initializes the VTK image stack and slice actor, and updates the camera orientation.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        volume : SisypheVolume
            Sisyphevolume to display.
        """
        super().setVolume(volume)
        if self._stack is not None:
            self._renderer.RemoveActor(self._stack)
            del self._stack
            del self._volumeslice
            self._scale = None
            self._volumeslice = None
        self._stack = vtkImageStack()
        self._stack.SetActiveLayer(0)
        self._volumeslice = self._addSlice(volume, 1.0)
        self._volumeslice.GetProperty().SetLayerNumber(0)
        self._renderer.AddViewProp(self._stack)
        self._stack.VisibilityOn()
        self._updateCameraOrientation()
        p = self._renderer.GetActiveCamera().GetFocalPoint()
        # < Revision 24/07/2025
        # self.setCursorWorldPosition(p[0], p[1], p[2])
        self.setCursorWorldPosition(p[0], p[1], p[2], False)
        # < Revision 24/07/2025
        self._renderwindow.Render()

    # < Revision 18/10/2024
    # add replaceVolume method
    def replaceVolume(self, volume: SisypheVolume) -> None:
        """
        Replace the current displayed SisypheVolume with a new one, preserving display properties if the new volume has
        the same dimensions.

        Parameters
        ----------
        volume : SisypheVolume
            new SisypheVolume to display.
        """
        if self.hasVolume():
            if volume.hasSameSize(self._volume):
                # Copy previous display properties
                alpha = self.getVolumeOpacity()
                v = self.getVolumeVisibility()
                self._stack.VisibilityOff()
                self._stack.RemoveImage(self._volumeslice)
                self._volume = volume
                self._volumeslice = self._addSlice(volume, 1.0)
                self._volumeslice.GetProperty().SetLayerNumber(0)
                self._stack.VisibilityOn()
                # Restore display properties
                self.setVolumeOpacity(alpha, signal=False)
                self.setVolumeVisibility(v, signal=False)
                # < Revision 08/06/2026
                self._initInfoLabels()
                if self._action['showinfo'].isChecked():
                    self._info['topleft'].SetVisibility(True)
                    self._info['topright'].SetVisibility(True)
                    self._info['bottomleft'].SetVisibility(True)
                    self._info['bottomright'].SetVisibility(True)
                # Revision 08/06/2026 >
                self._renderwindow.Render()
            else: raise ValueError('Invalid volume size.')
    # Revision 18/10/2024

    def removeVolume(self) -> None:
        """
        Remove the currently displayed volume from the slice view.
        Clears the VTK image stack and slice actor.
        Currently, this method calls the superclass's implementation.
        """
        if self.hasVolume():
            if self._stack is not None:
                self._renderer.RemoveActor(self._stack)
                del self._stack
                del self._volumeslice
                self._stack = None
                self._volumeslice = None
        super().removeVolume()

    def setVolumeOpacity(self, alpha: float, signal: bool = True) -> None:
        """
        Set the opacity of the displayed SisypheVolume.

        Parameters
        ----------
        alpha : float
            new opacity value (0.0 to 1.0).
        signal : bool (optional)
            If True, emits the OpacityChanged signal for synchronization (default True).
        """
        if isinstance(alpha, float):
            if self.hasVolume():
                self._volumeslice.GetProperty().SetOpacity(alpha)
                if signal:
                    # noinspection PyUnresolvedReferences
                    self.OpacityChanged.emit(self, alpha)
            else: raise AttributeError('No volume')
        else: raise TypeError('parameter type {} is not float.'.format(type(alpha)))

    def getVolumeOpacity(self) -> float:
        """
        Gets the current opacity of the displayed SisypheVolume.

        Returns
        -------
        float
            current opacity value (0.0 to 1.0).
        """
        # < Revision 13/10/2024
        # bugfix no return value
        # if self.hasVolume(): self._volumeslice.GetProperty().GetOpacity()
        if self.hasVolume(): return self._volumeslice.GetProperty().GetOpacity()
        # Revision 13/10/2024 >
        else: raise AttributeError('No volume')

    def setVolumeVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Set the visibility of the displayed SisypheVolume.

        Parameters
        ----------
        v : bool
            True to make the SisypheVolume visible, False to hide it.
        signal : bool, optional
            If True, emits the VisibilityChanged signal for synchronization (default True).
        """
        # < Revision 28/10/2024
        # bugfix, vtk GetVisibility method returns int, not bool
        if isinstance(v, int): v = v > 0
        # Revision 28/10/2024 >
        if isinstance(v, bool):
            if self.hasVolume():
                self._volumeslice.SetVisibility(v)
                if signal:
                    # noinspection PyUnresolvedReferences
                    self.VisibilityChanged.emit(self, v)
            else: raise AttributeError('No volume')
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setVolumeVisibilityOn(self) -> None:
        """
        Show the displayed SisypheVolume visible.
        """
        self.setVolumeVisibility(True)

    def setVolumeVisibilityOff(self) -> None:
        """
        Hide the displayed SisypheVolume.
        """
        self.setVolumeVisibility(False)

    def getVolumeVisibility(self) -> bool:
        """
        Get the current visibility state of the displayed SisypheVolume.

        Returns
        -------
        bool
            True if the volume is visible, False otherwise.
        """
        # < Revision 13/10/2024
        # bugfix
        # if self.hasVolume(): return self._volumeslice.GetProperty().GetVisibility()
        if self.hasVolume(): return self._volumeslice.GetVisibility()
        # Revision 13/10/2024 >
        else: raise AttributeError('No volume')

    def applyTransformToVolume(self,
                               tx: float, ty: float, tz: float,
                               rx: float, ry: float, rz: float,
                               signal: bool = True) -> None:
        """
        Applies a rigid transformation (translation and rotation) to the displayed SisypheVolume.

        Parameters
        ----------
        tx : float
            translation along the X-axis.
        ty : float
            translation along the Y-axis.
        tz : float
            translation along the Z-axis.
        rx : float
            rotation around the X-axis (in degrees).
        ry : float
            rotation around the Y-axis (in degrees).
        rz : float
            rotation around the Z-axis (in degrees).
        signal : bool (optional)
            If True, emits the `TransformApplied` signal for synchronization (default to True).
        """
        if self.hasVolume():
            self._volumeslice.SetOrigin(self._volume.getCenter())
            self._volumeslice.SetPosition(tx, ty, tz)
            self._volumeslice.SetOrientation(rx, ry, rz)
            self._volume.getVTKImage().Modified()
            self._renderwindow.Render()
            if signal:
                # noinspection PyUnresolvedReferences
                self.TransformApplied.emit(self, tx, ty, tz, rx, ry, rz)

    def setAxialOrientation(self) -> None:
        """
        Set the slice orientation to Axial.
        """
        if self._volume.getOrientation() == self._AXIAL: self.setDim0Orientation()
        elif self._volume.getOrientation() == self._CORONAL: self.setDim1Orientation()
        else: self.setDim2Orientation()
        self._action['axial'].setChecked(True)

    def setCoronalOrientation(self) -> None:
        """
        Set the slice orientation to Coronal.
        """
        if self._volume.getOrientation() == self._AXIAL: self.setDim1Orientation()
        elif self._volume.getOrientation() == self._CORONAL: self.setDim0Orientation()
        else: self.setDim2Orientation()
        self._action['coronal'].setChecked(True)

    def setSagittalOrientation(self) -> None:
        """
        Set the slice orientation to Sagittal.
        """
        if self._volume.getOrientation() == self._AXIAL: self.setDim2Orientation()
        elif self._volume.getOrientation() == self._CORONAL: self.setDim1Orientation()
        else: self.setDim0Orientation()
        self._action['sagittal'].setChecked(True)

    def setDim0Orientation(self) -> None:
        """
        Set the slice orientation to the first dimension (DIM0).
        """
        self._orient = self._DIM0
        self._updateCameraOrientation()

    def setDim1Orientation(self) -> None:
        """
        Set the slice orientation to the second dimension (DIM1).
        """
        self._orient = self._DIM1
        self._updateCameraOrientation()

    def setDim2Orientation(self) -> None:
        """
        Set the slice orientation to the third dimension (DIM2).
        """
        self._orient = self._DIM2
        self._updateCameraOrientation()

    def setOrientation(self, orient: int) -> None:
        """
        Set the slice orientation to a specific dimension.

        Parameters
        ----------
        orient : int
            dimension to set as orientation (0 for DIM0, 1 for DIM1, 2 for DIM2).
        """
        if isinstance(orient, int):
            if 0 <= orient < 3:
                self._orient = orient
                if orient == 0: self._action['axial'].setChecked(True)
                elif orient == 1: self._action['coronal'].setChecked(True)
                else: self._action['sagittal'].setChecked(True)
                self._updateCameraOrientation()
            else: raise ValueError('parameter value is out of range.')
        else: raise TypeError('parameter type {} is not int.'.format(type(orient)))

    def getOrientation(self) -> int:
        """
        Get the current slice orientation (0 for DIM0, 1 for DIM1, 2 for DIM2).

        Returns
        -------
        int
             current slice orientation.
        """
        return self._orient

    def getOrientationAsString(self) -> str:
        """
        Get the current slice orientation as a descriptive string (e.g., 'axial', 'coronal', 'sagittal').
        The mapping depends on the original orientation of the loaded volume.

        Returns
        -------
        str
            current slice orientation as a string.
        """
        if self._volume.getOrientation() == self._AXIAL:
            if self._orient == self._DIM0: return 'axial'
            elif self._orient == self._DIM1: return 'coronal'
            else: return 'sagittal'
        elif self._volume.getOrientation() == self._CORONAL:
            if self._orient == self._DIM0: return 'coronal'
            elif self._orient == self._DIM1: return 'axial'
            else: return 'sagittal'
        else:
            if self._orient == self._DIM0: return 'sagittal'
            elif self._orient == self._DIM1: return 'axial'
            else: return 'coronal'

    def isCurrentOrientationIsotropic(self, tol: float = 0.25) -> bool:
        """
        Check if the current slice orientation has approximately isotropic pixel spacing.

        Parameters
        ----------
        tol : float (optional)
            Tolerance for checking isotropy (default 0.25).

        Returns
        -------
        bool
            True if the current orientation is isotropic within the given tolerance, False otherwise.
        """
        if isinstance(tol, float):
            tolsup = 1 + tol
            tolinf = 1 - tol
            s = self._volume.getSpacing()
            if self._orient == self._DIM0: return tolinf <= (s[1] / s[0]) <= tolsup
            elif self._orient == self._DIM1: return tolinf <= (s[2] / s[0]) <= tolsup
            else: return tolinf <= (s[1] / s[2]) <= tolsup
        else: raise TypeError('parameter functype is not float.')

    def setCameraPlanePosition(self, p: list[float] | tuple[float, float, float], signal: bool = True) -> None:
        """
        Set the camera's position and focal point, effectively moving the slice plane to a new world coordinate.

        Parameters
        ----------
        p : list[float] | tuple[float, float, float]
            new world coordinates (x, y, z) for the camera's focal point.
        signal : bool, optional
            If True, emits the CameraPositionChanged signal for synchronization (default True).
        """
        if isinstance(p, (list, tuple)):
            camera = self._renderer.GetActiveCamera()
            s = self._volume.getSpacing()
            c = list(camera.GetPosition())
            f = list(camera.GetFocalPoint())
            if self._orient == self._DIM0:
                # c[0] = f[0] = round(p[0] / s[0]) * s[0]
                # c[1] = f[1] = round(p[1] / s[1]) * s[1]
                c[0] = f[0] = int(p[0] / s[0]) * s[0]
                c[1] = f[1] = int(p[1] / s[1]) * s[1]
            elif self._orient == self._DIM1:
                # c[0] = f[0] = round(p[0] / s[0]) * s[0]
                # c[2] = f[2] = round(p[2] / s[2]) * s[2]
                c[0] = f[0] = int(p[0] / s[0]) * s[0]
                c[2] = f[2] = int(p[2] / s[2]) * s[2]
            else:
                # c[1] = f[1] = round(p[1] / s[1]) * s[1]
                # c[2] = f[2] = round(p[2] / s[2]) * s[2]
                c[1] = f[1] = int(p[1] / s[1]) * s[1]
                c[2] = f[2] = int(p[2] / s[2]) * s[2]
            camera.SetPosition(c)
            camera.SetFocalPoint(f)
            self._updateBottomRightInfo()
            # synchronisation
            if self.isSynchronised() and signal:
                # noinspection PyUnresolvedReferences
                self.CameraPositionChanged.emit(self, p[0], p[1], p[2])
        else: raise TypeError('parameter type {} is not list or tuple.'.format(type(p)))

    def setDefaultCursorPosition(self) -> None:
        """
        Set the cross-shaped cursor's world position to the current camera's focal point.
        """
        p = self._renderer.GetActiveCamera().GetFocalPoint()
        self.setCursorWorldPosition(p[0], p[1], p[2])

    def setCursorFromDisplayPosition(self, x: float, y: float)  -> None:
        """
        Set the cross-shaped cursor's world position based on 2D display coordinates.
        The depth of the cursor is aligned with the current slice plane.

        Parameters
        ----------
        x : float
            x-coordinate in display pixels.
        y : float
            y-coordinate in display pixels.
        """
        p = list(self._getWorldFromDisplay(x, y))
        f = self._renderer.GetActiveCamera().GetFocalPoint()
        d = 2 - self._orient
        s = self._volume.getSpacing()[d]
        offset = self._offset * s
        p[d] = f[d] - offset
        p = self._getRoundedCoordinate(p)
        # cursor depth = focal depth - offset
        self.setCursorWorldPosition(p[0], p[1], p[2], signal=False)
        # self._cursor.SetPosition(p)
        self._renderwindow.Render()

    def setCursorWorldPosition(self, x: float, y: float, z: float, signal: bool = True) -> None:
        """
        Set the 3D world position of the cross-shaped cursor and updates the camera's focal depth to match the cursor's
        depth along the current slice normal. Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        x : float
            world X-coordinate.
        y : float
            world Y-coordinate.
        z : float
            world Z-coordinate.
        signal : bool, optional
            If True, emits the CursorPositionChanged signal for synchronization (default True).
        """
        if self._volume is not None:
            super().setCursorWorldPosition(x, y, z, signal)
            p = self.getCursorWorldPosition()  # Rounded coordinates
            f = list(self._renderer.GetActiveCamera().GetFocalPoint())
            d = 2 - self._orient
            f[d] = p[d]
            self._setCameraFocalDepth(f, signal=False)

    def updateCursorDepthFromFocal(self) -> None:
        """
        Update the depth of the cross-shaped cursor to match the camera's focal depth, adjusted by any multi-view
        offset.
        """
        p = list(self._cursor.GetPosition())
        f = self._renderer.GetActiveCamera().GetFocalPoint()
        d = 2 - self._orient
        s = self._volume.getSpacing()[d]
        offset = self._offset * s
        p[d] = f[d] - offset
        self._cursor.SetPosition(p)  # cursor depth = focal depth - offset

    def setCursorVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Set the visibility of the cross-shaped cursor. If an offset is applied (multi-view mode), the cursor is always
        hidden. Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        v : bool
            True to make the cursor visible, False to hide it.
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (defaults True).
        """
        if self._offset > 0: v = False
        super().setCursorVisibility(v, signal)

    def setOrientationLabelsVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Set the visibility of the orientation labels (A, P, L, R, T, B) in the viewport.

        Parameters
        ----------
        v : bool
            True to make the labels visible, False to hide them.
        signal : bool (optional)
            If True, emits the `ViewMethodCalled` signal for synchronization (default True).
        """
        if isinstance(v, bool):
            self._info['topcenter'].SetVisibility(v)
            self._info['leftcenter'].SetVisibility(v)
            self._info['rightcenter'].SetVisibility(v)
            self._info['bottomcenter'].SetVisibility(v)
            self._action['showorientation'].setChecked(v)
            self._renderwindow.Render()
            if signal:
                # noinspection unresolved-references
                self.ViewMethodCalled.emit(self, 'setOrientationLabelsVisibility', v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setOrientationLabelsVisibilityOn(self, signal: bool = True) -> None:
        """
        Make the orientation labels visible.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setOrientationLabelsVisibility(True, signal)

    def setOrientationLabelsVisibilityOff(self, signal: bool = True) -> None:
        """
        Hide the orientation labels.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setOrientationLabelsVisibility(False, signal)

    def getOrientationLabelsVisibility(self) -> bool:
        """
        Get the current visibility state of the orientation labels.

        Returns
        -------
        bool
            True if the labels are visible, False otherwise.
        """
        return self._action['showorientation'].isChecked()

    # < Revision 03/12/2024
    # override setColorbarVisibility method to display volume unit
    def setColorbarVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Sets the visibility of the colorbar and updates its title with the SisypheVolume's unit.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        v : bool
            True to show the colorbar, False to hide it.
        signal : bool, optional
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        unit = ''
        if self._volume is not None:
            if self._volume.acquisition.hasUnit():
                unit = self._volume.acquisition.getUnit()
        self._colorbar.SetTitle(unit)
        super().setColorbarVisibility(v, signal)
    # Revision 03/12/2024 >

    def setInfoValueVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Set the visibility of the voxel value information in the bottom-right information display.

        Parameters
        ----------
        v : bool
            True to show the voxel value, False to hide it.
        signal : bool, optional
            If True, emits the ViewMethodCalled signal for synchronization (default to True).
        """
        if isinstance(v, bool):
            self._action['showvalue'].setChecked(v)
            self._updateBottomRightInfo()
            if signal:
                # noinspection unresolved-references
                self.ViewMethodCalled.emit(self, 'setInfoValueVisibility', v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setInfoValueVisibilityOn(self, signal: bool = True) -> None:
        """
        Make the voxel value information visible.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setInfoValueVisibility(True, signal)

    def setInfoValueVisibilityOff(self, signal: bool = True) -> None:
        """
        Hide the voxel value information.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setInfoValueVisibility(False, signal)

    def getInfoValueVisibility(self) -> bool:
        """
        Get the current visibility state of the voxel value information.

        Returns
        -------
        bool
            True if voxel value is visible, False otherwise.
        """
        return self._action['showvalue'].isChecked()

    def setInfoPositionVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Sets the visibility of the mouse pointer world coordinates in the bottom-right information display.

        Parameters
        ----------
        v : bool
            True to show the coordinates, False to hide them.
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        if isinstance(v, bool):
            self._action['showpos'].setChecked(v)
            self._updateBottomRightInfo()
            if signal:
                # noinspection unresolved-references
                self.ViewMethodCalled.emit(self, 'setInfoPositionVisibility', v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setInfoPositionVisibilityOn(self, signal: bool = True) -> None:
        """
        Make the mouse pointer world coordinates visible.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setInfoVisibility(True, signal)

    def setInfoPositionVisibilityOff(self, signal: bool = True) -> None:
        """
        Hide the mouse pointer world coordinates.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the `ViewMethodCalled` signal for synchronization (default True).
        """
        self.setInfoVisibility(False, signal)

    def getInfoPositionVisibility(self) -> bool:
        """
        Get the current visibility state of the mouse pointer world coordinates.

        Returns
        -------
        bool
            True if coordinates are visible, False otherwise.
        """
        return self._action['showpos'].isChecked()

    def setRelativeACCoordinatesVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Set the visibility of coordinates relative to the Anterior Commissure (AC) in the bottom-right information
        display.

        Parameters
        ----------
        v : bool
            True to show the AC-relative coordinates, False to hide them.
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        if isinstance(v, bool):
            self._action['showac'].setChecked(v)
            self._updateBottomRightInfo()
            if signal:
                # noinspection unresolved-references
                self.ViewMethodCalled.emit(self, 'setRelativeACCoordinatesVisibility', v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setRelativeACCoordinatesVisibilityOn(self, signal: bool = True) -> None:
        """
        Make the AC-relative coordinates visible.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setRelativeACCoordinatesVisibility(True, signal)

    def setRelativeACCoordinatesVisibilityOff(self, signal: bool = True) -> None:
        """
        Hide the AC-relative coordinates.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (defaults True).
        """
        self.setRelativeACCoordinatesVisibility(False, signal)

    def getRelativeACCoordinatesVisibility(self) -> bool:
        """
        Get the current visibility state of the AC-relative coordinates.

        Returns
        -------
        bool
            True if AC-relative coordinates are visible, False otherwise.
        """
        return self._action['showac'].isChecked()

    def setRelativePCCoordinatesVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Set the visibility of coordinates relative to the Posterior Commissure (PC) in the bottom-right information
        display.

        Parameters
        ----------
        v : bool
            True to show the PC-relative coordinates, False to hide them.
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        if isinstance(v, bool):
            self._action['showpc'].setChecked(v)
            self._updateBottomRightInfo()
            if signal:
                # noinspection unresolved-references
                self.ViewMethodCalled.emit(self, 'setRelativePCCoordinatesVisibility', v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setRelativePCCoordinatesVisibilityOn(self, signal: bool = True) -> None:
        """
        Make the PC-relative coordinates visible.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setRelativePCCoordinatesVisibility(True, signal)

    def setRelativePCCoordinatesVisibilityOff(self, signal: bool = True) -> None:
        """
        Hide the PC-relative coordinates.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (defaults True).
        """
        self.setRelativePCCoordinatesVisibility(False, signal)

    def getRelativePCCoordinatesVisibility(self) -> bool:
        """
        Get the current visibility state of the PC-relative coordinates.

        Returns
        -------
        bool
            True if PC-relative coordinates are visible, False otherwise.
        """
        return self._action['showpc'].isChecked()

    def setRelativeACPCCoordinatesVisibility(self, v, signal: bool = True) -> None:
        """
        Set the visibility of coordinates relative to the mid AC-PC point in the bottom-right information
        display.

        Parameters
        ----------
        v : bool
            True to show themid AC-PC point relative coordinates, False to hide them.
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        if isinstance(v, bool):
            self._action['showacpc'].setChecked(v)
            self._updateBottomRightInfo()
            if signal:
                # noinspection unresolved-references
                self.ViewMethodCalled.emit(self, 'setRelativeACPCCoordinatesVisibility', v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setRelativeACPCCoordinatesVisibilityOn(self, signal: bool = True) -> None:
        """
        Make the mid AC-PC point relative coordinates visible.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setRelativeACPCCoordinatesVisibility(True, signal)

    def setRelativeACPCCoordinatesVisibilityOff(self, signal: bool = True) -> None:
        """
        Hide the mid AC-PC point relative coordinates.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (defaults True).
        """
        self.setRelativeACPCCoordinatesVisibility(False, signal)

    def getRelativeACPCCoordinatesVisibility(self) -> bool:
        """
        Get the current visibility state of the mid AC-PC point relative coordinates.

        Returns
        -------
        bool
            True if mid AC-PC point relative coordinates are visible, False otherwise.
        """
        return self._action['showacpc'].isChecked()

    def setFrameCoordinatesVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Set the visibility of stereotactic frame coordinates (e.g., Leksell) in the bottom-right information display.

        Parameters
        ----------
        v : bool
            True to show the frame coordinates, False to hide them.
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        if isinstance(v, bool):
            self._action['showframe'].setChecked(v)
            self._updateBottomRightInfo()
            if signal:
                # noinspection unresolved-references
                self.ViewMethodCalled.emit(self, 'setFrameCoordinatesVisibility', v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setFrameCoordinatesVisibilityOn(self, signal: bool = True) -> None:
        """
        Make the stereotactic frame coordinates visible.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setFrameCoordinatesVisibility(True, signal)

    def setFrameCoordinatesVisibilityOff(self, signal: bool =True) -> None:
        """
        Hide the stereotactic frame coordinates.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setFrameCoordinatesVisibility(False, signal)

    def getFrameCoordinatesVisibility(self) -> bool:
        """
        Get the current visibility state of the stereotactic frame coordinates.

        Returns
        -------
        bool
            True if frame coordinates are visible, False otherwise.
        """
        return self._action['showframe'].isChecked()

    def setICBMCoordinatesVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Sets the visibility of ICBM space coordinates in the bottom-right information display.

        Parameters
        ----------
        v : bool
            True to show the ICBM coordinates, False to hide them.
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        if isinstance(v, bool):
            self._action['showicbm'].setChecked(v)
            self._updateBottomRightInfo()
            if signal:
                # noinspection unresolved-references
                self.ViewMethodCalled.emit(self, 'setICBMCoordinatesVisibility', v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setICBMCoordinatesVisibilityOn(self, signal: bool = True) -> None:
        """
        Make the ICBM coordinates visible.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (defaults True).
        """
        self.setICBMCoordinatesVisibility(True, signal)

    def setICBMCoordinatesVisibilityOff(self, signal: bool = True) -> None:
        """
        Hide the ICBM coordinates.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (defaults True).
        """
        self.setICBMCoordinatesVisibility(False, signal)

    def getICBMCoordinatesVisibility(self) -> bool:
        """
        Get the current visibility state of the ICBM coordinates.

        Returns
        -------
        bool
            True if ICBM coordinates are visible, False otherwise.
        """
        return self._action['showicbm'].isChecked()

    def setOffset(self, v: int = 0) -> None:
        """
        Sets the offset for multi-view display, which determines the current slice index relative to the first slice in
        a series. If the offset is non-zero, the cursor visibility is turned off.

        Parameters
        ----------
        v : int (optional)
            new offset value (default 0, no offset).
        """
        if isinstance(v, int):
            self._offset = v
            if self._offset != 0:
                self.setCursorVisibilityOff()
        else: raise TypeError('parameter type {} is not int.'.format(type(v)))

    def getOffset(self) -> int:
        """
        Get the current offset for multi-view display, which determines the current slice index relative to the first
        slice in a series. If the offset is non-zero, the cursor visibility is turned off.

        Returns
        -------
        int
            current offset value.
        """
        return self._offset

    def sliceMinus(self) -> None:
        """
        Navigate to the previous slice in the SisypheVolume, if slice navigation is enabled.
        Currently, this method calls the superclass's implementation.
        """
        if self._slicenav: self._setCameraFocalDepth(-1)

    def slicePlus(self) -> None:
        """
        Navigate to the next slice in the SisypheVolume, if slice navigation is enabled.
        Currently, this method calls the superclass's implementation.
        """
        if self._slicenav: self._setCameraFocalDepth(1)

    def setSliceNavigationEnabled(self) -> None:
        """
        Enable slice navigation using mouse wheel or keyboard.
        """
        self._slicenav = True

    def setSliceNavigationDisabled(self) -> None:
        """
        Disable slice navigation using mouse wheel or keyboard.
        """
        self._slicenav = False

    def isSliceNavigationEnabled(self) -> bool:
        """
        Check if slice navigation is currently enabled.

        Returns
        -------
        bool
            True if slice navigation is enabled, False otherwise.
        """
        return self._slicenav is True

    def getVtkImageSliceVolume(self) -> vtkImageSlice:
        """
        Get the vtkImageSlice actor representing the current SisypheVolume slice.

        Returns
        -------
        vtkImageSlice
            vtkImageSlice actor.
        """
        return self._volumeslice

    def getVtkPlane(self) ->  vtkPlane:
        """
        Get the vtkPlane instance that defines the current slice plane.

        Returns
        -------
        vtkPlane
            current slice plane.
        """
        return self._volumeslice.GetMapper().GetSlicePlane()

    def getDistanceFromSliceToPoint(self, p: list[float] | tuple[float, float, float]) -> float:
        """
        Calculate the signed distance from the current slice plane to a given 3D world point.

        Parameters
        ----------
        p : list[float] | tuple[float, float, float]
            3D world coordinates (x, y, z) of the point.

        Returns
        -------
        float
            signed distance from the slice plane to the point.
        """
        if isinstance(p, (list, tuple)):
            if len(p) == 3 and all([isinstance(i, float) for i in p]):
                plane = self.getVtkPlane()
                return plane.DistanceToPlane(p)
            else: raise TypeError('invalid list/tuple item count or item type is not float.')
        else: raise TypeError('parameter type {} is not list or tuple.'.format(type(p)))

    def getDistanceFromSliceToTool(self, key: int | str | HandleWidget |LineWidget) -> list[float]:
        """
        Calculate the signed distance from the current slice plane to the position(s) of a given tool.

        Parameters
        ----------
        key : int | str | HandleWidget | LineWidget
            tool to measure distance to, identified by index, name, or instance.

        Returns
        -------
        list[float]

            - A list of signed distances.
            - For HandleWidget, it's a single distance.
            - For LineWidget, it's distances to both its start and end points.
        """
        r = list()
        if isinstance(key, (int, str)):
            if key in self._tools:
                key = self._tools[key]
        if isinstance(key, (HandleWidget, LineWidget)):
            plane = self.getVtkPlane()
            if isinstance(key, HandleWidget):
                r.append(plane.DistanceToPlane(key.getPosition()))
            elif isinstance(key, LineWidget):
                r.append(plane.DistanceToPlane(key.getPosition1()))
                r.append(plane.DistanceToPlane(key.getPosition2()))
        return r

    def saveSeriesCaptures(self, step: int = 2, folder: str = '') -> None:
        """
        Saves a series of slice captures from the current SisypheVolume along the current orientation.
        The captures are saved to a user-specified directory, with each slice saved as an image file.

        Parameters
        ----------
        step : int (optional)
            step size (in number of slices) between consecutive captures (default 2).
        folder : str (optional)
            save directory
        """
        if self.hasVolume():
            title = 'Save all slices capture'
            if not exists(splitext(folder)[0]):
                name = QFileDialog.getSaveFileName(self, caption=title, directory=getcwd(),
                                                   filter='BMP (*.bmp);;JPG (*.jpg);;PNG (*.png);;TIFF (*.tiff)',
                                                   initialFilter='JPG (*.jpg)')[0]
            else:
                name = folder
                if splitext(folder)[1] == '': name += '.jpg'
            if name != '':
                name = abspath(name)
                chdir(dirname(name))
                # Create directory
                path, ext = splitext(name)
                if not exists(path): mkdir(path)
                # Number of slices to capture
                d = 2 - self._orient
                step = step * self._volume.getSpacing()[d]
                offset = self._offset * self._volume.getSpacing()[d]
                fov = self._volume.getFieldOfView()
                n = int(fov[d] // step)
                name = basename(path)
                w = {'.bmp': vtkBMPWriter(), '.jpg': vtkJPEGWriter(),
                     '.png': vtkPNGWriter(), '.tiff': vtkTIFFWriter()}
                w = w[ext]
                wait = DialogWait(title, title, progress=True, progressmin=0, progressmax=n)
                wait.open()
                camera = self._renderer.GetActiveCamera()
                f0 = list(camera.GetFocalPoint())
                try:
                    i: cython.int
                    for i in range(0, n-1):
                        # Display current slice
                        f = list(camera.GetFocalPoint())
                        f[d] = - offset + i * step
                        self._setCameraFocalDepth(f)
                        # Get current slice capture
                        suffix = '00{}'.format(i)[-3:]
                        slicename = join(path, '{}_{}{}'.format(name, suffix, ext))
                        wait.setInformationText('Save {} capture.'.format(basename(slicename)))
                        wait.incCurrentProgressValue()
                        c = vtkWindowToImageFilter()
                        c.SetInput(self._renderwindow)
                        # Save current slice capture
                        w.SetInputConnection(c.GetOutputPort())
                        w.SetFileName(slicename)
                        w.Write()
                except Exception as err:
                    messageBox(self, title=title, text='{}'.format(err))
                finally:
                    wait.close()
                    self._setCameraFocalDepth(f0)

    # Private vtk event methods

    def _onWheelForwardEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles the mouse wheel forward VTK event.
        Zooms out if Ctrl key is pressed, otherwise navigates to the previous slice.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (MouseWheelForwardEvent).
        """
        super()._onWheelForwardEvent(obj, evt_name)
        if self.hasVolume():
            # if interactorstyle.GetKeySym() == 'Control_L': self.zoomOut()
            if self._interactor.GetControlKey(): self.zoomOut()
            else: self.sliceMinus()

    def _onWheelBackwardEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles the mouse wheel backward VTK event.
        Zooms in if Ctrl key is pressed, otherwise navigates to the next slice.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event 'MouseWheelBackwardEvent'.
        """
        super()._onWheelBackwardEvent(obj, evt_name)
        if self.hasVolume():
            # interactorstyle = self._window.GetInteractorStyle()
            # if interactorstyle.GetKeySym() == 'Control_L': self.zoomIn()
            if self._interactor.GetControlKey(): self.zoomIn()
            else: self.slicePlus()

    # noinspection unresolved-references
    def _onLeftPressEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles the left mouse button press VTK event.
        Manages zoom, pan, windowing, and cursor position updates based on modifier keys.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (LeftButtonPressEvent).
        """
        super()._onLeftPressEvent(obj, evt_name)
        if self.hasVolume():
            interactorstyle = self._window.GetInteractorStyle()
            self._mousepos0 = interactorstyle.GetLastPos()
            # Zoom, Control Key (Cmd key on macOS)
            if self._interactor.GetControlKey() or self.getZoomFlag():
                self._scale0 = self._renderer.GetActiveCamera().GetParallelScale()
            # Pan, Alt Key
            elif self._interactor.GetKeySym() == 'Alt_L' or self.getMoveFlag():
                self._camfocal0 = self._renderer.GetActiveCamera().GetFocalPoint()
                self._campos0 = self._renderer.GetActiveCamera().GetPosition()
                self.setCentralCrossVisibilityOn()
                self._cursor0 = self.getCursorVisibility()
                self.setCursorVisibilityOff()
                self._renderwindow.SetCurrentCursor(VTK_CURSOR_HAND)
            # Windowing, Shift Key
            elif self._interactor.GetShiftKey() or self.getLevelFlag():
                self._cursor0 = self.getCursorVisibility()
                self.setCursorVisibilityOff()
                self._win0 = interactorstyle.GetLastPos()
            else:
                # Update cursor position
                self.setCursorFromDisplayPosition(self._mousepos0[0], self._mousepos0[1])
                p = self.getCursorWorldPosition()
                self.CursorPositionChanged.emit(self, p[0], p[1], p[2])  # 3D position corrected by offset
            # Display information
            self._updateBottomRightInfo()

    def _onMiddlePressEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles the middle mouse button press VTK event.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (MiddleButtonPressEvent).
        """
        super()._onMiddlePressEvent(obj, evt_name)

    # noinspection unresolved-references
    def _onMouseMoveEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles the mouse move VTK event.
        Performs zoom, pan, or windowing operations if a button is pressed and modifier keys are active. Updates cursor
        position and information display. Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (MouseMoveEvent).
        """
        super()._onMouseMoveEvent(obj, evt_name)
        if self.hasVolume():
            try:
                interactorstyle = self._window.GetInteractorStyle()
                last = interactorstyle.GetLastPos()
                # Zoom, Control key
                if self._interactor.GetControlKey() or self.getZoomFlag():
                    if interactorstyle.GetButton() == 1:
                        # Zoom
                        dx = (last[1] - self._mousepos0[1]) / 10
                        if dx < 0: self.zoomIn()
                        else: self.zoomOut()
                # Pan, Alt Key
                elif self._interactor.GetKeySym() == 'Alt_L' or self.getMoveFlag():
                    if interactorstyle.GetButton() == 1:
                        # Camera and focal position
                        pfirst = self._getWorldFromDisplay(self._mousepos0[0],  self._mousepos0[1])
                        plast = self._getWorldFromDisplay(last[0], last[1])
                        p = [self._campos0[0] + pfirst[0] - plast[0],
                             self._campos0[1] + pfirst[1] - plast[1],
                             self._campos0[2] + pfirst[2] - plast[2]]
                        self.setCameraPlanePosition(p)
                # Windowing, Shift Key
                elif self._interactor.GetShiftKey() or self.getLevelFlag():
                    if interactorstyle.GetButton() == 1:
                        wmin, wmax = self._volume.display.getWindow()
                        rmin, rmax = self._volume.display.getRange()
                        dx = self._win0[0] - last[0]
                        dy = last[1] - self._win0[1]
                        r = (rmax - rmin) / 100
                        if dx != 0: wmin = wmin + (dx / abs(dx)) * r
                        if dy != 0: wmax = wmax + (dy / abs(dy)) * r
                        self._volume.display.setWindow(wmin, wmax)
                        self._renderwindow.Render()
                        # noinspection PyUnresolvedReferences
                        self.RenderUpdated.emit(self)
                        self._win0 = last
                elif self.getFollowFlag():
                    # Update cursor position information and display
                    self.setCursorFromDisplayPosition(last[0], last[1])
                    p = self.getCursorWorldPosition()
                    self.CursorPositionChanged.emit(self, p[0], p[1], p[2])  # 3D position corrected by offset
                else:
                    if interactorstyle.GetButton() == 1 and self.isCursorEnabled():
                        # Update cursor position information and display
                        self.setCursorFromDisplayPosition(last[0], last[1])
                        p = self.getCursorWorldPosition()
                        self.CursorPositionChanged.emit(self, p[0], p[1], p[2])  # 3D position corrected by offset
                if self._action['showinfo'].isChecked():
                    self._updateBottomRightInfo()
            except: pass

    def _onLeftReleaseEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles the left mouse button release VTK event.
        Resets mouse cursor and visibility states after interaction.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (LeftButtonReleaseEvent).
        """
        super()._onLeftReleaseEvent(obj, evt_name)
        if self.hasVolume():
            # interactorstyle = self._window.GetInteractorStyle()
            # if k == 'Alt_L' or self.getMoveFlag() is True:
            # noinspection PySimplifyBooleanCheck
            if self._interactor.GetKeySym() == 'Alt_L' or self.getMoveFlag() is True:
                self._interactor.SetKeySym('')
                self.setCentralCrossVisibilityOff()
                self.setCursorVisibility(self._cursor0)
                self._renderwindow.SetCurrentCursor(VTK_CURSOR_ARROW)
                self._renderwindow.Render()
            # elif k == 'Shift_L' or self.getLevelFlag() is True:
            elif self._interactor.GetShiftKey() or self.getLevelFlag() is True:
                if self._cursor0 is not None:
                    self.setCursorVisibility(self._cursor0)
                    self._renderwindow.Render()
            # < Revision 27/01/2025
            # Centered cursor management
            elif self.getCenteredCursorFlag() is True:
                p = self.getCursorWorldPosition()
                self.setCameraPlanePosition(p, signal=True)
                # update mouse position
                c = self._getDisplayFromWorld(p[0], p[1], p[2])
                c = self._getScreenFromDisplay(c[0], c[1])
                QCursor.setPos(c)
            # Revision 27/01/2025 >

    def _onKeyPressEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles the key press VTK event.
        Performs zoom or slice navigation based on modifier keys.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (KeyPressEvent).
        """
        if self.hasVolume():
            interactorstyle = self._window.GetInteractorStyle()
            k = interactorstyle.GetKeySym()
            if self._interactor.GetControlKey():
                if k == 'Up' or k == 'Left': self.zoomIn()
                elif k == 'Down' or k == 'Right': self.zoomOut()
            else:
                if k == 'Up' or k == 'Left': self.sliceMinus()
                elif k == 'Down' or k == 'Right': self.slicePlus()
        super()._onKeyPressEvent(obj, evt_name)

    def _onKeyReleaseEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles the key release VTK event.
        Resets mouse cursor and visibility states after interaction.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (KeyReleaseEvent).
        """
        super()._onKeyReleaseEvent(obj, evt_name)
        if self.hasVolume():
            interactorstyle = self._window.GetInteractorStyle()
            if interactorstyle.GetButton() == 1:
                self.setCentralCrossVisibilityOff()
                if self._cursor0 is not None: self.setCursorVisibility(self._cursor0)
                self._renderwindow.SetCurrentCursor(VTK_CURSOR_ARROW)
                self._renderwindow.Render()


class SliceReorientViewWidget(SliceViewWidget):
    """
    SliceReorientViewWidget class

    Description
    ~~~~~~~~~~~

    Specialized subclass of the SliceViewWidget base class to provide interactive tools for reorienting a SisypheVolume.

    The main features are as follows:

    - Interactive geometric transformation: it introduces a reslice cursor that users can manipulate with the mouse to apply rigid transformations. Dragging the cursor's center translates the volume, while dragging its edges applies rotations.
    - Field of View (FOV) Visualization: a wireframe box is rendered to represent the volume's current field of view. This box dynamically updates with every transformation, providing clear visual feedback on the volume's alignment in 3D space.
    - Resampling space control: the widget allows users to modify the target resampling space by adjusting the output volume's size (dimensions) and spacing (voxel size).
    - Synchronization: it uses Qt signals and slots to synchronize transformations, resampling parameters, and cursor state across multiple linked SliceReorientViewWidget instances.
    - Export: the geometric transformation can be retrieved as a SisypheTransform instance, which encapsulates the translations, rotations, and resampling parameters needed to perform the final resampling operation.

    Inheritance
    ~~~~~~~~~~~

    QWidget -> AbstractViewWidget -> SliceViewWidget -> SliceReorientViewWidget

    Creation: 05/04/2022
    Last revision: 20/10/2025
    """

    # Custom Qt signals

    ResliceCursorChanged: pyqtSignal = pyqtSignal(QWidget, float, float, float, float, float, float)
    SpacingChanged: pyqtSignal = pyqtSignal(QWidget, float, float, float)
    SizeChanged: pyqtSignal = pyqtSignal(QWidget, int, int, int)
    TranslationsChanged: pyqtSignal = pyqtSignal(QWidget, float, float, float)
    RotationsChanged: pyqtSignal = pyqtSignal(QWidget, float, float, float)

    # Special method

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        SliceReorientViewWidget instance constructor.

        Parameters
        ----------
        parent : QWidget | None (optional)
            parent widget (default None).
        """
        super().__init__(parent)

        self._rotations0 = None
        self._rotations = [0.0, 0.0, 0.0]
        self._moveResliceCursorFlag = None
        self._translationsFlag = True
        self._rotationsFlag = True
        self._rotationxFlag = True
        self._rotationyFlag = True
        self._rotationzFlag = True
        self._size = None
        self._spacing = None

        self._resliceCursor = None
        self._initResliceCursor()

        self._boxFov = vtkCubeSource()
        self._fovmapper = vtkPolyDataMapper()
        self._fovmapper.SetInputConnection(self._boxFov.GetOutputPort())
        self._boxFovActor = vtkActor()
        self._boxFovActor.SetMapper(self._fovmapper)
        self._boxFovActor.SetVisibility(True)
        prop = self._boxFovActor.GetProperty()
        prop.SetColor(self._lcolor)
        prop.SetOpacity(self._lalpha)
        prop.EdgeVisibilityOn()
        prop.SetLineWidth(self._lwidth)
        prop.RenderLinesAsTubesOn()
        prop.SetRepresentationToWireframe()

        self._action['showcursor'].setVisible(False)
        self._action['followflag'].setVisible(False)

        self._action['resliceflag'] = QAction('Move reslice cursor')
        self._action['resliceflag'].setCheckable(True)
        self._group_flag.addAction(self._action['resliceflag'])
        self._menuActions.addAction(self._action['resliceflag'])
        self._action['resliceflag'].setChecked(True)

        self._tooltipstr = ('Reorient controls:\n'
                            '\tPress the left mouse button on the reslicing cursor and move the mouse,\n'
                            '\tIf the mouse is close to the center of the reslicing cursor,\n'
                            '\ttranslations are applied by dragging; otherwise, rotations are applied.\n'
                            + self._tooltipstr)
        self._trftooltip = 'Translations:\tX {:.1f} mm Y {:.1f} mm Z {:.1f} mm\n' \
                           'Rotations:\tX {:.1f}° Y {:.1f}° Z {:.1f}°\n\n' + self._tooltipstr
        self._tooltipstr = self._trftooltip.format(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        if self._action['showtooltip'].isChecked(): self.setToolTip(self._tooltipstr)
        else: self.setToolTip('')

    """
     Private attributes

    _cursorpos0             tuple[float, float, float]
    _rotations0             tuple[float, float, float]
    _rotations              tuple[float, float, float]
    _moveResliceCursorFlag  bool
    _rotationsFlag          bool
    _rotationxFlag          bool
    _rotationyFlag          bool
    _rotationzFlag          bool
    _translationsFlag       bool
    _size                   tuple[int, int, int]
    _spacing                tuple[float, float, float]
    _resliceCursor          vtkResliceCursor
    _resliceCursorActor     vtkActor
    _boxFov                 vtkBox
    _boxFovActor            vtkActor
    """

    # Public synchronization event methods

    def synchroniseResliceCursorChanged(self, obj: QWidget,
                                        x: float, y: float, z: float,
                                        rx: float, ry: float, rz: float) -> None:
        """
        Synchronizes the reslice cursor's position and orientation from another SliceReorientViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceReorientViewWidget instance that emitted the signal.
        x : float
            x-coordinate of the reslice cursor.
        y : float
            y-coordinate of the reslice cursor.
        z : float
            z-coordinate of the reslice cursor.
        rx : float
            rotation around the x-axis (in degrees).
        ry : float
            rotation around the y-axis (in degrees).
        rz : float
            rotation around the z-axis (in degrees).
        """
        if self != obj and self.hasVolume():
            self._rotations = [rx, ry, rz]
            self._updateResliceCursor(x, y, z, rx, ry, rz, signal=False)

    def synchroniseSpacingChanged(self, obj: QWidget, sx: float, sy: float, sz: float) -> None:
        """
        Synchronizes the volume's spacing from another SliceReorientViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceReorientViewWidget instance that emitted the signal.
        sx : float
            spacing along the x-axis.
        sy : float
            spacing along the y-axis.
        sz : float
            spacing along the z-axis.
        """
        if self != obj and self.hasVolume():
            self.setSpacing([sx, sy, sz], signal=False)

    def synchroniseSizeChanged(self, obj: QWidget, sx: int, sy: int, sz: int) -> None:
        """
        Synchronizes the volume's size (dimensions) from another SliceReorientViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceReorientViewWidget instance that emitted the signal.
        sx : int
            size along the x-dimension.
        sy : int
            size along the y-dimension.
        sz : int
            size along the z-dimension.
        """
        if self != obj and self.hasVolume():
            self.setSize([sx, sy, sz], signal=False)

    def synchroniseTranslationsChanged(self, obj: QWidget, tx: float, ty: float, tz: float) -> None:
        """
        Synchronizes the volume's translations from another SliceReorientViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceReorientViewWidget instance that emitted the signal.
        tx : float
            translation along the x-axis.
        ty : float
            translation along the y-axis.
        tz : float
            translation along the z-axis.
        """
        if self != obj and self.hasVolume():
            self.setTranslations(tx, ty, tz, signal=False)

    def synchroniseRotationsChanged(self, obj: QWidget, rx: float, ry: float, rz: float) -> None:
        """
        Synchronizes the volume's rotations from another SliceReorientViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceReorientViewWidget instance that emitted the signal.
        rx : float
            rotation around the x-axis (in degrees).
        ry : float
            rotation around the y-axis (in degrees).
        rz : float
            rotation around the z-axis (in degrees).
        """
        if self != obj and self.hasVolume():
            self.setRotations(rx, ry, rz, signal=False)

    # Private method

    def _updateCameraClipping(self) -> None:
        """
        Overrides the base class method. Clipping is not applied in SliceReorientViewWidget.
        Currently, this method overrides the superclass's implementation.
        """
        pass

    def _applyTransform(self) -> None:
        """
        Applies the current rotations to the displayed volume slice.
        The center of rotation is set to the reslice cursor's position.
        """
        if self.hasVolume():
            r = self._rotations
            # < Revision 27/08/2024
            # p = self.getCursorWorldPosition()
            p = self._resliceCursor.GetPosition()
            # Revision 27/08/2024 >
            # Center of rotation at the cursor position
            self._volumeslice.SetOrigin(p)
            if self._orient == 0: self._volumeslice.SetOrientation(r[0], r[1], 0.0)
            elif self._orient == 1: self._volumeslice.SetOrientation(r[0], 0.0, r[2])
            else: self._volumeslice.SetOrientation(0.0, r[1], r[2])
            self._volume.getVTKImage().Modified()

    def _initResliceCursor(self) -> None:
        """
        Initializes the vtkFollower actor that represents the reslice cursor.
        This cursor indicates the current slice plane and its orientation.
        """
        hline = vtkLineSource()
        vline = vtkLineSource()
        hline.SetPoint1(-500, 0, 1)
        hline.SetPoint2(500, 0, 1)
        vline.SetPoint1(0, -500, 1)
        vline.SetPoint2(0, 500, 1)
        lines = vtkAppendPolyData()
        lines.AddInputConnection(hline.GetOutputPort())
        lines.AddInputConnection(vline.GetOutputPort())
        mapper = vtkPolyDataMapper()
        mapper.SetInputConnection(lines.GetOutputPort())
        # Reslice cursor
        self._resliceCursor = vtkFollower()
        self._resliceCursor.SetCamera(self._renderer.GetActiveCamera())
        self._resliceCursor.SetMapper(mapper)
        self._resliceCursor.GetProperty().SetLineWidth(self._lwidth)
        self._resliceCursor.GetProperty().SetColor(self._lcolor)
        self._resliceCursor.GetProperty().SetOpacity(self._lalpha)
        self._resliceCursor.SetVisibility(False)
        self._renderer.AddActor(self._resliceCursor)

    def _updateResliceCursor(self,
                             x: float, y: float, z: float,
                             rx: float, ry: float, rz: float,
                             signal: bool = True) -> None:
        """
        Updates the position and orientation of the reslice cursor and the FOV box.
        Applies the corresponding transformation to the volume slice.

        Parameters
        ----------
        x : float
            x-coordinate for the reslice cursor.
        y : float
            y-coordinate for the reslice cursor.
        z : float
            z-coordinate for the reslice cursor.
        rx : float
            rotation around the x-axis (in degrees).
        ry : float
            rotation around the y-axis (in degrees).
        rz : float
            rotation around the z-axis (in degrees).
        signal : bool (optional)
            If True, emits the ResliceCursorChanged signal for synchronization (default True).
        """
        # Translations
        # SetOrigin() for boxFovActor, set coordinates of vtkActor barycenter
        self._resliceCursor.SetPosition(x, y, z)
        self._boxFov.SetCenter(x, y, z)
        self._boxFov.Update()
        self._boxFovActor.SetOrigin(x, y, z)
        """
            Rotation direction of cursor is opposite to the geometric transformation
            3D boxFovActor -> -rx, -ry, -rz
            More complex for resliceCursor with vtkFollower -> rz, -ry, rx
        """
        if self._orient == 0:
            self._resliceCursor.SetOrientation(0.0, 0.0, rz)
            self._boxFovActor.SetOrientation(0.0, 0.0, -rz)
        elif self._orient == 1:
            self._resliceCursor.SetOrientation(0.0, 0.0, -ry)
            self._boxFovActor.SetOrientation(0.0, -ry, 0.0)
        else:
            self._resliceCursor.SetOrientation(0.0, 0.0, rx)
            self._boxFovActor.SetOrientation(-rx, 0.0, 0.0)
        self._applyTransform()
        self._renderwindow.Render()
        # Update tooltip
        tr = self.getTranslations()
        self._tooltipstr = self._trftooltip.format(tr[0], tr[1], tr[2], rx, ry, rz)
        if self._action['showtooltip'].isChecked(): self.setToolTip(self._tooltipstr)
        else: self.setToolTip('')
        # Synchronise
        if signal:
            # noinspection PyUnresolvedReferences
            self.ResliceCursorChanged.emit(self, x, y, z, rx, ry, rz)

    # noinspection method-overriding
    def _setCameraFocalDepth(self, f, signal: bool = True) -> None:
        """
        Overrides the base class method to also update the reslice cursor's position when the camera's focal depth
        changes. Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        f : list[float] | tuple[float, float, float] | int
            new focal point coordinates or a relative step.
        signal : bool (optional)
            If True, emits the ResliceCursorChanged signal for synchronization (default True).
        """
        super()._setCameraFocalDepth(f, signal)
        # < Revision 27/08/2024
        # p = self.getCursorWorldPosition()
        # self._updateResliceCursor(p[0], p[1], p[2],
        #                           self._rotations[0],
        #                           self._rotations[1],
        #                           self._rotations[2], signal=False)
        c = list(self._resliceCursor.GetPosition())
        p = self.getCursorWorldPosition()
        d = 2 - self._orient
        c[d] = p[d]
        self._updateResliceCursor(c[0], c[1], c[2],
                                  self._rotations[0],
                                  self._rotations[1],
                                  self._rotations[2], signal)
        # Revision 27/08/2024 >

    # Public method

    def setVolume(self, volume: SisypheVolume) -> None:
        """
        Set the SisypheVolume to be displayed and reoriented.
        Initialize the FOV box and reslice cursor actors based on the volume's properties.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        volume : SisypheVolume
            SisypheVolume to display.
        """
        self._size = volume.getSize()
        self._spacing = volume.getSpacing()
        # Add reslice cursor actor
        c = volume.getCenter()
        self._resliceCursor.SetPosition(c[0], c[1], c[2])
        # Add box FOV actor
        fov = volume.getFieldOfView()
        self._boxFov.SetXLength(fov[0])
        self._boxFov.SetYLength(fov[1])
        self._boxFov.SetZLength(fov[2])
        self._boxFov.SetCenter(c[0], c[1], c[2])
        self._boxFov.Update()
        self._boxFovActor.SetOrigin(c[0], c[1], c[2])
        self._renderer.AddActor(self._boxFovActor)
        super().setVolume(volume)
        self._resliceCursor.SetVisibility(True)
        self._volumeslice.SetOrigin(volume.getCenter())
        self._renderer.GetActiveCamera().SetClippingRange(0.1, 1000)
        self._renderer.GetActiveCamera().SetFocalPoint(c)

    def reset(self) -> None:
        """
        Reset the reslice cursor's position and orientation to the volume's center and zero rotations, respectively.
        """
        c = self._volume.getCenter()
        self._rotations = [0.0, 0.0, 0.0]
        # < Revision 04/09/2024
        # add self.setCursorWorldPosition(c[0], c[1], c[2])
        self.setCursorWorldPosition(c[0], c[1], c[2])
        # Revision 04/09/2024 >
        self._updateResliceCursor(c[0], c[1], c[2], 0.0, 0.0, 0.0)

    def getTranslations(self) -> tuple[float, float, float]:
        """
        Gets the current translations of the reslice cursor relative to the volume's center.

        Returns
        -------
        tuple[float, float, float]
            translations (tx, ty, tz) in world coordinates.
        """
        if self.hasVolume():
            c0 = self._volume.getCenter()
            # < Revision 27/08/2024
            # c1 = self._resliceCursor.GetCenter()
            c1 = self._resliceCursor.GetPosition()
            # Revision 27/08/2024 >
            return c1[0] - c0[0], c1[1] - c0[1], c1[2] - c0[2]
        else: raise AttributeError('Volume attribute is None.')

    def getRotations(self) -> list[float]:
        """
        Gets the current rotations applied to the reslice cursor.

        Returns
        -------
        list[float]
            rotations (rx, ry, rz) in degrees.
        """
        if self.hasVolume(): return self._rotations
        else: raise AttributeError('Volume attribute is None.')

    def setTranslations(self, tx: float, ty: float, tz: float, signal: bool = True) -> None:
        """
        Sets the translations of the reslice cursor relative to the volume's center.

        Parameters
        ----------
        tx : float
            translation along the x-axis.
        ty : float
            translation along the y-axis.
        tz : float
            translation along the z-axis.
        signal : bool (optional)
            If True, emits the `TranslationsChanged` signal for synchronization (default True).
        """
        c = list(self._volume.getCenter())
        c[0] += tx
        c[1] += ty
        c[2] += tz
        self.setCursorWorldPosition(c[0], c[1], c[2])
        self._updateResliceCursor(c[0],
                                  c[1],
                                  c[2],
                                  self._rotations[0],
                                  self._rotations[1],
                                  self._rotations[2],
                                  signal)

    def setRotations(self, rx: float, ry: float, rz: float, signal: bool = True) -> None:
        """
        Set the rotations of the reslice cursor.

        Parameters
        ----------
        rx : float
            rotation around the x-axis (in degrees).
        ry : float
            rotation around the y-axis (in degrees).
        rz : float
            rotation around the z-axis (in degrees).
        signal : bool (optional)
            If True, emits the `RotationsChanged` signal for synchronization (default True).
        """
        # < Revision 27/08/2024
        # c = self.getCursorWorldPosition()
        c = self._resliceCursor.GetPosition()
        # Revision 27/08/2024 >
        self._rotations[0] = rx
        self._rotations[1] = ry
        self._rotations[2] = rz
        self._updateResliceCursor(c[0],
                                  c[1],
                                  c[2],
                                  self._rotations[0],
                                  self._rotations[1],
                                  self._rotations[2],
                                  signal)

    def getTransform(self) -> SisypheTransform:
        """
        Get the SisypheTransform instancve representing the current geometric transformation (translations and
        rotations) applied to the SisypheVolume.

        Returns
        -------
        SisypheTransform
            current geometric transformation.
        """
        # Forward centered transform (center of rotation = volume center)
        t = self.getTranslations()
        trf = SisypheTransform()
        trf.setAttributesFromFixedVolume(self._volume)
        trf.setTranslations([-t[0], -t[1], -t[2]])
        trf.setCenter(self._volume.getCenter())
        # < Revision 03/09/08/2024
        # Centered FOV translations
        fov1 = self._volume.getFieldOfView()
        fov2 = self.getFOV()
        if fov1 != fov2:
            trf.addTranslations((fov2[0] / 2 - fov1[0] / 2,
                                 fov2[1] / 2 - fov1[1] / 2,
                                 fov2[2] / 2 - fov1[2] / 2))
        # Revision 03/09/2024 >
        trf.setRotations(self.getRotations(), deg=True)
        return trf

    def getFOV(self) -> tuple[float, float, float]:
        """
        Get the current Field of View (FOV) of the SisypheVolume, calculated from its size and spacing.

        Returns
        -------
        tuple[float, float, float]
            FOV dimensions (x, y, z) in world coordinates (mm)
        """
        if self.hasVolume():
            return (self._size[0] * self._spacing[0],
                    self._size[1] * self._spacing[1],
                    self._size[2] * self._spacing[2])
        else: raise AttributeError('Volume attribute is None.')

    def getSpacing(self) -> tuple[float, float, float]:
        """
        Get the current spacing (voxel dimensions) of the volume.

        Returns
        -------
        tuple[float, float, float]
            spacing (sx, sy, sz) in world units (mm).
        """
        return self._spacing

    def setSpacing(self, spacing: list[float] | tuple[float, float, float], signal: bool = True) -> None:
        """
        Set the spacing (voxel dimensions) of the SisypheVolume and updates the FOV box accordingly.

        Parameters
        ----------
        spacing : list[float] | tuple[float, float, float]
            new spacing (sx, sy, sz) in world units (mm).
        signal : bool, optional
            If True, emits the SpacingChanged signal for synchronization (default True).
        """
        if self.hasVolume():
            self._spacing = spacing
            fov = self.getFOV()
            c = self._boxFov.GetCenter()
            self._boxFov.SetXLength(fov[0])
            self._boxFov.SetYLength(fov[1])
            self._boxFov.SetZLength(fov[2])
            self._boxFov.SetCenter(c[0], c[1], c[2])
            self._boxFov.Update()
            self._boxFovActor.SetOrigin(c[0], c[1], c[2])
            self._renderwindow.Render()
            if signal:
                # noinspection PyUnresolvedReferences
                self.SpacingChanged.emit(self, self._spacing[0], self._spacing[1], self._spacing[2])

    def getSize(self) -> tuple[int, int, int]:
        """
        Get the current size (number of voxels) of the SisypehVolume.

        Returns
        -------
        tuple[int, int, int]
            size (nx, ny, nz) in voxels.
        """
        return self._size

    def setSize(self, size: list[int] | tuple[int, int, int], signal: bool = True) -> None:
        """
        Sets the size (number of voxels) of the SisypheVolume and updates the FOV box accordingly.

        Parameters
        ----------
        size : list[int] | tuple[int, int, int]
            new size (nx, ny, nz) in voxels.
        signal : bool (optional)
            If True, emits the SizeChanged signal for synchronization (default True).
        """
        if self.hasVolume():
            self._size = size
            fov = self.getFOV()
            c = self._boxFov.GetCenter()
            self._boxFov.SetXLength(fov[0])
            self._boxFov.SetYLength(fov[1])
            self._boxFov.SetZLength(fov[2])
            self._boxFov.SetCenter(c[0], c[1], c[2])
            self._boxFov.Update()
            self._boxFovActor.SetOrigin(c[0], c[1], c[2])
            self._renderwindow.Render()
            if signal:
                # noinspection PyUnresolvedReferences
                self.SizeChanged.emit(self, self._size[0], self._size[1], self._size[2])

    def setDefaultFOV(self, signal: bool = True) -> None:
        """
        Resets the SisypheVolume's size and spacing to its default values (from the original `SisypheVolume`). Updates
        the FOV box accordingly.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits SizeChanged and SpacingChanged signals for synchronization (default True).
        """
        if self.hasVolume():
            self._size = self._volume.getSize()
            self._spacing = self._volume.getSpacing()
            fov = self.getFOV()
            c = self._boxFov.GetCenter()
            self._boxFov.SetXLength(fov[0])
            self._boxFov.SetYLength(fov[1])
            self._boxFov.SetZLength(fov[2])
            self._boxFov.SetCenter(c[0], c[1], c[2])
            self._boxFov.Update()
            self._boxFovActor.SetOrigin(c[0], c[1], c[2])
            self._renderwindow.Render()
            if signal:
                # noinspection PyUnresolvedReferences
                self.SizeChanged.emit(self, self._size[0], self._size[1], self._size[2])
            if signal:
                # noinspection PyUnresolvedReferences
                self.SpacingChanged.emit(self, self._spacing[0], self._spacing[1], self._spacing[2])

    def setFOVBoxVisibility(self, v: bool) -> None:
        """
        Set the visibility of the Field of View (FOV) box.

        Parameters
        ----------
        v : bool
            True to make the FOV box visible, False to hide it.
        """
        if isinstance(v, bool): self._boxFovActor.SetVisibility(v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def getFOVBoxVisibility(self) -> bool:
        """
        Get the current visibility state of the Field of View (FOV) box.

        Returns
        -------
        bool
            True if the FOV box is visible, False otherwise.
        """
        # < Revision 20/10/2025
        return self._boxFovActor.GetVisibility() > 0
        # Revision 20/10/2025 >

    def setResliceCursorPosition(self, p: list[float] | tuple[float, float, float]) -> None:
        """
        Set the world position of the reslice cursor.

        Parameters
        ----------
        p : list[float] | tuple[float, float, float]
            new world coordinates (x, y, z) for the reslice cursor.
        """
        r = self.getRotations()
        self._updateResliceCursor(p[0], p[1], p[2], r[0], r[1], r[2])

    def getResliceCursorPosition(self) -> tuple[float, float, float]:
        """
        Get the current world position of the reslice cursor.

        Returns
        -------
        tuple[float, float, float]
            world coordinates (x, y, z) of the reslice cursor.
        """
        return self._resliceCursor.GetPosition()

    def translationsEnabled(self) -> None:
        """
        Enable translations of the reslice cursor via user interaction.
        """
        self._translationsFlag = True

    def translationsDisabled(self) -> None:
        """
        Disable translations of the reslice cursor via user interaction.
        """
        self._translationsFlag = False

    def rotationsEnabled(self) -> None:
        """
        Enable rotations of the reslice cursor via user interaction.
        """
        self._rotationsFlag = True

    def rotationsDisabled(self) -> None:
        """
        Disable rotations of the reslice cursor via user interaction.
        """
        self._rotationsFlag = False

    def rotationXEnabled(self) -> None:
        """
        Enable rotation around the x-axis for the reslice cursor.
        """
        self._rotationsFlag = True
        self._rotationxFlag = True

    def rotationXDisabled(self) -> None:
        """
        Disable rotation around the x-axis for the reslice cursor.
        """
        self._rotationxFlag = False

    def rotationYEnabled(self) -> None:
        """
        Enable rotation around the y-axis for the reslice cursor.
        """
        self._rotationsFlag = True
        self._rotationyFlag = True

    def rotationYDisabled(self) -> None:
        """
        Disable rotation around the y-axis for the reslice cursor.
        """
        self._rotationzFlag = False

    def rotationZEnabled(self) -> None:
        """
        Enable rotation around the z-axis for the reslice cursor.
        """
        self._rotationsFlag = True
        self._rotationzFlag = True

    def rotationZDisabled(self) -> None:
        """
        Disable rotation around the z-axis for the reslice cursor.
        """
        self._rotationzFlag = False

    def setResliceCursorColor(self, rgb: list[float] | tuple[float, float, float]) -> None:
        """
        Set the color of the reslice cursor.

        Parameters
        ----------
        rgb : list[float] | tuple[float, float, float]
            color as an (r, g, b) tuple with values from 0.0 to 1.0.
        """
        self._resliceCursor.GetProperty().SetColor(rgb[0], rgb[1], rgb[2])
        self._renderwindow.Render()

    def getResliceCursorColor(self) -> tuple[float, float, float]:
        """
        Get the current color of the reslice cursor.

        Returns
        -------
        tuple[float, float, float]
            color as an (r, g, b) tuple.
        """
        return self._resliceCursor.GetProperty().GetColor()

    def setResliceCursorOpacity(self, v: float) -> None:
        """
        Set the opacity of the reslice cursor.

        Parameters
        ----------
        v : float
            opacity value (0.0 to 1.0).
        """
        if isinstance(v, float):
            self._resliceCursor.GetProperty().SetOpacity(v)
            self._renderwindow.Render()
        else: raise TypeError('parameter type {} is not float.'.format(type(v)))

    def getResliceCursorOpacity(self) -> float:
        """
        Get the current opacity of the reslice cursor.

        Returns
        -------
        float
            opacity value.
        """
        return self._resliceCursor.GetProperty().GetOpacity()

    def setResliceCursorLineWidth(self, v: float) -> None:
        """
        Set the line width of the reslice cursor.

        Parameters
        ----------
        v : float
            line width in pixels.
        """
        if isinstance(v, float):
            self._resliceCursor.GetProperty().SetLineWidth(v)
            self._renderwindow.Render()
        else: raise TypeError('parameter type {} is not float.'.format(type(v)))

    def getResliceCursorLineWidth(self) -> float:
        """
        Get the current line width of the reslice cursor.

        Returns
        -------
        float
            line width in pixels.
        """
        return self._resliceCursor.GetProperty().GetLineWidth()

    def setFovBoxColor(self, rgb: list[float] | tuple[float, float, float]) -> None:
        """
        Set the color of the Field of View (FOV) box.

        Parameters
        ----------
        rgb : list[float] | tuple[float, float, float]
            color as an (r, g, b) tuple with values from 0.0 to 1.0.
        """
        self._boxFovActor.GetProperty().SetColor(rgb[0], rgb[1], rgb[2])
        self._renderwindow.Render()

    def getFovBoxColor(self) -> tuple[float, float, float]:
        """
        Get the current color of the Field of View (FOV) box.

        Returns
        -------
        tuple[float, float, float]
            color as an (r, g, b) tuple.
        """
        return self._boxFovActor.GetProperty().GetColor()

    def setFovBoxOpacity(self, v: float) -> None:
        """
        Set the opacity of the Field of View (FOV) box.

        Parameters
        ----------
        v : float
            opacity value (0.0 to 1.0).
        """
        if isinstance(v, float):
            self._boxFovActor.GetProperty().SetOpacity(v)
            self._renderwindow.Render()
        else: raise TypeError('parameter type {} is not float.'.format(type(v)))

    def getFovBoxOpacity(self) -> float:
        """
        Get the current opacity of the Field of View (FOV) box.

        Returns
        -------
        float
            opacity value.
        """
        return self._boxFovActor.GetProperty().GetOpacity()

    def setFovBoxLineWidth(self, v: float) -> None:
        """
        Set the line width of the Field of View (FOV) box.

        Parameters
        ----------
        v : float
            line width in pixels.
        """
        if isinstance(v, float):
            self._boxFovActor.GetProperty().SetLineWidth(v)
            self._renderwindow.Render()
        else: raise TypeError('parameter type {} is not float.'.format(type(v)))

    def getFovBoxLineWidth(self) -> float:
        """
        Get the current line width of the Field of View (FOV) box.

        Returns
        -------
        float
            line width in pixels.
        """
        return self._boxFovActor.GetProperty().GetLineWidth()

    # noinspection method-overriding
    def setLineOpacity(self, v: bool, signal: bool = True) -> None:
        """
        Set the opacity for all line-based overlays, including the reslice cursor.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        v : bool
            opacity value (0.0 to 1.0).
        signal : bool, optional
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        super().setLineOpacity(v, signal)
        self._resliceCursor.GetProperty().SetOpacity(v)

    # Private vtk event methods

    def _onLeftPressEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles the left mouse button press VTK event for reorientation.
        Determines whether to perform a translation or rotation of the reslice cursor based on the mouse click position
        relative to the cursor's center. Currently, this method overrides the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (LeftButtonPressEvent).
        """
        if self.hasVolume():
            if self._action['resliceflag'].isChecked():
                interactorstyle = self._window.GetInteractorStyle()
                self._mousepos0 = interactorstyle.GetLastPos()
                self._rotations0 = self._rotations
                # < Revision 27/08/2024
                # c = self._resliceCursor.GetCenter()
                c = self._resliceCursor.GetPosition()
                # Revision 27/08/2024 >
                # Set type of movement
                d1 = self._volume.getFieldOfView()[1] / 4
                p = list(self._getWorldFromDisplay(self._mousepos0[0], self._mousepos0[1]))
                d = 2 - self._orient
                p[d] = c[d]
                d2 = sqrt(pow(p[0] - c[0], 2) +
                          pow(p[1] - c[1], 2) +
                          pow(p[2] - c[2], 2))
                # rotFlag adds global and single rotation permissions
                if self._orient == 0: rotFlag = self._rotationsFlag and self._rotationzFlag
                elif self._orient == 1: rotFlag = self._rotationsFlag and self._rotationyFlag
                else: rotFlag = self._rotationsFlag and self._rotationxFlag
                if self._translationsFlag and rotFlag:
                    if d2 < d1:
                        # Translate, if mouse click close to image center
                        self._moveResliceCursorFlag = 1
                    else:
                        # Rotate, if mouse click close to image edge
                        self._moveResliceCursorFlag = 2
                        self.setCursorDisabled()
                elif self._translationsFlag:
                    self._moveResliceCursorFlag = 1
                elif rotFlag:
                    self._moveResliceCursorFlag = 2
                    self.setCursorDisabled()
                else:
                    self._moveResliceCursorFlag = 0
                    self.setCursorDisabled()

    def _onMouseMoveEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles the mouse move VTK event for reorientation.
        Performs translations or rotations of the reslice cursor based on the _moveResliceCursorFlag and
        mouse movement. Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (MouseMoveEvent).
        """
        super()._onMouseMoveEvent(obj, evt_name)
        if self.hasVolume():
            interactorstyle = self._window.GetInteractorStyle()
            if self._action['resliceflag'].isChecked() and interactorstyle.GetButton() == 1:
                p = self.getCursorWorldPosition()
                # Translate
                if self._moveResliceCursorFlag == 1:
                    self._updateResliceCursor(p[0], p[1], p[2],
                                              self._rotations[0],
                                              self._rotations[1],
                                              self._rotations[2])
                # Rotate
                elif self._moveResliceCursorFlag == 2:
                    c = self._getDisplayFromWorld(p[0], p[1], p[2])
                    last = interactorstyle.GetLastPos()
                    # Old version, bug if the mouse move is close to horizontal line
                    #  r = atan((last[0] - c[0]) / (last[1] - c[1])) - \
                    #      atan((self._mousepos0[0] - c[0]) / (self._mousepos0[1] - c[1]))
                    # Revision 15/04/2023, bug correction for rotations, replacement of atan by atan2
                    a1 = last[0] - c[0]
                    o1 = last[1] - c[1]
                    a2 = self._mousepos0[0] - c[0]
                    o2 = self._mousepos0[1] - c[1]
                    alpha1 = degrees(atan2(o1, a1))
                    alpha2 = degrees(atan2(o2, a2))
                    # Atan2 gives negative angle for negative opposite segment (o1 and o2)
                    # Conversion to always keep a positive angle between 0.0 and 360.0 °
                    if alpha1 < 0: alpha1 += 360.0
                    if alpha2 < 0: alpha2 += 360.0
                    r = alpha2 - alpha1
                    if self._orient in (0, 2): r = -r
                    self._rotations = list(self._rotations0)
                    # self._rotations[2 - self._orient] += degrees(r)
                    self._rotations[2 - self._orient] += r
                    self._updateResliceCursor(p[0], p[1], p[2],
                                              self._rotations[0],
                                              self._rotations[1],
                                              self._rotations[2])

    def _onLeftReleaseEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles the left mouse button release VTK event for reorientation.
        Resets interaction flags and re-enables the cursor.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (LeftButtonReleaseEvent).
        """
        super()._onLeftReleaseEvent(obj, evt_name)
        if self.hasVolume():
            if self._action['resliceflag'].isChecked():
                self._mousepos0 = None
                self._rotations0 = None
                self.setCursorEnabled()


class SliceOverlayViewWidget(SliceViewWidget):
    """
    SliceOverlayViewWidget class

    Description
    ~~~~~~~~~~~

    Specialized subclass of the SliceViewWidget base class that displays two-dimensional, orthogonal slices of one or
    more SisypheVolume instances as overlays on a primary reference volume.

    Additional features are as follows:

    - mesh management: ability to display 2D cross-sections of SisypheMesh instances and to generate contour lines (isolines) for any displayed volume (reference or overlay).
    - Enhanced information display: voxel values from a selected overlay.
    - Synchronization: it uses Qt signals and slots to synchronize transformations, mesh visibility, and isoline settings across multiple linked SliceOverlayViewWidget.

    Inheritance
    ~~~~~~~~~~~

    QWidget -> AbstractViewWidget -> SliceViewWidget -> SliceOverlayViewWidget

    Creation: 07/04/2022
    Last revision: 10/03/2026
    """

    # Custom Qt signals

    # OverlayListChanged = pyqtSignal()
    IsoIndexChanged: pyqtSignal = pyqtSignal(QWidget, int)
    IsoValuesChanged: pyqtSignal = pyqtSignal(QWidget, list)
    IsoLinesColorChanged: pyqtSignal = pyqtSignal(QWidget, list)
    IsoLinesOpacityChanged: pyqtSignal = pyqtSignal(QWidget, float)
    MeshVisibilityChanged: pyqtSignal = pyqtSignal(QWidget, bool)
    TranslationsChanged: pyqtSignal = pyqtSignal(QWidget, tuple, int)  # tuple translation, int overlay index
    RotationsChanged: pyqtSignal = pyqtSignal(QWidget, tuple, int)  # tuple translation, int overlay index
    ViewOverlayMethodCalled: pyqtSignal = pyqtSignal(QWidget, str, object, object)  # str method name, object parameter

    # Special method

    def __init__(self,
                 overlays: SisypheVolumeCollection | None = None,
                 meshes: SisypheMeshCollection | None = None,
                 parent: QWidget | None = None) -> None:
        """
        SliceOverlayViewWidget instance constructor.

        Parameters
        ----------
        overlays : SisypheVolumeCollection | None (optional)
            collection of SisypheVolume displayed in the viewport as overlays (default None).
        meshes : SisypheMeshCollection | None (optional)
            collection SisypheMesh displayed in the viewport (default None).
        parent: QWidget | None (optional)
            parent widget (default None).
        """
        super().__init__(parent)

        if overlays is not None and isinstance(overlays, SisypheVolumeCollection): self._ovl = overlays
        else: self._ovl = SisypheVolumeCollection()

        if meshes is not None and isinstance(meshes, SisypheMeshCollection): self._meshes = meshes
        else: self._meshes = None

        self._ovlslices = list()   # list of overlay vtkImageSlice
        self._ovlvalue = None
        self._ovlvaluetrf = None
        # self._aligncenters = True
        self._aligncenters = self._settings.getFieldValue('Viewport', 'Align')

        self._rotations0 = None
        self._translations0 = None
        self._moveOverlayFlag = 0
        # < Revision 10/03/2026
        self._colorbarOverlayFlag = True
        # Revision 10/03/2026 >
        self._isoindex: int = -1

        # isolines and isolabels actors

        self._isocontour = vtkContourFilter()
        self._isocutter = vtkPlaneCutter()
        self._isolines = None
        self._isolabels = None

        # mesh slice actors

        self._meshslices = dict()
        self._meshcutter = vtkPlaneCutter()
        self._cutplane = vtkPlane()

        """
            Init window popup menu
            ->: new submenu/action added to SliceViewWidget ancestor class

            Synchronisation
            Orientation
                Axial
                Coronal
                Sagittal
            Zoom
                Zoom in
                Zoom out
                Default zoom
            Actions
                No action
                Move
            ->  Move overlay (self._action['moveoverlayflag'])
                Zoom
                Level/Window
                Cursor follows mouse
            Visibility
                Show cursor
                Show information
                Show orientation labels
                Show orientation marker
                Show colorbar
                Show ruler
                Show tooltip
            ->  Show mesh (self._action['showMesh'])
                Show all
                Hide all
            Information
                Identity
                Image attributes
                Acquisition attributes
                Cursor world coordinates
                Coordinates relative to AC
                Coordinates relative to PC
                Coordinates relative to mid AC-PC
                Frame coordinates
                ICBM coordinates
                Voxel value at mouse position
            ->  Overlay voxel value at mouse position (self._menuOverlayVoxel)
                -> No
            Orientation marker shape
                Cube
                Head
                Bust
                Body
                Axes
                Brain
            Colorbar position
                Left colorbar
                Right colorbar
                Top colorbar
                Bottom colorbar
            Ruler position
                Left ruler
                Right ruler
                Top ruler
                Bottom ruler
            Tools
                Distance
                Orthogonal distances
                Angle
                Box
                Text
                Remove all
                Target
                Trajectory
            Move to target
            Save capture...
            Copy capture to clipboard
            Save captures from slice series...
        """

        self._menuOverlayVoxel = self._menuInformation.addMenu('Overlay voxel value at mouse position')
        self._menuOverlayVoxel.triggered.connect(self._menuOverlayVoxelTriggered)
        self._group_menuOverlayVoxel = QActionGroup(self)
        self._group_menuOverlayVoxel.setExclusive(True)
        action = QAction('No', self)
        action.setCheckable(True)
        action.setChecked(True)
        self._group_menuOverlayVoxel.addAction(action)
        self._menuOverlayVoxel.addAction(action)
        self._menuOverlayVoxel.menuAction().setVisible(False)

        self._action['moveoverlayflag'] = QAction('Move overlay', self)
        self._action['moveoverlayflag'].setCheckable(True)
        self._action['moveoverlayflag'].triggered.connect(lambda: self.setMoveOverlayFlag(True))
        self._group_flag.addAction(self._action['moveoverlayflag'])
        self._menuActions.addAction(self._action['moveoverlayflag'])

        self._action['showMesh'] = QAction('Show mesh', self)
        self._action['showMesh'].setCheckable(True)
        self._action['showMesh'].setChecked(False)
        self._action['showMesh'].setVisible(False)
        self._action['showMesh'].triggered.connect(
            lambda: self.setMeshVisibility(self._action['showMesh'].isChecked()))
        self._menuVisibility.insertAction(self._menuVisibility.actions()[4], self._action['showMesh'])

    """
    Private attributes (Non-GUI)

    _ovl                    SisypheVolumeCollection
    _ovlslices              list[vtkImageSlice]
    _cutplane               vtkPlane
    _meshcutter             vtkPlaneCutter
    _meshes                 SisypheMeshCollection
    _meshslices             dict[str, vtkImageSlice], key = mesh name
    _isocutter              vtkPlaneCutter
    _isolines               vtkActor, isolines
    _isolabels              vtkActor2D, label value of isolines
    _isoindex               int, isolines of which volume (-1 no isoline, 0 reference volume, >0 overlay volume)
    _ovlvalue               SisypheVolume, overlay for which voxel value is displayed
    _ovlvaluetrf            SisypheTransform, applied to overlay for which voxel value is displayed
    _aligncenters           bool, align centers of reference volume and overlays
    _moveOverlayFlag        int, flag to allow overlay movement
    _colorbarOverlayFlag    bool, flag to allow the display of the overlay color bar
    _isovalues              list[float]
    _isoindex               int | None, None hide iso, int show iso (0 volume, > overlay volume index)
    """

    # Private method

    # noinspection unresolved-references
    def _addReslice(self, volume: SisypheVolume, alpha: float) -> vtkImageSlice:
        """
        Creates a new vtkImageSlice actor from a SisypheVolume and add it to the vtkImageStack as an overlay.
        Applies co-registration transforms or aligns origins/centers if necessary.

        Parameters
        ----------
        volume : SisypheVolume
            volume from which to extract the slice.
        alpha : float
            opacity of the slice (0.0 to 1.0).

        Returns
        -------
        vtkImageSlice
            created vtkImageSlice actor for the overlay.
        """
        mapper = vtkImageResliceMapper()
        mapper.BorderOff()
        mapper.SliceAtFocalPointOn()
        mapper.SliceFacesCameraOn()
        mapper.SetInputData(volume.getVTKImage())
        slc = vtkImageSlice()
        slc.SetMapper(mapper)
        slc.SetOrigin(volume.getCenter())
        """
            Apply centered transform if exists, center of rotation = center of volume (SisypheVolume.getCenter())
            or align origins, if origins are not (0.0, 0.0, 0.0)
            or align centers of images
        """
        # Apply co-registration transform if exists
        if volume.hasTransform(self._volume.getID()):
            trf = volume.getTransformFromID(self._volume.getID())
            if not trf.isIdentity():
                # < Revision 03/09/2024
                # center of rotation management
                if trf.hasCenter():
                    trf = trf.getEquivalentTransformWithNewCenterOfRotation([0.0, 0.0, 0.0])
                # Revision 03/09/2024 >
                # Affine forward transform
                slc.SetUserMatrix(trf.getVTKMatrix4x4())
                # < Revision 19/10/2024
                # Add forward transformation reference -> overlay
                # Used to display overlay values
                trf = trf.getInverseTransform()
                trf.setID(volume.getID())
                self._volume.transforms.append(trf)
                # Revision 19/10/2024 >
        else:
            # < Revision 15/04/2023
            # Apply translations to align image origins
            if not (self._volume.isDefaultOrigin() and volume.isDefaultOrigin()):
                # backward transformation overlay -> reference to align image origins
                vo = self._volume.getOrigin()
                oo = volume.getOrigin()
                trf = SisypheTransform()
                trf.setTranslations((vo[0] - oo[0], vo[1] - oo[1], vo[2] - oo[2]))
                slc.SetUserMatrix(trf.getVTKMatrix4x4())
                # Add forward transformation reference -> overlay
                # Used to display overlay values
                trf = trf.getInverseTransform()
                trf.setID(volume.getID())
                self._volume.transforms.append(trf)
            # Revision 15/04/2023 >
            # < Revision 15/04/2023
            # Apply translations to align image centers
            elif not volume.hasSameFieldOfView(self._volume):
                if self._aligncenters:
                    # backward transformation overlay -> reference to align image centers
                    cv = self._volume.getCenter()
                    co = volume.getCenter()
                    trf = SisypheTransform()
                    trf.setTranslations((cv[0]-co[0], cv[1]-co[1], cv[2]-co[2]))
                    slc.SetUserMatrix(trf.getVTKMatrix4x4())
                    # Add forward transformation reference -> overlay
                    # Used to display overlay values
                    trf = trf.getInverseTransform()
                    trf.setID(volume.getID())
                    self._volume.transforms.append(trf)
            # Revision 15/04/2023 >
        prop = slc.GetProperty()
        prop.SetInterpolationTypeToLinear()
        # < Revision 23/10/2026
        # prop.SetLookupTable(volume.display.getVTKLUT())
        # prop.UseLookupTableScalarRangeOn()
        if not volume.isRGB():
            prop.SetLookupTable(volume.display.getVTKLUT())
            prop.UseLookupTableScalarRangeOn()
        # Revision 23/10/2026 >
        prop.SetOpacity(alpha)
        self._stack.AddImage(slc)
        return slc

    def _removeSlice(self, volume: SisypheVolume) -> None:
        """
        Removes a slice corresponding to a given SisypheVolume from the vtkImageStack.

        Parameters
        ----------
        volume : SisypheVolume
            SisypheVolume whose slice is to be removed.
        """
        # < Revision 27/05/2025
        # bug fix, vtkv == vtks not working to select the slc to remove
        # vtkv = volume.getVTKImage()
        # for slc in self._ovlslices:
        #     vtks = slc.GetMapper().GetInput()
        #     if vtkv == vtks:
        #         if self._stack.HasImage(slc): self._stack.RemoveImage(slc)
        #         self._ovlslices.remove(slc)
        #         del slc
        #         break
        aid = volume.getArrayID()
        for slc in self._ovlslices:
            if slc.GetObjectName() == aid:
                if self._stack.HasImage(slc): self._stack.RemoveImage(slc)
                self._ovlslices.remove(slc)
                del slc
                break
        # Revision 27/05/2025 >

    def _getInfoValuesText(self, p: list[float] | tuple[float, float, float]) -> str:
        """
        Overrides the base class method to include voxel value information from the currently selected overlay volume.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        p : list[float] | tuple[float, float, float]
            world coordinates (x, y, z) of the mouse position.

        Returns
        -------
        str
            Formatted text containing voxel value and coordinate information, including overlay voxel value if active.
        """
        txt = super()._getInfoValuesText(p)
        if self._ovlvalue is not None:
            # < Revision 19/10/2024
            # Add same spaceID management
            # Add trf identity management
            if not self._ovlvalue.hasSameID(self._volume):
                # < Revision 16/12/2025
                # if self._ovlvaluetrf is None: return txt
                # else:
                #     if not self._ovlvaluetrf.isIdentity():
                #         p = self._ovlvaluetrf.applyToPoint(p)
                #         if p is None: return txt
                if self._ovlvaluetrf is None:
                    if not self._ovlvalue.hasSameSize(self._volume): return txt
                else:
                    if not self._ovlvaluetrf.isIdentity():
                        p = self._ovlvaluetrf.applyToPoint(p)
                        if p is None: return txt
                # Revision 16/12/2025 >
            # Revision 19/10/2024 >
            x, y, z = p[0], p[1], p[2]
            s = self._ovlvalue.getSize()
            v = self._ovlvalue.getSpacing()
            x = int(x / v[0])
            y = int(y / v[1])
            z = int(z / v[2])
            if not (0 <= x < s[0]): return txt
            if not (0 <= y < s[1]): return txt
            if not (0 <= z < s[2]): return txt
            u = self._ovlvalue.getAcquisition().getUnit()
            # < Revision 24/10/2024
            # if u == 'No': u = ''
            if u in ('No', 'None'): u = ''
            # Revision 19/10/2024 >
            if self._ovlvalue.getAcquisition().isLB():
                v = self._ovlvalue[x, y, z]
                label = self._ovlvalue.getAcquisition().getLabel(v)
                val = '{} label: {} '.format(self._ovlvalue.getName(), label)
            elif self._ovlvalue.isIntegerDatatype():
                val = '{} value: {} {} '.format(self._ovlvalue.getName(), self._ovlvalue[x, y, z], u)
            else:
                v = self._getFormattedValue(self._ovlvalue[x, y, z])
                val = '{} value: {} {} '.format(self._ovlvalue.getName(), v, u)
            txt = txt + '\n{} voxel {} x {} x {}'.format(val, x, y, z)
        return txt

    def _addToMenuVoxelOverlayValue(self, volume: SisypheVolume) -> None:
        """
        Adds an action to the 'Overlay voxel value at mouse position' submenu for a given overlay volume.

        Parameters
        ----------
        volume : SisypheVolume
            overlay volume to add to the menu.
        """
        if isinstance(volume, SisypheVolume):
            # < Revision 11/12/2025
            # self._ovlvalue = volume
            # Revision 11/12/2025 >
            # < Revision 19/10/2024
            # trf fixed to overlay, and not overlay to fixed
            if volume.hasSameID(self._volume): self._ovlvaluetrf = None
            else: self._ovlvaluetrf = self._volume.getTransformFromID(volume.getID())
            # Revision 19/10/2024 >
            action = QAction(volume.getName(), self)
            action.setCheckable(True)
            self._group_menuOverlayVoxel.addAction(action)
            self._menuOverlayVoxel.addAction(action)
            self._menuOverlayVoxel.menuAction().setVisible(True)

    def _removeFromMenuVoxelOverlayValue(self, volume: SisypheVolume) -> None:
        """
        Removes an action from the 'Overlay voxel value at mouse position' submenu for a given overlay volume.

        Parameters
        ----------
        volume : SisypheVolume
            overlay volume to remove from the menu.
        """
        if isinstance(volume, SisypheVolume):
            actions = self._group_menuOverlayVoxel.actions()
            n = len(actions)
            if n > 1:
                name = volume.getName()
                for action in actions:
                    if action.text() == name:
                        if action.isChecked():
                            actions[0].setChecked(True)
                        self._ovlvalue = None
                        self._ovlvaluetrf = None
                        self._group_menuOverlayVoxel.removeAction(action)
                        self._menuOverlayVoxel.removeAction(action)
                        del action
                        n -= 1
                        break
            self._menuOverlayVoxel.menuAction().setVisible(n > 1)

    def _clearMenuVoxelOverlayValue(self) -> None:
        """
        Clears all overlay-specific actions from the 'Overlay voxel value at mouse position' submenu, leaving only the
        'No' option.
        """
        actions = self._group_menuOverlayVoxel.actions()
        n = len(actions)
        if n > 1:
            for action in actions:
                if action.text() != 'No':
                    self._group_menuOverlayVoxel.removeAction(action)
                    self._menuOverlayVoxel.removeAction(action)
                    del action
        actions[0].setChecked(True)
        self._ovlvalue = None
        self._ovlvaluetrf = None
        self._menuOverlayVoxel.menuAction().setVisible(False)

    def _menuOverlayVoxelTriggered(self, action) -> None:
        """
        Callback for when an action in the 'Overlay voxel value at mouse position' submenu is triggered.
        Sets the active overlay for voxel value display.

        Parameters
        ----------
        action : QAction
            triggered QAction.
        """
        self.setInfoOverlayValueVisibility(action.text())
        # < Revision 06/03/2026
        if self._colorbarOverlayFlag:
            if len(self._group_menuOverlayVoxel.actions()) > 1:
                if action.text() == 'No': self.setVolumeColorbar()
                else:
                    i: cython.int
                    for i, item in enumerate(self._group_menuOverlayVoxel.actions()):
                        if item.text() == action.text():
                            self.setOverlayColorbar(i - 1)
        # Revision 06/03/2026 >

    def _updateTooltip(self) -> None:
        """
        Updates the viewport's tooltip string, typically with information about the current overlay transformations.
        """
        pass

    def _initIsoLines(self) -> None:
        """
        Initializes the vtkContourFilter and vtkActor for displaying isolines from the active isoline volume. Also sets
        up vtkLabeledDataMapper for isoline labels.
        """
        if self._volume is not None:
            if self._isoindex > -1:
                if self._isolines is not None:
                    self._renderer.RemoveActor(self._isolines)
                    del self._isolines
                if self._isolabels is not None:
                    self._renderer.RemoveActor(self._isolabels)
                    del self._isolabels
                # isolines
                plane = self._volumeslice.GetMapper().GetSlicePlane()
                self._cutplane.SetNormal(plane.GetNormal())
                self._cutplane.SetOrigin(plane.GetOrigin())
                self._cutplane.Push(0.5)
                self._isocutter.SetInputData(self._isocontour.GetOutput())
                self._isocutter.SetPlane(self._cutplane)
                self._isocutter.Update()
                mapper = vtkPolyDataMapper()
                mapper.SetInputData(self._isocutter.GetOutput())
                mapper.ScalarVisibilityOff()
                mapper.Update()
                self._isolines = vtkActor()
                self._isolines.SetMapper(mapper)
                self._isolines.GetProperty().SetLineWidth(3)
                self._isolines.GetProperty().SetColor(self._lcolor)
                self._isolines.GetProperty().SetOpacity(self._lalpha)
                self._isolines.GetProperty().SetInterpolationToFlat()
                self._isolines.GetProperty().SetRepresentationToWireframe()
                self._isolines.GetProperty().EdgeVisibilityOff()
                self._isolines.GetProperty().VertexVisibilityOff()
                self._isolines.GetProperty().ShadingOff()
                self._renderer.AddActor(self._isolines)
                # isolabels
                if self._isoindex == 0: vol = self._volume
                else: vol = self._ovl[self._isoindex - 1]
                mask = vtkMaskPoints()
                mask.SetInputData(self._isocutter.GetOutput())
                mask.SetOnRatio(400)
                mask.SetMaximumNumberOfPoints(10)
                mask.RandomModeOff()
                mask.Update()
                mapper = vtkLabeledDataMapper()
                mapper.SetInputData(mask.GetOutput())
                mapper.SetLabelModeToLabelScalars()
                if vol.isIntegerDatatype(): f = '%i'
                else: f = '%.1f'
                if vol.acquisition.hasUnit():
                    f += ' {}'.format(vol.acquisition.getUnit())
                mapper.SetLabelFormat(f)
                prop = mapper.GetLabelTextProperty()
                prop.SetFontFamilyToArial()
                prop.ShadowOff()
                prop.SetJustificationToLeft()
                prop.SetInteriorLinesVisibility(True)
                prop.SetUseTightBoundingBox(False)
                prop.SetFontSize(14)
                prop.SetColor(self._lcolor)
                prop.SetOpacity(self._lalpha)
                mapper.Update()
                self._isolabels = vtkActor2D()
                # noinspection PyTypeChecker
                self._isolabels.SetMapper(mapper)
                self._renderer.AddActor(self._isolabels)
                self._renderwindow.Render()

    def _updateIsoLines(self) -> None:
        """
        Updates the display of isolines and their labels based on the current slice plane.
        """
        if self._volume is not None:
            if self._isoindex > -1:
                if self._isolines.GetVisibility():
                    plane = self._volumeslice.GetMapper().GetSlicePlane()
                    self._cutplane.SetNormal(plane.GetNormal())
                    self._cutplane.SetOrigin(plane.GetOrigin())
                    self._cutplane.Push(0.5)
                    self._isocutter.SetPlane(self._cutplane)
                    self._isocutter.Update()
                    self._isolines.GetMapper().SetInputData(self._isocutter.GetOutput())
                    self._isolines.GetMapper().Update()
                    mask = vtkMaskPoints()
                    mask.SetInputData(self._isocutter.GetOutput())
                    mask.SetOnRatio(400)
                    mask.SetMaximumNumberOfPoints(10)
                    mask.RandomModeOff()
                    mask.Update()
                    self._isolabels.GetMapper().SetInputData(mask.GetOutput())
                    self._isolabels.GetMapper().Update()
                    self._renderwindow.Render()

    # noinspection unresolved-references
    def _updateMeshes(self) -> None:
        """
        Updates the display of mesh slices based on the current slice plane and mesh visibility settings.
        """
        if self._volume is not None:
            if self._action['showMesh'].isChecked():
                n = self._meshes.count()
                if n > 0:
                    plane = self._volumeslice.GetMapper().GetSlicePlane()
                    self._cutplane.SetNormal(plane.GetNormal())
                    self._cutplane.SetOrigin(plane.GetOrigin())
                    self._cutplane.Push(0.5)
                    self._meshcutter.SetPlane(self._cutplane)
                    for mesh in self._meshes:
                        k = mesh.getName()
                        v = mesh.getVisibility()
                        self._meshslices[k].SetVisibility(v)
                        if v:
                            self._meshcutter.SetInputData(mesh.getPolyData())
                            self._meshcutter.Update()
                            polydata = vtkPolyData()
                            polydata.DeepCopy(self._meshcutter.GetOutput())
                            self._meshslices[k].GetMapper().SetInputData(polydata)
                            self._meshslices[k].GetMapper().Update()
                            prop = self._meshslices[k].GetProperty()
                            prop.SetColor(mesh.getColor())
                            prop.SetOpacity(mesh.getOpacity())
                self._renderwindow.Render()

    def _setCameraFocalDepth(self, p: list[float] | tuple[float, float, float] | int, signal: bool = True):
        """
        Overrides the base class method to also update isolines and mesh slices when the camera's focal depth changes.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        p : list[float] | tuple[float, float, float] | int
            new focal point coordinates or a relative step.
        signal : bool (optional)
            If True, emits the `CursorPositionChanged` signal for synchronization (default True).
        """
        super()._setCameraFocalDepth(p, signal)
        if self._isoindex > -1: self._updateIsoLines()
        if self._meshes is not None: self._updateMeshes()

    # Public synchronization event methods

    def synchroniseViewOverlayMethodCalled(self, obj: QWidget, function: str, param1: Any, param2: Any) -> None:
        """
        Synchronize a method call related to overlays from another SliceOverlayViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceOverlayViewWidget instance that emitted the signal.
        function : str
            name of the method called.
        param1 : Any
            first parameter passed to the method.
        param2 : Any
            second parameter passed to the method.
        """
        if obj != self and self.hasVolume():
            f = getattr(self, function)
            if param1 is None and param2 is None: f(signal=False)
            elif param2 is None: f(param1, signal=False)
            else: f(param1, param2, signal=False)

    def synchroniseTranslationsChanged(self, obj: QWidget, t: tuple[float, float, float], index: int) -> None:
        """
        Synchronize an overlay's translations from another SliceOverlayViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceOverlayViewWidget instance that emitted the signal.
        t : tuple[float, float, float]
            new translation (tx, ty, tz) of the overlay.
        index : int
            index of the affected overlay.
        """
        if obj != self and self.hasVolume():
            self.setTranslations(t, index, signal=False)

    def synchroniseRotationsChanged(self, obj: QWidget, r: tuple[float, float, float], index: int) -> None:
        """
        Synchronize an overlay's rotations from another `SliceOverlayViewWidget` instance.

        Parameters
        ----------
        obj : QWidget
            SliceOverlayViewWidget instance that emitted the signal.
        r : tuple[float, float, float]
            new rotation (rx, ry, rz) of the overlay (in degrees).
        index : int
            index of the affected overlay.
        """
        if obj != self and self.hasVolume():
            self.setRotations(r, index, deg=True, signal=False)

    def synchroniseIsoIndexChanged(self, obj: QWidget, index: int) -> None:
        """
        Synchronize the active isoline volume index from another SliceOverlayViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            TSliceOverlayViewWidget instance that emitted the signal.
        index : int
            index of the volume for isolines (-1 for none, 0 for reference, >0 for overlay).
        """
        if obj != self and self.hasVolume():
            self.setIsoIndex(index, signal=False)

    def synchroniseIsoValuesChanged(self, obj: QWidget, v: list[float]) -> None:
        """
        Synchronize the isoline values from another SliceOverlayViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceOverlayViewWidget instance that emitted the signal.
        v : list[float]
            list of float values defining the isolines.
        """
        if obj != self and self.hasVolume():
            self.setIsoValues(v, signal=False)

    def synchroniseIsoLinesColorChanged(self, obj: QWidget, c: list[float]) -> None:
        """
        Synchronize the isoline color from another SliceOverlayViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceOverlayViewWidget instance that emitted the signal.
        c : list[float]
            RGB color (tuple of r, g, b floats) of the isolines (0.0 to 1.0).
        """
        if obj != self and self.hasVolume():
            self.setIsoLinesColor(c, signal=False)

    def synchroniseIsoLinesOpacityChanged(self, obj: QWidget, v: float) -> None:
        """
        Synchronize the isoline opacity from another SliceOverlayViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceOverlayViewWidget instance that emitted the signal.
        v : float
            opacity of the isolines (0.0 to 1.0).
        """
        if obj != self and self.hasVolume():
            self.setIsoLinesOpacity(v, signal=False)

    def synchroniseMeshVisibilityChanged(self, obj: QWidget, v: bool) -> None:
        """
        Synchronize the visibility of meshes from another SliceOverlayViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            TSliceOverlayViewWidget instance that emitted the signal.
        v : bool
            True if meshes are visible, False otherwise.
        """
        if obj != self and self.hasVolume():
            self.setMeshVisibility(v, signal=False)

    # Public methods

    def updateRender(self) -> None:
        """
        Force a re-render of the VTK window, updating mesh displays if present.
        Currently, this method calls the superclass's implementation.
        """
        if self._meshes is not None: self._updateMeshes()
        super().updateRender()

    def displayOff(self) -> None:
        """
        Hide all display elements, including overlay-specific voxel value menus.
        Currently, this method calls the superclass's implementation.
        """
        super().displayOff()
        self._clearMenuVoxelOverlayValue()

    def setAlignCenters(self, v: bool) -> None:
        """
        Enable automatic alignment of new overlays by their centers.
        """
        if isinstance(v, bool): self._aligncenters = v
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def alignCentersOn(self) -> None:
        """
        Disable automatic alignment of new overlays by their centers.
        """
        self.setAlignCenters(True)

    def alignCentersOff(self) -> None:
        """
        Disables automatic alignment of new overlays by their centers.
        """
        self.setAlignCenters(False)

    def getAlignCenters(self) -> bool:
        """
        Check if automatic alignment of new overlays by their centers is enabled.

        Returns
        -------
        bool
            True if alignment is enabled, False otherwise.
        """
        return self._aligncenters

    def removeVolume(self) -> None:
        """
        Remove the main SisypheVolume, all overlays, and isolines from the viewport.
        Currently, this method calls the superclass's implementation.
        """
        self.removeAllOverlays()
        self.removeIsoLines()
        super().removeVolume()

    def addOverlay(self, volume: SisypheVolume, alpha: float = 0.5) -> None:
        """
        Adds a SisypheVolume as an overlay to the current viewport.

        Parameters
        ----------
        volume : SisypheVolume
            volume to add as an overlay.
        alpha : float, optional
            opacity of the overlay (0.0 to 1.0). Defaults to 0.5.
        """
        if self._volume is not None:
            if volume not in self._ovl:
                self._ovl.append(volume)
                ovlslice = self._addReslice(volume, alpha)
                ovlslice.GetProperty().SetLayerNumber(len(self._ovlslices) + 1)
                # < Revision 27/05/2025
                ovlslice.SetObjectName(volume.getArrayID())
                # Revision 27/05/2025 >
                self._ovlslices.append(ovlslice)
                self._addToMenuVoxelOverlayValue(volume)
                self._renderwindow.Render()
                # self.OverlayListChanged.emit()
        else: raise ValueError('reference volume must be set before overlay.')

    def getOverlayCount(self) -> int:
        """
        Get the number of overlays currently displayed.

        Returns
        -------
        int
            total number of overlays.
        """
        return len(self._ovl)

    def hasOverlay(self) -> bool:
        """
        Check if there are any overlays currently displayed.

        Returns
        -------
        bool
            True if at least one overlay exists, False otherwise.
        """
        return len(self._ovl) > 0

    def removeOverlay(self, o: int | SisypheVolume) -> None:
        """
        Remove a specific overlay from the viewport.

        Parameters
        ----------
        o : int | SisypheVolume
            overlay to remove, identified by its index or SisypheVolume instance.
        """
        if self.hasOverlay():
            if isinstance(o, int):
                if 0 <= o < len(self._ovl):
                    o = self._ovl[o]
            if isinstance(o, SisypheVolume):
                if o in self._ovl:
                    # Remove isolines
                    if self._isoindex > 0:
                        if self._isoindex == self.getOverlayIndex(o) + 1:
                            self.setIsoIndex(-1, signal=True)
                            # self.removeIsoLines()
                    # Remove overlay
                    self._ovl.remove(o)
                    self._removeSlice(o)
                    self._removeFromMenuVoxelOverlayValue(o)
                    # Update display
                    self._renderwindow.Render()
                    # Signal
                    # self.OverlayListChanged.emit()

    def removeAllOverlays(self) -> None:
        """
        Removes all overlays from the viewport.
        """
        if self.hasOverlay():
            # Remove isolines
            if self._isoindex > 0:
                self.setIsoIndex(-1, signal=True)
            # Remove overlay collection
            self._ovl.clear()
        # Remove overlay vtkImageSlices
        if len(self._ovlslices) > 0:
            i: cython.int
            for i in range(len(self._ovlslices)-1, -1, -1):
                slc = self._ovlslices[i]
                if self._stack.HasImage(slc):
                    self._stack.RemoveImage(slc)
                self._ovlslices.remove(slc)
                del slc
        # Update display
        self._renderwindow.Render()
        # Signal
        # self.OverlayListChanged.emit()
        self._clearMenuVoxelOverlayValue()

    def getOverlayIndex(self, o: SisypheVolume) -> int | None:
        """
        Gets the index of a given overlay volume in the collection.

        Parameters
        ----------
        o : SisypheVolume
            overlay volume to find.

        Returns
        -------
        int | None
            index of the overlay, or None if not found.
        """
        if self.hasOverlay():
            if isinstance(o, SisypheVolume):
                if o in self._ovl: return self._ovl.index(o)
                else: return None
            else: raise TypeError('Parameter type {} is not SisypheVolume.'.format(type(o)))
        else: raise AttributeError('No overlay.')

    def getOverlayFromIndex(self, index: int) -> SisypheVolume:
        """
        Get an overlay volume by its index.

        Parameters
        ----------
        index : int
            index of the overlay to retrieve.

        Returns
        -------
        SisypheVolume
            SisypheVolume instance at the specified index.
        """
        if self.hasOverlay():
            if 0 <= index < len(self._ovl): return self._ovl[index]
            else: raise ValueError('Index parameter is out of range.')
        else: raise AttributeError('No overlay')

    def getVtkImageSliceOverlayList(self) -> list[vtkImageSlice]:
        """
        Get a list of all vtkImageSlice actors representing the overlays.

        Returns
        -------
        list[vtkImageSlice]
            list of VTK image slice actors.
        """
        return self._ovlslices

    def getVtkImageSliceOverlay(self, index: int) -> vtkImageSlice:
        """
        Get a specific vtkImageSlice actor for an overlay by its index.

        Parameters
        ----------
        index : int
            index of the overlay slice to retrieve.

        Returns
        -------
        vtkImageSlice
            vtkImageSlice actor.
        """
        if self.hasOverlay():
            if 0 <= index < len(self._ovlslices): return self._ovlslices[index]
            else: raise ValueError('Index parameter is out of range.')
        else: raise AttributeError('No overlay')

    def hasVtkImageSliceOverlay(self, o: vtkImageSlice) -> int | None:
        """
        Check if a given vtkImageSlice is present in the list of overlay slices.

        Parameters
        ----------
        o : vtkImageSlice
            vtkImageSlice to check for.

        Returns
        -------
        int | None
            index of the slice if found, otherwise None.
        """
        if isinstance(o, vtkImageSlice):
            if o in self._ovlslices: return self._ovlslices.index(o)
            else: return None
        else: raise TypeError('Parameter type {} is not vtkImageSlice.'.format(type(o)))

    def getOverlayCollection(self) -> SisypheVolumeCollection:
        """
        Get the collection of SisypheVolume instances representing the overlays.

        Returns
        -------
        SisypheVolumeCollection
            collection of overlay volumes.
        """
        return self._ovl

    def setOverlayOpacity(self, o: int | SisypheVolume, alpha: float, signal: bool = True) -> None:
        """
        Set the opacity of a specific overlay.

        Parameters
        ----------
        o : int | SisypheVolume
            overlay to modify, identified by its index or SisypheVolume instance.
        alpha : float
            new opacity value (0.0 to 1.0).
        signal : bool (optional)
            If True, emits the `ViewOverlayMethodCalled` signal for synchronization (default True).
        """
        if isinstance(alpha, float):
            if self.hasOverlay():
                if isinstance(o, SisypheVolume):
                    if o in self._ovl: o = self._ovl.index(o)
                if isinstance(o, int):
                    self._ovlslices[o].GetProperty().SetOpacity(alpha)
                    self._renderwindow.Render()
                else: raise TypeError('first parameter type {} is not int or SisypheVolume.'.format(type(o)))
                if signal:
                    # noinspection PyUnresolvedReferences
                    self.ViewOverlayMethodCalled.emit(self, 'setOverlayOpacity', o, alpha)
        else: raise TypeError('second parameter type {} is not float.'.format(type(alpha)))

    def getOverlayOpacity(self, o: int | SisypheVolume) -> float | None:
        """
        Get the current opacity of a specific overlay.

        Parameters
        ----------
        o : int | SisypheVolume
            overlay to query, identified by its index or SisypheVolume instance.

        Returns
        -------
        float | None
            opacity value (0.0 to 1.0), or None if the overlay is not found.
        """
        if self.hasOverlay():
            if isinstance(o, int):
                if 0 <= o < len(self._ovl):
                    o = self._ovl[o]
            if isinstance(o, SisypheVolume):
                if o in self._ovl:
                    index = self._ovl.index(o)
                    self._ovlslices[index].GetProperty().GetOpacity()
        else: raise AttributeError('No overlay')

    def setOverlayVisibility(self, o: int | SisypheVolume, v: bool, signal: bool = True) -> None:
        """
        Set the visibility of a specific overlay.

        Parameters
        ----------
        o : int | SisypheVolume
            overlay to modify, identified by its index or SisypheVolume instance.
        v : bool
            True to make the overlay visible, False to hide it.
        signal : bool (optional)
            If True, emits the `ViewOverlayMethodCalled` signal for synchronization (default True).
        """
        if isinstance(v, bool):
            if self.hasOverlay():
                if isinstance(o, SisypheVolume):
                    if o in self._ovl: o = self._ovl.index(o)
                if isinstance(o, int):
                    self._ovlslices[o].SetVisibility(v)
                    self._renderwindow.Render()
                else: raise TypeError('first parameter type {} is not int or SisypheVolume.'.format(type(o)))
                if signal:
                    # noinspection PyUnresolvedReferences
                    self.ViewOverlayMethodCalled.emit(self, 'setOverlayVisibility', o, v)
        else: raise TypeError('second parameter type {} is not bool.'.format(type(v)))

    def setOverlayVisibilityOn(self, o: int | SisypheVolume) -> None:
        """
        Make a specific overlay visible.

        Parameters
        ----------
        o : int | SisypheVolume
            overlay to make visible identified by its index or SisypheVolume instance.
        """
        self.setOverlayVisibility(o, True)

    def setOverlayVisibilityOff(self, o: int | SisypheVolume) -> None:
        """
        Hide a specific overlay.

        Parameters
        ----------
        o : int | SisypheVolume
            overlay to hide identified by its index or SisypheVolume instance.
        """
        self.setOverlayVisibility(o, False)

    def getOverlayVisibility(self, o: int | SisypheVolume) -> bool | None:
        """
        Get the current visibility state of a specific overlay.

        Parameters
        ----------
        o : int | SisypheVolume
            overlay to query, identified by its index or SisypheVolume instance.

        Returns
        -------
        bool | None
            True if the overlay is visible, False otherwise, or None if not found.
        """
        if self.hasOverlay():
            if isinstance(o, int):
                if 0 <= o < len(self._ovl):
                    o = self._ovl[o]
            if isinstance(o, SisypheVolume):
                if o in self._ovl:
                    index = self._ovl.index(o)
                    return self._ovlslices[index].GetVisibility()
                else: raise ValueError('Overlay is not in widget.')
            else: raise TypeError('Parameter type {} is not int or SisypheVolume.'.format(type(o)))
        else: raise AttributeError('No overlay')

    def setInfoOverlayValueVisibility(self, name: str, signal: bool = True) -> None:
        """
        Set which overlay's voxel value should be displayed in the information area.

        Parameters
        ----------
        name : str
            name of the overlay volume whose voxel value should be displayed. Use 'No' to hide overlay voxel value
            information.
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        if isinstance(name, str):
            self._ovlvalue = None
            # Update checked item in menu
            actions = self._group_menuOverlayVoxel.actions()
            for action in actions:
                if action.text() == name:
                    action.setChecked(True)
                    break
            # Update overlay
            for ovl in self._ovl:
                if ovl.getName() == name:
                    self._ovlvalue = ovl
                    # < Revision 19/10/2024
                    # trf fixed to overlay, and not overlay to fixed
                    if ovl.hasSameID(self._volume): self._ovlvaluetrf = None
                    else: self._ovlvaluetrf = self._volume.getTransformFromID(ovl.getID())
                    # Revision 19/10/2024 >
                    break
            self._updateBottomRightInfo()
            if signal:
                # noinspection unresolved-references
                self.ViewMethodCalled.emit(self, 'setInfoOverlayValueVisibility', name)
        else: raise TypeError('parameter type {} is not str.'.format(type(name)))

    def setInfoOverlayValueVisibilityOff(self, signal: bool = True) -> None:
        """
        Hide the overlay voxel value information from the display viewport.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        self.setInfoOverlayValueVisibility('No', signal)

    def getInfoOverlayValueVisibility(self) -> str:
        """
        Get the name of the overlay whose voxel value is currently displayed in the viewport.

        Returns
        -------
        str
            name of the active overlay for voxel value display, or 'No' if none.
        """
        # noinspection unresolved-references
        return self._group_menuOverlayVoxel.checkedAction().text()

    def setOverlayColorbar(self, index: int = 0, signal: bool = True) -> None:
        """
        Set the colorbar to display the lookup table of a specific overlay.

        Parameters
        ----------
        index : int (optional)
            index of the overlay whose colorbar should be displayed (default 0).
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        if self.hasVolume():
            # < Revision 05/09/2024
            n = self.getOverlayCount()
            if index < 0: index = n + index
            # Revision 05/09/2024 >
            if n > 0 and 0 <= index < n:
                ovl = self._ovl[index]
                self._colorbar.SetLookupTable(ovl.display.getVTKLUT())
                if ovl.isIntegerDatatype(): self._colorbar.SetLabelFormat('%5.0f')
                else: self._colorbar.SetLabelFormat('%5.2f')
                # < Revision 06/03/2026
                self._renderwindow.Render()
                if signal:
                    # noinspection unresolved-references
                    self.ViewMethodCalled.emit(self, 'setOverlayColorbar', index)
                # Revision 06/03/2026 >
            else: raise IndexError('index parameter value {} is out of range.'.format(index))

    def setVolumeColorbar(self, signal: bool = True) -> None:
        """
        Set the colorbar to display the lookup table of the main reference volume.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        if self.hasVolume():
            self._colorbar.SetLookupTable(self._volume.display.getVTKLUT())
            if self._volume.isIntegerDatatype(): self._colorbar.SetLabelFormat('%5.0f')
            else: self._colorbar.SetLabelFormat('%5.2f')
            # < Revision 06/03/2026
            self._renderwindow.Render()
            if signal:
                # noinspection unresolved-references
                self.ViewMethodCalled.emit(self, 'setVolumeColorbar', None)
            # Revision 06/03/2026 >

    def setTransform(self, trf: SisypheTransform, index: int = 0) -> None:
        """
        Apply a SisypheTransform geomatric transformation to a specific overlay.

        Parameters
        ----------
        trf : SisypheTransform
            geometric transformation to apply.
        index : int (optional)
            index of the overlay to transform (default 0).

        Raises
        ------
        TypeError
            If `trf` is not a `SisypheTransform`.
        IndexError
            If the index is out of range.
        """
        # < Revision 05/09/2024
        n = self.getOverlayCount()
        if index < 0: index = n + index
        # Revision 05/09/2024 >
        if n > 0 and 0 <= index < n:
            if isinstance(trf, SisypheTransform):
                t = trf.getTranslations()
                self.setTranslations(t, index)
                r = trf.getRotations(deg=True)
                self.setRotations(r, index, deg=True)
            else: raise TypeError('parameter type {} is not SisypheTransform.'.format(type(trf)))
        else: raise IndexError('index parameter value {} is out of range.'.format(index))

    def getTransform(self, index: int = 0) -> SisypheTransform:
        """
        Get the SisypheTransform representing the current geometric transformation applied to a specific overlay.

        Parameters
        ----------
        index : int (optional)
            index of the overlay to query (default 0).

        Returns
        -------
        SisypheTransform
            geometric transformation applied to specified overlay.
        """
        # < Revision 05/09/2024
        n = self.getOverlayCount()
        if index < 0: index = n + index
        # Revision 05/09/2024 >
        if n > 0 and 0 <= index < n:
            trf = SisypheTransform()
            img = self._ovl[index]
            trf.setAttributesFromFixedVolume(img)
            t = self.getTranslations(index)
            # trf.setTranslations(t[0], t[1], t[2])
            trf.setTranslations(t)
            r = self.getRotations(index, deg=True)
            # trf.setRotations(r[0], r[1], r[2], deg=True)
            trf.setRotations(r, deg=True)
            return trf
        else: raise IndexError('index parameter value {} is out of range.'.format(index))

    def setVTKTransform(self, trf: vtkTransform, index: int = 0) -> None:
        """
        Apply a vtkTransform geomatric transformation to a specific overlay.

        Parameters
        ----------
        trf : vtkTransform
            geometric transformation to apply.
        index : int (optional)
            index of the overlay to transform (default 0).
        """
        # < Revision 05/09/2024
        n = self.getOverlayCount()
        if index < 0: index = n + index
        # Revision 05/09/2024 >
        if n > 0 and 0 <= index < n:
            if isinstance(trf, vtkTransform):
                t = trf.GetPosition()
                self.setTranslations(t, index)
                r = trf.GetOrientation()
                self.setRotations(r, index, deg=True)
            else: raise TypeError('parameter type {} is not vtkTransform.'.format(type(trf)))
        else: raise IndexError('index parameter value {} is out of range.'.format(index))

    def getVTKTransform(self, index: int = 0) -> vtkTransform:
        """
        Get the vtkTransform representing the current geometric transformation applied to a specific overlay.

        Parameters
        ----------
        index : int (optional)
            index of the overlay to query (default 0).

        Returns
        -------
        vtkTransform
            geometric transformation applied to specified overlay.
        """
        # < Revision 05/09/2024
        n = self.getOverlayCount()
        if index < 0: index = n + index
        # Revision 05/09/2024 >
        if n > 0 and 0 <= index < n:
            trf = vtkTransform()
            t = self.getTranslations(index)
            # noinspection PyUnresolvedReferences
            trf.SetPosition(t[0], t[1], t[2])
            r = self.getRotations(index, deg=True)
            # noinspection PyUnresolvedReferences
            trf.SetOrientation(r[0], r[1], r[2])
            return trf
        else: raise IndexError('index parameter value {} is out of range.'.format(index))

    def setTranslations(self,
                        t: list[float] | tuple[float, float, float],
                        index: int | None = 0,
                        signal: bool = True) -> None:
        """
        Set the translations for one or all overlays.

        Parameters
        ----------
        t : list[float] | tuple[float, float, float]
            new translations (tx, ty, tz).
        index : int | None (optional)
            index of the overlay to translate. If None, all overlays with the same FOV as the first overlay are
            translated (default 0).
        signal : bool (optional)
            If True, emits the TranslationsChanged signal for synchronization (default True).
        """
        if isinstance(t, list): t = tuple(t)
        if isinstance(t, tuple):
            n = self.getOverlayCount()
            if index is None:
                i: cython.int
                for i in range(n):
                    if self._ovl[i].hasSameFieldOfView(self._ovl[0]):
                        self._ovlslices[i].SetPosition(t[0], t[1], t[2])
                        self._ovl[i].getVTKImage().Modified()
            else:
                # < Revision 05/09/2024
                if index < 0: index = n + index
                # Revision 05/09/2024 >
                if 0 <= index < n:
                    self._ovlslices[index].SetPosition(t[0], t[1], t[2])
                    self._ovl[index].getVTKImage().Modified()
                else: raise IndexError('index parameter value {} is out of range.'.format(index))
            self._renderwindow.Render()
            self._updateTooltip()
            if signal:
                # noinspection PyUnresolvedReferences
                self.TranslationsChanged.emit(self, t, index)
        else: raise TypeError('parameter type {} is not list or tuple.'.format(type(t)))

    def getTranslations(self, index: int = 0) -> tuple[float, float, float]:
        """
        Get the current translations applied to a specific overlay.

        Parameters
        ----------
        index : int (optional)
            index of the overlay to query (default 0).

        Returns
        -------
        tuple[float, float, float]
            translations (tx, ty, tz) applied to specified overlay.
        """
        # < Revision 05/09/2024
        n = self.getOverlayCount()
        if index < 0: index = n + index
        # Revision 05/09/2024 >
        if n > 0 and 0 <= index < n:
            return self._ovlslices[index].GetPosition()
        else: raise IndexError('index parameter value {} is out of range.'.format(index))

    def setRotations(self,
                     r: list[float] | tuple[float, float, float],
                     index: int | None = 0,
                     deg: bool = True,
                     signal: bool = True) -> None:
        """
        Set the rotations for one or all overlays.

        Parameters
        ----------
        r : list[float] | tuple[float, float, float]
            new rotations (rx, ry, rz).
        index : int | None (optional)
            index of the overlay to rotate. If None, all overlays with the same FOV as the first overlay are
            translated (default 0).
        deg : bool (optional)
            If True, rotations are in degrees; otherwise, in radians (default True).
        signal : bool (optional)
            If True, emits the RotationsChanged signal for synchronization (default True).
        """
        if isinstance(r, list): r = tuple(r)
        if isinstance(r, tuple):
            n = self.getOverlayCount()
            if index is None:
                if not deg: r = (degrees(r[0]), degrees(r[1]), degrees(r[2]))
                i: cython.int
                for i in range(n):
                    if self._ovl[i].hasSameFieldOfView(self._ovl[0]):
                        self._ovlslices[i].SetOrientation(r[0], r[1], r[2])
                        self._ovl[i].getVTKImage().Modified()
            else:
                # < Revision 05/09/2024
                if index < 0: index = n + index
                # Revision 05/09/2024 >
                if 0 <= index < n:
                    self._ovlslices[index].SetOrientation(r[0], r[1], r[2])
                    self._ovl[index].getVTKImage().Modified()
                else: raise IndexError('index parameter value {} is out of range.'.format(index))
            self._renderwindow.Render()
            self._updateTooltip()
            if signal:
                # noinspection PyUnresolvedReferences
                self.RotationsChanged.emit(self, r, index)
        else: raise TypeError('parameter type {} is not list or tuple.'.format(type(r)))

    def getRotations(self, index: int = 0, deg: bool = True) -> tuple[float, float, float]:
        """
        Get the current rotations applied to a specific overlay.

        Parameters
        ----------
        index : int (optional)
            index of the overlay to query (default 0).
        deg : bool (optional)
            If True, rotations are in degrees; otherwise, in radians (default True).

        Returns
        -------
        tuple[float, float, float]
            rotations (tx, ty, tz) applied to specified overlay.
        """
        # < Revision 05/09/2024
        n = self.getOverlayCount()
        if index < 0: index = n + index
        # Revision 05/09/2024 >
        if n > 0 and 0 <= index < n:
            if deg: return self._ovlslices[0].GetOrientation()
            else:
                rx, ry, rz = self._ovlslices[0].GetOrientation()
                return radians(rx), radians(ry), radians(rz)
        else: raise IndexError('index parameter value {} is out of range.'.format(index))

    def setMoveOverlayToTranslate(self, signal: bool = True) -> None:
        """
        Set the 'Move overlay' mode to allow translation of overlays.
        In this mode, overlay volume can be moved with mouse.

        Parameters
        ----------
        signal : bool, optional
            If True, emits the ViewOverlayMethodCalled signal for synchronization (default True).
        """
        self._moveOverlayFlag = 1
        self._action['moveoverlayflag'].setChecked(True)
        if signal:
            # noinspection PyUnresolvedReferences
            self.ViewOverlayMethodCalled.emit(self, 'setMoveOverlayToTranslate', None, None)

    def setMoveOverlayToRotate(self, signal: bool = True) -> None:
        """
        Set the 'Move overlay' mode to allow rotation of overlays.
        In this mode, overlay volume can be rotated with mouse.

        Parameters
        ----------
        signal : bool, optional
            If True, emits the ViewOverlayMethodCalled signal for synchronization (default True).
        """
        self._moveOverlayFlag = 2
        self._action['moveoverlayflag'].setChecked(True)
        if signal:
            # noinspection PyUnresolvedReferences
            self.ViewOverlayMethodCalled.emit(self, 'setMoveOverlayToRotate', None, None)

    def setMoveOverlayOff(self, signal: bool = True) -> None:
        """
        Disable the 'Move overlay' interaction mode.

        Parameters
        ----------
        signal : bool, optional
            If True, emits the ViewMethodCalled signal for synchronization (default True).

        """
        self.setNoActionFlag(signal)

    def setMoveOverlayFlag(self, signal: bool = True) -> None:
        """
        Activate the 'Move overlay' interaction mode.
        In this mode, overlay volume can be moved or rotated with mouse.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ViewOverlayMethodCalled signal for synchronization (default True).
        """
        if self.hasOverlay():
            self._action['moveoverlayflag'].setChecked(True)
            if signal:
                # noinspection PyUnresolvedReferences
                self.ViewOverlayMethodCalled.emit(self, 'setMoveOverlayFlag', None, None)
        else: raise AttributeError('No overlay')

    def getMoveOverlayFlag(self) -> bool:
        """
        Check if the 'Move overlay' interaction mode is currently active.
        In this mode, overlay volume can be moved or rotated with mouse.

        Returns
        -------
        bool
            True if 'Move overlay' is active, False otherwise.
        """
        return self._action['moveoverlayflag'].isChecked()

    # < Revision 10/03/2026
    # add setOverlayColorbarAvailability method
    def setOverlayColorbarAvailability(self, v: bool = True, signal: bool = True):
        """
        Choose whether the overlay color bar can be displayed in place of the volume color bar.
        if True, the colorbar is updated when the _menuOverlayVoxelTriggered method is called.
        However, the colorbar change is forced by the direct call to the setOverlayColorbar method, even if
        OverlayColorbarAvailability is False.

        Parameters
        ----------
        v : bool
            True if overlay colorbar can be displayed.
        signal : bool (optional)
            If True, emits the ViewOverlayMethodCalled signal for synchronization (default True).
        """
        self._colorbarOverlayFlag = v
        if signal:
            # noinspection PyUnresolvedReferences
            self.ViewOverlayMethodCalled.emit(self, 'setOverlayColorbarAvailability', v, None)
    # Revision 10/03/2026 >

    # < Revision 10/03/2026
    # add getOverlayColorbarAvailability method
    def getOverlayColorbarAvailability(self) -> bool:
        """
        Check if the overlay colorbar can be displayed in place of the volume colorbar.
        if True, the colorbar is updated when the _menuOverlayVoxelTriggered method is called.
        However, the colorbar change is forced by the direct call to the setOverlayColorbar method, even if
        OverlayColorbarAvailability is False.

        Returns
        -------
        bool
            True if overlay colorbar can be displayed.
        """
        return self._colorbarOverlayFlag
    # Revision 10/03/2026 >

    # Public mesh methods

    def getMeshCollection(self) -> SisypheMeshCollection:
        """
        Get the collection of SisypheMesh instances associated with this widget.

        Returns
        -------
        SisypheMeshCollection
            collection of meshes.
        """
        return self._meshes

    def setMeshCollection(self, mesh: SisypheMeshCollection) -> None:
        """
        Set the collection of SisypheMesh instances for this widget.

        Parameters
        ----------
        mesh : SisypheMeshCollection
            new collection of meshes.
        """
        if isinstance(mesh, SisypheMeshCollection):
            self._meshes = mesh
            self._action['showMesh'].setVisible(True)
        else: raise TypeError('parameter type {} is not SisypheMeshCollection'.format(type(mesh)))

    def hasMesh(self) -> bool:
        """
        Check if there are any SisypheMesh instances associated with this widget.

        Returns
        -------
        bool
            True if at least one SisypheMesh instance exists, False otherwise.
        """
        # noinspection unresolved-references
        return not self._meshes.isEmpty()

    def getNumberOfMeshes(self) -> int:
        """
        Get the number of SisypheMesh instances associated with this widget.

        Returns
        -------
        int
            total number of SisypheMesh instances.
        """
        return len(self._meshes)

    def setMeshVisibility(self, v: bool, signal: bool = True)-> None:
        """
        Set the visibility of all SisypheMesh instances associated with this widget.

        Parameters
        ----------
        v : bool
            True to make meshes visible, False to hide them.
        signal : bool (optional)
            If True, emits the MeshVisibilityChanged signal for synchronization (default True).
        """
        self._action['showMesh'].setChecked(v)
        if self._meshes is not None:
            if self._meshslices is not None and len(self._meshslices) > 0:
                for mesh in self._meshslices.values():
                    mesh.SetVisibility(v)
                if v: self._updateMeshes()
                else: self._renderwindow.Render()
        if signal:
            # noinspection PyUnresolvedReferences
            self.MeshVisibilityChanged.emit(self, v)

    def getMeshVisibility(self) -> bool:
        """
        Check if SisypheMesh instances associated with this widget are currently visible.

        Returns
        -------
        bool
            True if SisypheMesh instances are visible, False otherwise.
        """
        return self._action['showMesh'].isChecked()

    # < Revision 23/03/2025
    def removeAllMeshes(self) -> None:
        """
        Remove all SisypheMesh instances from the widget.
        """
        if self._meshes is not None:
            if len(self._meshslices) > 0:
                keys = list(self._meshslices.keys())
                for k in keys:
                    slcmesh = self._meshslices.pop(k)
                    self._renderer.RemoveActor(slcmesh)
                    del slcmesh
            self._renderwindow.Render()
        self._action['showMesh'].setChecked(False)
    # Revision 23/03/2025 >

    # < Revision 23/03/2025
    def removeMesh(self, mesh: SisypheMesh) -> None:
        """
        Remove a specific SisypheMesh instances from the widget.

        Parameters
        ----------
        mesh : SisypheMesh
            SisypheMesh instance to remove.
        """
        if self._meshes is not None:
            k = mesh.getName()
            if k in self._meshslices:
                slcmesh = self._meshslices.pop(k)
                self._renderer.RemoveActor(slcmesh)
                del slcmesh
            self._renderwindow.Render()
        if len(self._meshslices) == 0:
            self._action['showMesh'].setChecked(False)
    # Revision 23/03/2025 >

    # < Revision 27/03/2025
    def addMesh(self, mesh: SisypheMesh) -> None:
        """
        Add a new SisypheMesh instance to the widget.

        Parameters
        ----------
        mesh : SisypheMesh
            SisypheMesh instance to add.
        """
        if isinstance(mesh, SisypheMesh):
            if mesh.getReferenceID() == self._volume.getID():
                if mesh not in self._meshes:
                    plane = self._volumeslice.GetMapper().GetSlicePlane()
                    self._cutplane.SetNormal(plane.GetNormal())
                    self._cutplane.SetOrigin(plane.GetOrigin())
                    self._cutplane.Push(0.5)
                    self._meshcutter.SetPlane(self._cutplane)
                    self._meshcutter.SetInputData(mesh.getPolyData())
                    self._meshcutter.Update()
                    polydata = vtkPolyData()
                    polydata.DeepCopy(self._meshcutter.GetOutput())
                    slcmesh = vtkActor()
                    mapper = vtkPolyDataMapper()
                    mapper.SetInputData(polydata)
                    mapper.ScalarVisibilityOff()
                    slcmesh.SetMapper(mapper)
                    slcmesh.SetVisibility(False)
                    mapper.Update()
                    prop = slcmesh.GetProperty()
                    prop.SetLineWidth(3)
                    prop.SetColor(mesh.getColor())
                    prop.SetOpacity(mesh.getOpacity())
                    prop.SetInterpolationToFlat()
                    prop.SetRepresentationToWireframe()
                    prop.EdgeVisibilityOff()
                    prop.VertexVisibilityOff()
                    prop.ShadingOff()
                    self._meshslices[mesh.getName()] = slcmesh
                    self._renderer.AddActor(slcmesh)
            else: raise ValueError('mesh ID {} is different from the volume ID'.format(mesh.getReferenceID()))
        else: raise TypeError('parameter type {} is not SisypheMesh'.format(type(mesh)))
        # Revision 27/03/2025 >

    # Public iso-value methods

    def getIsoIndex(self) -> int:
        """
        Get the index of the SisypheVolume currently used for displaying isolines.

        Returns
        -------
        int

            - -1 if no isolines are displayed.
            - 0 if isolines are from the reference SisypheVolume.
            - >0 if isolines are from an overlay SisypheVolume (index + 1).
        """
        return self._isoindex

    def setIsoIndex(self, v: int, signal: bool = True) -> None:
        """
        Set the SisypheVolume to be used for displaying isolines.

        Parameters
        ----------
        v : int

            - -1 to hide isolines.
            - 0 to display isolines from the reference volume.
            - >0 to display isolines from an overlay volume (index + 1).

        signal : bool (optional)
            If True, emits the IsoIndexChanged signal for synchronization (default True).
        """
        if self.hasVolume():
            if v < 0:
                self._isoindex = -1
            elif v == 0:
                self._isoindex = 0
                self._isocontour.SetInputData(self._volume.getVTKImage())
                self._isocontour.Update()
                self._initIsoLines()
            elif self._ovl.count() >= v > 0:
                self._isoindex = v
                ovl = self._ovl[v-1]
                self._isocontour.SetInputData(ovl.getVTKImage())
                self._isocontour.Update()
                self._initIsoLines()
            if self._isoindex < 0:
                self.removeIsoLines()
                self._renderwindow.Render()
            if signal:
                # noinspection PyUnresolvedReferences
                self.IsoIndexChanged.emit(self, self._isoindex)

    def setIsoValues(self, iso: list[float], signal: bool = True) -> None:
        """
        Set the specific values at which isolines should be generated.

        Parameters
        ----------
        iso : list[float]
            list of float values defining the isolines.
        signal : bool (optional)
            If True, emits the IsoValuesChanged signal for synchronization (default True).
        """
        if len(iso) > 0:
            n = len(iso)
            self._isocontour.SetNumberOfContours(n)
            i: cython.int
            for i in range(n):
                self._isocontour.SetValue(i, iso[i])
            if signal:
                # noinspection PyUnresolvedReferences
                self.IsoValuesChanged.emit(self, iso)

    def setIsoLinesColor(self, c: list[float], signal: bool = True) -> None:
        """
        Set the color of the isolines and their labels.

        Parameters
        ----------
        c : list[float]
            RGB color as a list of 3 floats (0.0 to 1.0).
        signal : bool, optional
            If True, emits the IsoLinesColorChanged signal for synchronization (default True).
        """
        self._isolines.GetProperty().SetColor(c)
        self._isolabels.GetMapper().GetLabelTextProperty().SetColor(c)
        self._isolabels.GetMapper().Update()
        self._renderwindow.Render()
        if signal:
            # noinspection PyUnresolvedReferences
            self.IsoLinesColorChanged.emit(self, c)

    def getIsoLinesColor(self) -> list[float]:
        """
        Get the current color of the isolines.

        Returns
        -------
        list[float]
            RGB color as a list of 3 floats.
        """
        return self._isolines.GetProperty().GetColor()

    def setIsoLinesOpacity(self, v: float, signal: bool = True) -> None:
        """
        Set the opacity of the isolines and their labels.

        Parameters
        ----------
        v : float
            opacity value (0.0 to 1.0).
        signal : bool (optional)
            If True, emits the IsoLinesOpacityChanged signal for synchronization (default True).
        """
        self._isolines.GetProperty().SetOpacity(v)
        self._isolabels.GetMapper().GetLabelTextProperty().SetOpacity(v)
        self._isolabels.GetMapper().Update()
        self._renderwindow.Render()
        if signal:
            # noinspection PyUnresolvedReferences
            self.IsoLinesOpacityChanged.emit(self, v)

    def getIsoLinesOpacity(self) -> float:
        """
        Get the current opacity of the isolines.

        Returns
        -------
        float
            opacity value.
        """
        return self._isolines.GetProperty().GetOpacity()

    def getIsoValues(self) -> list[float]:
        """
        Get the current values at which isolines are generated.

        Returns
        -------
        list[float]
            list of float values.
        """
        r = list()
        n = self._isocontour.GetNumberOfContours()
        if n > 0:
            i: cython.int
            for i in range(n):
                r.append(self._isocontour.GetValue(i))
        return r

    def getIsoLinesVisibility(self) -> bool:
        """
        Check if isolines are currently visible.

        Returns
        -------
        bool
            True if isolines are visible, False otherwise.
        """
        return self._isoindex > -1

    def removeIsoLines(self) -> None:
        """
        Remove all isolines and their labels from the viewport.
        """
        if self._isolines is not None:
            self._renderer.RemoveActor(self._isolines)
            del self._isolines
            self._isolines = None
        if self._isolabels is not None:
            self._renderer.RemoveActor(self._isolabels)
            del self._isolabels
            self._isolabels = None
        self._isoindex = -1

    # Private vtk event methods

    def _onLeftPressEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles the left mouse button press VTK event for overlay manipulation.
        Determines whether to translate or rotate an overlay based on mouse click position.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (LeftButtonPressEvent).
        """
        if self.hasOverlay() and self.getMoveOverlayFlag():
            interactorstyle = self._window.GetInteractorStyle()
            self._mousepos0 = interactorstyle.GetLastPos()
            self._rotations0 = self.getRotations(deg=True, index=0)
            self._translations0 = self.getTranslations(index=0)
            # Set type of movement
            d1 = self._ovl[0].getFieldOfView()[1] / 4
            p = list(self._getWorldFromDisplay(self._mousepos0[0], self._mousepos0[1]))
            f = self._ovlslices[0].GetCenter()
            d = 2 - self._orient
            p[d] = f[d]
            d2 = sqrt(pow(p[0] - f[0], 2) +
                      pow(p[1] - f[1], 2) +
                      pow(p[2] - f[2], 2))
            if d2 < d1:
                # Translate, if click close to center
                self._moveOverlayFlag = 1
                super()._onLeftPressEvent(obj, evt_name)
            else:
                # Rotate, if click close to edge
                self._moveOverlayFlag = 2
        else: super()._onLeftPressEvent(obj, evt_name)

    def _onMouseMoveEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles the mouse move VTK event for overlay manipulation.
        Performs translations or rotations of the active overlay based on the _moveOverlayFlag and mouse movement.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (MouseMoveEvent).
        """
        if self.hasOverlay() and self.getMoveOverlayFlag() and self._mousepos0 is not None:
            interactorstyle = self._window.GetInteractorStyle()
            if interactorstyle.GetButton() == 1:
                last = interactorstyle.GetLastPos()
                # Translate
                if self._moveOverlayFlag == 1:
                    plast = list(self._getWorldFromDisplay(last[0], last[1]))
                    pfirst = list(self._getWorldFromDisplay(self._mousepos0[0],  self._mousepos0[1]))
                    f = self._renderer.GetActiveCamera().GetFocalPoint()
                    d = 2 - self._orient
                    plast[d] = f[d]
                    pfirst[d] = f[d]
                    self.setTranslations((self._translations0[0] + plast[0] - pfirst[0],
                                          self._translations0[1] + plast[1] - pfirst[1],
                                          self._translations0[2] + plast[2] - pfirst[2]), index=0)
                # Rotate
                elif self._moveOverlayFlag == 2:
                    c = self._ovlslices[0].GetCenter()
                    c = self._getDisplayFromWorld(c[0], c[1], c[2])
                    # Old version, bug if the mouse move is close to horizontal line
                    #  r = atan((last[0] - c[0]) / (last[1] - c[1])) - \
                    #      atan((self._mousepos0[0] - c[0]) / (self._mousepos0[1] - c[1]))
                    # Revision 15/04/2023, bug correction for rotations, replacement of atan by atan2
                    a1 = last[0] - c[0]
                    o1 = last[1] - c[1]
                    a2 = self._mousepos0[0] - c[0]
                    o2 = self._mousepos0[1] - c[1]
                    alpha1 = degrees(atan2(o1, a1))
                    alpha2 = degrees(atan2(o2, a2))
                    # Atan2 gives negative angle for negative opposite segment (o1 and o2)
                    # Conversion to always keep a positive angle between 0.0 and 360.0 °
                    if alpha1 < 0: alpha1 += 360.0
                    if alpha2 < 0: alpha2 += 360.0
                    r = alpha2 - alpha1
                    if self._orient == 1: r = -r
                    r2 = list(self._rotations0)
                    # r2[2 - self._orient] += degrees(r)
                    r2[2 - self._orient] += r
                    # noinspection PyTypeChecker
                    self.setRotations(tuple(r2), deg=True, index=0)
            else: super()._onMouseMoveEvent(obj, evt_name)
        else: super()._onMouseMoveEvent(obj, evt_name)

    def _onLeftReleaseEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles the left mouse button release event for overlay manipulation.
        Resets interaction flags after interaction. Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (LeftButtonReleaseEvent).
        """
        super()._onLeftReleaseEvent(obj, evt_name)
        if self.hasOverlay() and self.getMoveOverlayFlag():
            self._mousepos0 = None
            self._rotations0 = None
            self._translations0 = None
            self._moveOverlayFlag = 0


class SliceRegistrationViewWidget(SliceOverlayViewWidget):
    """
    SliceRegistrationViewWidget

    Description
    ~~~~~~~~~~~

    Specialized subclass of the SliceOverlayViewWidget class designed to facilitate the visual assessment of image
    coregistration quality.

    The main features are as follows:

    - Interactive crop box: a BoxWidget that creates a "spyglass" effect. The moving volume is displayed exclusively inside this box, while the reference volume is shown outside. Users can drag and resize the box to closely inspect alignment at various locations.
    - Multiple display modes: the moving volume can be displayed in several ways:

        - 'Native' original moving volume.
        - 'Edge' edge-detected (gradient) version of the moving volume.
        - 'Edge and Native' combining both the original and edge-detected images.

    - Registration area aefinition: a BoxWidget allows the user to define a specific sub-region (area of interest) for registration. The coordinates and size of this area can be retrieved for use in registration algorithms.
    - Synchronization: it uses Qt signals and slots to synchronize registration-specific properties, such as the crop box state, registration area, and display modes, across linked SliceRegistrationViewWidget.

    Inheritance
    ~~~~~~~~~~~

    QWidget -> AbstractViewWidget -> SliceViewWidget -> SliceOverlayViewWidget -> SliceRegistrationViewWidget

    Creation: 12/04/2022
    Last revision: 20/10/2025
    """
    _NATIVE: int = 0
    _EDGE: int = 1

    # Custom Qt signals

    CropChanged: pyqtSignal = pyqtSignal(QWidget, bool)
    RegistrationBoxVisibilityChanged: pyqtSignal = pyqtSignal(QWidget, bool)
    RegistrationBoxChanged: pyqtSignal = pyqtSignal(QWidget, list)

    # Special method

    def __init__(self,
                 overlays: SisypheVolumeCollection | None = None,
                 parent: QWidget | None = None) -> None:
        """
        SliceRegistrationViewWidget instance constructor.

        Parameters
        ----------
        overlays : SisypheVolumeCollection | None (optional)
            collection of SisypheVolume displayed in the viewport as overlays (default None).
        parent: QWidget | None (optional)
            parent widget (default None).
        """
        super().__init__(overlays, meshes=None, parent=parent)

        self._crop = False
        self._cropbox = None
        self._regbox = None
        """
        _regarea: registration area (world coordinates)
        _regarea[0] -> x point
        _regarea[1] -> y point
        _regarea[2] -> z point
        _regarea[3] -> width
        _regarea[4] -> height
        _regarea[5] -> depth     
        """
        self._regarea = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
        self._initRegistrationBox()

        """
            Init window popup menu
            ->: new submenu/action added to SliceOverlayViewWidget ancestor class

            Synchronisation
            Orientation
                Axial
                Coronal
                Sagittal
            Zoom
                Zoom in
                Zoom out
                Default zoom
            Actions
                No action
                Move
                Move overlay
                Zoom
                Level/Window
                Cursor follows mouse
            Visibility
                Show cursor
                Show information
                Show orientation labels
                Show orientation marker
                Show colorbar
                Show ruler
                Show tooltip
                Show mesh
                Show all
                Hide all
            Information
                Identity
                Image attributes
                Acquisition attributes
                Cursor world coordinates
                Coordinates relative to AC
                Coordinates relative to PC
                Coordinates relative to mid AC-PC
                Frame coordinates
                ICBM coordinates
                Voxel value at mouse position
                Overlay voxel value at mouse position
                    No
        ->  Moving volume display (self._menuFloat)
            ->  Native (self._action['displaynative']
            ->  Edge (self._action['displayedge'])
            ->  Edge and native (self._action['displayall'])
            Orientation marker shape
                Cube
                Head
                Bust
                Body
                Axes
                Brain
            Colorbar position
                Left colorbar
                Right colorbar
                Top colorbar
                Bottom colorbar
            Ruler position
                Left ruler
                Right ruler
                Top ruler
                Bottom ruler
            Tools
                Distance
                Orthogonal distances
                Angle
                Box
                Text
                Remove all
                Target
                Trajectory
            Move to target
        ->  Box crop (self._action['crop'])
        ->  Registration area (self._action['regarea'])
            Save capture...
            Copy capture to clipboard
            Save captures from slice series...
        """

        self._action['crop'] = QAction('Box crop', self)
        self._action['crop'].setCheckable(True)
        self._action['crop'].triggered.connect(lambda: self.setCrop(self._action['crop'].isChecked()))
        self._action['crop'].setVisible(False)
        self._popup.insertAction(self._action['capture'], self._action['crop'])

        self._action['regarea'] = QAction('Registration area', self)
        self._action['regarea'].setCheckable(True)
        self._action['regarea'].triggered.connect(lambda: self.setRegistrationBoxVisibility(self._action['regarea'].isChecked()))
        self._action['regarea'].setVisible(False)
        self._popup.insertAction(self._action['capture'], self._action['regarea'])

        self._menuFloat = QMenu('Moving volume display', self._popup)
        # noinspection PyUnresolvedReferences
        self._menuFloat.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        # noinspection PyUnresolvedReferences
        self._menuFloat.setWindowFlag(Qt.FramelessWindowHint, True)
        # noinspection PyUnresolvedReferences
        self._menuFloat.setAttribute(Qt.WA_TranslucentBackground, True)
        self._menuFloatGroup = QActionGroup(self._popup)
        self._menuFloatGroup.setExclusive(True)
        self._action['displaynative'] = QAction('Native', self)
        self._action['displayedge'] = QAction('Edge', self)
        self._action['displayall'] = QAction('Edge and native', self)
        self._action['displaynative'].setCheckable(True)
        self._action['displayedge'].setCheckable(True)
        self._action['displayall'].setCheckable(True)
        self._action['displaynative'].triggered.connect(self.displayNative)
        self._action['displayedge'].triggered.connect(self.displayEdge)
        self._action['displayall'].triggered.connect(self.displayEdgeAndNative)
        self._menuFloatGroup.addAction(self._action['displaynative'])
        self._menuFloatGroup.addAction(self._action['displayedge'])
        self._menuFloatGroup.addAction(self._action['displayall'])
        self._menuFloat.addAction(self._action['displaynative'])
        self._menuFloat.addAction(self._action['displayedge'])
        self._menuFloat.addAction(self._action['displayall'])
        self._action['displaynative'].setChecked(True)
        self._popup.insertMenu(self._popup.actions()[6], self._menuFloat)

        self.popupToolsDisabled()
        self.popupVisibilityDisabled()
        self.popupOrientationDisabled()
        self.popupColorbarPositionDisabled()

        # Viewport tooltip

        self._tooltipstr = ('Coregistration controls:\n'
                            '\tPress the left mouse button and move the mouse,\n'
                            '\tIf the mouse is close to the center of the image,\n'
                            '\ttranslations are applied by dragging; otherwise, rotations are applied.\n'
                            'Crop box and registration area controls:\n'
                            '\tPress the right mouse button inside the crop box and move the mouse to drag it,\n'
                            '\tPress the left mouse button on the crop box edge and move the mouse to reize it.\n'
                            + self._tooltipstr)
        self._trftooltip = 'Translations:\tX {:.1f} mm Y {:.1f} mm Z {:.1f} mm\n' \
                           'Rotations:\tX {:.1f}° Y {:.1f}° Z {:.1f}°\n\n' + self._tooltipstr
        self._tooltipstr = self._trftooltip.format(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        if self._action['showtooltip'].isChecked(): self.setToolTip(self._tooltipstr)
        else: self.setToolTip('')

    """
    Private attributes

    _cropbox        BoxWidget, overlay inside box and volume outside
    _regbox         BoxWidget, registration area (default FOV area)
    _regarea        [float] * 6, registration area in world coordinates (x, y, z, width, height, depth)
    _crop           bool, crop _volumeslice volume vtkImageSlice with _cropbox BoxWidget
    _gradient       SisypheVolume, edge overlay
    """

    # Private method

    def _initRegistrationBox(self) -> None:
        """
        Initializes the BoxWidget used to define the registration area.
        Sets up its appearance, interaction properties, and event handling.
        """
        self._regbox = BoxWidget('RegAreaBox')
        self._regbox.CreateDefaultRepresentation()
        r = self._regbox.GetBorderRepresentation()
        r.SetPosition(0.0, 0.0)
        r.SetPosition2(1.0, 1.0)
        r.SetMinimumSize(10, 10)
        r.SetTolerance(20)
        r.VisibilityOn()
        r.SetShowBorderToOn()
        r.ProportionalResizeOn()
        r.GetBorderProperty().SetColor(self._lcolor)
        r.GetBorderProperty().SetOpacity(1.0)
        r.GetBorderProperty().SetLineWidth(self._lwidth)
        self._regbox.SelectableOn()
        self._regbox.ResizableOn()
        self._regbox.setProportionalResize(False)
        self._regbox.SetInteractor(self._interactor)
        # noinspection PyTypeChecker
        self._regbox.AddObserver('InteractionEvent', self._regboxChanged)
        self._regbox.GetEventTranslator().SetTranslation(vtkCommand.LeftButtonPressEvent, vtkWidgetEvent.Select)
        self._regbox.GetEventTranslator().SetTranslation(vtkCommand.LeftButtonPressEvent, vtkWidgetEvent.Translate)
        self._regbox.GetEventTranslator().SetTranslation(vtkCommand.LeftButtonReleaseEvent, vtkWidgetEvent.EndSelect)
        self._regbox.SetEnabled(False)

    # noinspection unresolved-references
    def _addReslice(self, volume: SisypheVolume, alpha: float) -> vtkImageSlice:
        """
        Creates a new vtkImageSlice actor from a SisypheVolume and add it to the vtkImageStack as an overlay.
        Applies co-registration transforms or aligns origins/centers if necessary.
        This method is overridden to use vtkImageSliceMapper instead of vtkImageResliceMapper.

        Parameters
        ----------
        volume : SisypheVolume
            SisypheVolume instance from which to extract the slice.
        alpha : float
            opacity of the slice (0.0 to 1.0).

        Returns
        -------
        vtkImageSlice
            created vtkImageSlice actor for the overlay.
        """
        mapper = vtkImageResliceMapper()
        mapper.BorderOff()
        mapper.SliceAtFocalPointOn()
        mapper.SliceFacesCameraOn()
        mapper.SetInputData(volume.getVTKImage())
        slc = vtkImageSlice()
        slc.SetMapper(mapper)
        slc.SetOrigin(volume.getCenter())
        """
            Apply centered transform if exists, center of rotation = center of volume (SisypheVolume.getCenter())
            or align origins, if origins are not (0.0, 0.0, 0.0)
            or align centers of images
        """
        # Apply co-registration transform if exists
        if volume.hasTransform(self._volume.getID()):
            trf = volume.getTransformFromID(self._volume.getID())
            if not trf.isIdentity():
                # Affine forward transform
                t = trf.getTranslations()
                r = trf.getRotations()
                slc.SetPosition(t[0], t[1], t[2])
                if r is not None: slc.SetOrientation(r[0], r[1], r[2])
        else:
            # Revision 15/04/2023
            # Apply translations to align origins
            if not (self._volume.isDefaultOrigin() or volume.isDefaultOrigin()):
                vo = self._volume.getOrigin()
                oo = volume.getOrigin()
                slc.SetPosition((vo[0] - oo[0], vo[1] - oo[1], vo[2] - oo[2]))
            elif not volume.hasSameFieldOfView(self._volume):
                # Revision 15/04/2023
                # Apply translations to align centers of images
                if self._aligncenters:
                    cv = self._volume.getCenter()
                    co = volume.getCenter()
                    slc.SetPosition((cv[0]-co[0], cv[1]-co[1], cv[2]-co[2]))
        prop = slc.GetProperty()
        prop.SetInterpolationTypeToLinear()
        # < Revision 23/10/2026
        # prop.SetLookupTable(volume.display.getVTKLUT())
        # prop.UseLookupTableScalarRangeOn()
        if not volume.isRGB():
            prop.SetLookupTable(volume.display.getVTKLUT())
            prop.UseLookupTableScalarRangeOn()
        # Revision 23/10/2026 >
        prop.SetOpacity(alpha)
        self._stack.AddImage(slc)
        return slc

    def _updateCameraOrientation(self):
        """
        Overrides the base class method to also update the cropping box when the camera orientation changes.
        Currently, this method calls the superclass's implementation.
        """
        super()._updateCameraOrientation()
        self._cropboxChanged(None, None)

    # noinspection unused-parameter
    def _cropboxChanged(self, widget: QWidget | None, event: Any) -> None:
        """
        Callback method triggered when the cropping box is manipulated.
        Updates the cropping region of the reference Sisyphevolume slice based on the box's position and size.

        Parameters
        ----------
        widget : QWidget
            widget that triggered the event (e.g., BoxWidget).
        event : bool | None
            event parameter.
        """
        if self._crop and len(self._ovlslices) > 0:
            # < Revision 18/04/2025
            # Bug fix, parameters of SetCroppingRegion method are voxel coordinates and not world coordinates.
            xmax, ymax, zmax = self._volume.getSize()
            xmax -= 1
            ymax -= 1
            zmax -= 1
            sx, sy, sz = self._volume.getSpacing()
            x, y = self._cropbox.getPosition()
            x, y = self._getDisplayFromNormalizedViewport(x, y)
            p = self._getWorldFromDisplay(x, y)
            x1, y1, z1 = int(p[0] / sx), int(p[1] / sy), int(p[2] / sz)
            if x1 < 1: x1 = 1
            elif x1 > xmax: x1 = xmax
            if y1 < 0: y1 = 0
            elif y1 > ymax - 1: y1 = ymax - 1
            if z1 < 0: z1 = 0
            elif z1 > zmax - 1: z1 = zmax - 1
            wx, wy = self._cropbox.getSize()
            wx, wy = self._getDisplayFromNormalizedViewport(wx, wy)
            pw = self._getWorldFromDisplay(x + wx, y + wy)
            x2, y2, z2 = int(pw[0] / sx), int(pw[1] / sy), int(pw[2] / sz)
            if x2 < 0: x2 = 0
            elif x2 > xmax - 1: x2 = xmax - 1
            if y2 < 1: y2 = 1
            elif y2 > ymax: y2 = ymax
            if z2 < 1: z2 = 1
            elif z2 > zmax: z2 = zmax
            # Revision 18/04/2025 >
            try:
                if self._orient == self._DIM0: self._volumeslice.GetMapper().SetCroppingRegion(x2, x1, y1, y2, 0, 500)
                elif self._orient == self._DIM1: self._volumeslice.GetMapper().SetCroppingRegion(x2, x1, 0, 500, z1, z2)
                else: self._volumeslice.GetMapper().SetCroppingRegion(0, 500, y2, y1, z1, z2)
            except: pass

    # noinspection unused-parameter
    def _regboxChanged(self, widget: QWidget | None, event: Any) -> None:
        """
        Callback method triggered when the registration area box is manipulated.
        Updates the _regarea attribute with the new world coordinates of the box.

        Parameters
        ----------
        widget : QWidget | None
            widget that triggered the event (e.g., BoxWidget).
        event : Any
            event parameter.
        """
        a1, b1 = self._regbox.GetBorderRepresentation().GetPosition()
        a2, b2 = self._regbox.GetBorderRepresentation().GetPosition2()
        """
            x2 = a1
            y1 = b1
            x1 = a2 + x2 = a1 + a2
            y2 = b2 + y1 = b1 + b2
    
            p1 = self._getDisplayFromNormalizedViewport(x1, y1)
            p1 = self._getWorldFromDisplay(p1[0], p1[1])
            p2 = self._getDisplayFromNormalizedViewport(x2, y2)
            p2 = self._getWorldFromDisplay(p2[0], p2[1])
        """
        p1 = self._getDisplayFromNormalizedViewport(a1 + a2, b1)
        p1 = self._getWorldFromDisplay(p1[0], p1[1])
        p2 = self._getDisplayFromNormalizedViewport(a1, b1 + b2)
        p2 = self._getWorldFromDisplay(p2[0], p2[1])
        if self._orient == 0:  # axial
            self._regarea[0] = p1[0]  # x
            self._regarea[1] = p1[1]  # y
            self._regarea[3] = p2[0] - p1[0]  # width
            self._regarea[4] = p2[1] - p1[1]  # height
        elif self._orient == 1:  # Coronal
            self._regarea[0] = p1[0]  # x
            self._regarea[2] = p1[2]  # z
            self._regarea[3] = p2[0] - p1[0]  # width
            self._regarea[5] = p2[2] - p1[2]  # depth
        else:  # Sagittal
            self._regarea[1] = p1[1]  # y
            self._regarea[2] = p1[2]  # z
            self._regarea[4] = p2[1] - p1[1]  # height
            self._regarea[5] = p2[2] - p1[2]  # depth
        # noinspection PyUnresolvedReferences
        self.RegistrationBoxChanged.emit(self, self._regarea)

    def _addSlice(self, volume: SisypheVolume, alpha: float) -> vtkImageSlice:
        """
        Creates a new vtkImageSlice from a SisypheVolume.
        This method overrides the base class implementation to use vtkImageSliceMapper, which is suitable for
        registration visualization where the slice orientation is managed differently.

        Parameters
        ----------
        volume : SisypheVolume
            SisypheVolume instance from which to extract the slice.
        alpha : float
            opacity of the slice (0.0 to 1.0).

        Returns
        -------
        vtkImageSlice
            created vtkImageSlice actor.
        """
        mapper = vtkImageSliceMapper()
        mapper.BorderOff()
        mapper.SliceAtFocalPointOn()
        mapper.SliceFacesCameraOn()
        mapper.SetInputData(volume.getVTKImage())
        slc = vtkImageSlice()
        slc.SetMapper(mapper)
        prop = slc.GetProperty()
        prop.SetInterpolationTypeToLinear()
        # < Revision 23/10/2026
        # prop.SetLookupTable(volume.display.getVTKLUT())
        # prop.UseLookupTableScalarRangeOn()
        if not volume.isRGB():
            prop.SetLookupTable(volume.display.getVTKLUT())
            prop.UseLookupTableScalarRangeOn()
        # Revision 23/10/2026 >
        prop.SetOpacity(alpha)
        self._stack.AddImage(slc)
        return slc

    def _updateTooltip(self) -> None:
        """
        Updates the viewport's tooltip to display the current translation and rotation values of the overlay.
        Currently, this method overrides the superclass's implementation.
        """
        r = self.getRotations(deg=True)
        tr = self.getTranslations()
        self._tooltipstr = self._trftooltip.format(tr[0], tr[1], tr[2], r[0], r[1], r[2])
        if self._action['showtooltip'].isChecked(): self.setToolTip(self._tooltipstr)
        else: self.setToolTip('')

    # Public synchronization event method

    def synchroniseCropChanged(self, obj: QWidget, v: bool) -> None:
        """
        Synchronizes the crop state from another SliceRegistrationViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceRegistrationViewWidget instance that emitted the signal.
        v : bool
            new crop state (True for cropped, False otherwise).
        """
        if obj != self and self.hasVolume():
            self.setCrop(v, signal=False)

    def synchroniseRegistrationBoxVisibilityChanged(self, obj: QWidget, v: bool) -> None:
        """
        Synchronizes the registration box visibility from another SliceRegistrationViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceRegistrationViewWidget instance that emitted the signal.
        v : bool
            new visibility state (True for visible, False otherwise).
        """
        if self != obj and self.hasVolume():
            self.setRegistrationBoxVisibility(v, signal=False)

    def synchroniseRegistrationBoxChanged(self, obj: QWidget, area: list) -> None:
        """
        Synchronizes the registration box area from another SliceRegistrationViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceRegistrationViewWidget instance that emitted the signal.
        area : list
            new registration area as a list of world coordinates [x, y, z, width, height, depth].
        """
        if self != obj and self.hasVolume():
            self.setRegistrationBoxArea(area, signal=False)

    # Overridden methods to update registration box area when viewport changes

    def zoomIn(self) -> None:
        """
        Overrides the base class method to update the registration box area after zooming in.
        Currently, this method calls the superclass's implementation.
        """
        super().zoomIn()
        if self.getRegistrationBoxVisibility():
            self.setRegistrationBoxArea(self._regarea, signal=False)

    def zoomOut(self) -> None:
        """
        Overrides the base class method to update the registration box area after zooming out.
        Currently, this method calls the superclass's implementation.
        """
        super().zoomOut()
        if self.getRegistrationBoxVisibility():
            self.setRegistrationBoxArea(self._regarea, signal=False)

    def zoomDefault(self) -> None:
        """
        Overrides the base class method to update the registration box area after resetting to default zoom.
        Currently, this method calls the superclass's implementation.
        """
        super().zoomDefault()
        if self.getRegistrationBoxVisibility():
            self.setRegistrationBoxArea(self._regarea, signal=False)

    def setZoom(self, z: float, signal: bool = True) -> None:
        """
        Overrides the base class method to update the registration box area after setting a new zoom level.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        z : float
            new zoom factor.
        signal : bool, optional
            If True, emits the ViewMethodCalled signal for synchronization (default True).
        """
        super().setZoom(z, signal)
        if self.getRegistrationBoxVisibility():
            self.setRegistrationBoxArea(self._regarea, signal=False)

    def setCameraPlanePosition(self, p: list[float] | tuple[float, float, float], signal: bool = True) -> None:
        """
        Overrides the base class method to update the registration box area after changing the camera plane position.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        p : list[float] | tuple[float, float, float]
            new world coordinates (x, y, z) for the camera's focal point.
        signal : bool, optional
            If True, emits the CameraPositionChanged signal for synchronization (default True).
        """
        super().setCameraPlanePosition(p, signal)
        if self.getRegistrationBoxVisibility():
            self.setRegistrationBoxArea(self._regarea, signal=False)

    def sliceMinus(self) -> None:
        """
        Overrides the base class method to update the registration box area after navigating to the previous slice.
        Currently, this method calls the superclass's implementation.
        """
        super().sliceMinus()
        if self.getRegistrationBoxVisibility():
            self.setRegistrationBoxArea(self._regarea, signal=False)

    def slicePlus(self) -> None:
        """
        Overrides the base class method to update the registration box area after navigating to the next slice.
        Currently, this method calls the superclass's implementation.
        """
        super().slicePlus()
        if self.getRegistrationBoxVisibility():
            self.setRegistrationBoxArea(self._regarea, signal=False)

    # Public methods

    def setVolume(self, volume: SisypheVolume) -> None:
        """
        Set the reference SisypheVolume and initializes the registration area to the volume's full field of view.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        volume : SisypheVolume
            reference SisypheVolume to display.
        """
        super().setVolume(volume)
        fov = volume.getFieldOfView()
        self._regarea = [0.0, 0.0, 0.0, fov[0], fov[1], fov[2]]

    # noinspection method-overriding
    def addOverlay(self,
                   volume: SisypheVolume,
                   gradient: SisypheVolume | None = None,
                   alpha: float = 0.5) -> None:
        """
        Adds a moving SisypheVolume as an overlay, along with its edge-detected version (gradient).
        If no gradient is provided, it is computed automatically. The native and edge overlays are managed for
        registration-specific display modes. Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        volume : SisypheVolume
            moving SisypheVolume to add as an overlay.
        gradient : SisypheVolume | None (optional)
            pre-computed edge-detected version of the volume. If None, it is computed automatically (default None).
        alpha : float (optional)
            opacity of the overlay (0.0 to 1.0, Default 0.5).
        """
        super().addOverlay(volume, alpha)
        if gradient is None or not isinstance(gradient, SisypheVolume):
            img = GradientMagnitudeRecursiveGaussian(self._volume.getSITKImage())
            gradient = SisypheVolume(img)
            gradient.getDisplay().getLUT().setLutToHot()
            rmin, rmax = gradient.getDisplay().getRange()
            w = (rmax - rmin) / 10
            wmin = rmin + w
            wmax = rmax - (2 * w)
            gradient.getDisplay().setWindow(wmin, wmax)
            # < Revision 05/09/2024
            # gradient.getDisplay().getLUT().setDisplayBelowRangeColorOn()
            gradient.getDisplay().getLUT().setDisplayBelowRangeColorOff()
            # Revision 05/09/2024 >
        super().addOverlay(gradient, alpha)
        self._ovlslices[self._EDGE].GetProperty().SetLayerNumber(0)
        self._ovlslices[self._NATIVE].GetProperty().SetLayerNumber(1)
        self._ovlslices[self._EDGE].SetVisibility(False)
        self._action['crop'].setVisible(True)
        self._updateTooltip()

    def removeOverlay(self, o: int | SisypheVolume) -> None:
        """
        Remove a specific overlay and hide the crop action if no overlays remain.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        o : int | SisypheVolume
            overlay to remove, identified by its index or SisypheVolume instance.
        """
        super().removeOverlay(o)
        self._action['crop'].setVisible(len(self._ovl) > 0)

    def removeAllOverlays(self) -> None:
        """
        Remove all overlays and hides the crop action.
        Currently, this method calls the superclass's implementation.
        """
        super().removeAllOverlays()
        self._action['crop'].setVisible(False)

    def setCrop(self, crop: bool, signal: bool = True) -> None:
        """
        Enable or disable the registration crop mode.
        In crop mode, the reference SisypheVolume is displayed only outside a user-interactive box, while the overlay
        is displayed inside.

        Parameters
        ----------
        crop : bool
            True to enable crop mode, False to disable it.
        signal : bool (optional)
            If True, emits the CropChanged signal for synchronization (default True).
        """
        if isinstance(crop, bool):
            self._crop = crop
            if crop and len(self._ovlslices) > 0:
                self._action['crop'].setChecked(True)
                self._cropbox = BoxWidget('RegCropBox')
                self._cropbox.CreateDefaultRepresentation()
                r = self._cropbox.GetBorderRepresentation()
                r.SetPosition(0.4, 0.4)
                w, h = self._getDisplayFromNormalizedViewport(0.2, 0.2)
                w, h = self._getNormalizedViewportFromDisplay(w, w)
                r.SetPosition2(w, h)
                r.SetMinimumSize(10, 10)
                r.SetTolerance(20)
                r.VisibilityOn()
                r.SetShowBorderToOn()
                r.ProportionalResizeOn()
                r.GetBorderProperty().SetColor(1.0, 1.0, 1.0)
                r.GetBorderProperty().SetOpacity(0.0)
                r.GetBorderProperty().SetLineWidth(self._lwidth)
                self._cropbox.SelectableOff()
                self._cropbox.ResizableOn()
                self._cropbox.ManagesCursorOn()
                self._cropbox.setProportionalResize(True)
                self._cropbox.SetInteractor(self._interactor)
                # noinspection PyTypeChecker
                self._cropbox.AddObserver('InteractionEvent', self._cropboxChanged)
                # < Revision 18/04/2025
                eventtranslator = self._cropbox.GetEventTranslator()
                eventtranslator.RemoveTranslation(vtkCommand.MiddleButtonPressEvent)
                eventtranslator.SetTranslation(vtkCommand.LeftButtonPressEvent, vtkWidgetEvent.Move)
                # Revision 18/04/2025 >
                self._cropboxChanged(None, None)
                self._cropbox.SetEnabled(True)
                self.registrationBoxOff()
            else:
                self._action['crop'].setChecked(False)
                if self._cropbox is not None:
                    self._cropbox.SetEnabled(0)
                    # < Revision 18/04/2025
                    self._cropbox.RemoveAllObservers()
                    eventtranslator = self._cropbox.GetEventTranslator()
                    eventtranslator.RemoveTranslation(vtkWidgetEvent.Move)
                    # Revision 18/04/2025 >
                    del self._cropbox
                    self._cropbox = None
            if self.hasOverlay():
                self._volumeslice.GetMapper().SetCropping(crop)
                if crop:
                    self._volumeslice.GetProperty().SetLayerNumber(100)
                    self._ovlslices[self._NATIVE].GetProperty().SetOpacity(1.0)
                else:
                    self._volumeslice.GetProperty().SetLayerNumber(0)
                    self._ovlslices[self._NATIVE].GetProperty().SetLayerNumber(1)
                    self._ovlslices[self._NATIVE].GetProperty().SetOpacity(0.5)
                self._renderwindow.Render()
            if signal:
                # noinspection PyUnresolvedReferences
                self.CropChanged.emit(self, crop)
        else: raise TypeError('parameter type {} is not bool'.format(type(crop)))

    def getCrop(self) -> bool:
        """
        Get the current state of the registration crop mode. In crop mode, the reference SisypheVolume is displayed
        only outside a user-interactive box, while the overlay is displayed inside.

        Returns
        -------
        bool
            True if crop mode is enabled, False otherwise.
        """
        return self._crop

    def cropOn(self, signal: bool = True) -> None:
        """
        Enable the registration crop mode. In crop mode, the reference SisypheVolume is displayed only outside a
        user-interactive box, while the overlay is displayed inside.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the CropChanged signal for synchronization (default True).
        """
        self.setCrop(True, signal)

    def cropOff(self, signal: bool = True) -> None:
        """
        Disable the registration crop mode. In crop mode, the reference SisypheVolume is displayed only outside a
        user-interactive box, while the overlay is displayed inside.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the CropChanged signal for synchronization (default True).
        """
        self.setCrop(False, signal)

    def setRegistrationBoxVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Set the visibility of the registration area box.

        Parameters
        ----------
        v : bool
            True to show the registration box, False to hide it.
        signal : bool (optional)
            If True, emits the RegistrationBoxVisibilityChanged signal for synchronization (default True).
        """
        if isinstance(v, bool):
            self._action['regarea'].setChecked(True)
            if v:
                self._regbox.EnabledOn()
                self.cropOff()
            else:
                self._regbox.EnabledOff()
            self._renderwindow.Render()
            if signal:
                # noinspection PyUnresolvedReferences
                self.RegistrationBoxVisibilityChanged.emit(self, v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def getRegistrationBoxVisibility(self) -> bool:
        """
        Get the current visibility of the registration area box.

        Returns
        -------
        bool
            True if the registration box is visible, False otherwise.
        """
        return self._regbox.GetEnabled()

    def registrationBoxOn(self) -> None:
        """
        Show the registration area box.
        """
        self.setRegistrationBoxVisibility(True)

    def registrationBoxOff(self) -> None:
        """
        Hide the registration area box.
        """
        self.setRegistrationBoxVisibility(False)

    def getRegistrationBoxWorldArea(self) -> list[float]:
        """
        Get the registration area defined by the box in world coordinates.

        Returns
        -------
        list[float]
            list [x, y, z, width, height, depth] representing the box's position and size in world coordinates.
        """
        return self._regarea

    def getRegistrationBoxMatrixArea(self) -> list[float] | tuple[float, float, float, float, float, float]:
        """
        Get the registration area defined by the box in matrix (voxel) coordinates.

        Returns
        -------
        list[float] | tuple[float, float, float, float, float, float]
            list or tuple [x, y, z, width, height, depth] representing the box's position and size in voxel coordinates.
             If the box covers the full volume, it returns the volume's dimensions.
        """
        if self.hasVolume():
            fov = self._volume.getFieldOfView()
            if self._regarea != [0.0, 0.0, 0.0, fov[0], fov[1], fov[2]]:
                s = self._volume.getSize()
                sp = self._volume.getSpacing()
                x = int(self._regarea[0] / sp[0])
                y = int(self._regarea[1] / sp[1])
                z = int(self._regarea[2] / sp[2])
                w = int(self._regarea[3] / sp[0])
                h = int(self._regarea[4] / sp[1])
                d = int(self._regarea[5] / sp[2])
                if x < 0: x = 0
                if y < 0: y = 0
                if z < 0: z = 0
                sx = s[0] - 1
                sy = s[1] - 1
                sz = s[2] - 1
                if x > sx:
                    x = sx - 1
                    w = 1
                if y > sy:
                    y = sy - 1
                    h = 1
                if z > sz:
                    z = sz - 1
                    d = 1
                if x + w > sx: w = sx - x
                elif x + w == 0: w = 1
                if y + h > sy: h = sy - y
                elif y + h == 0: h = 1
                if z + d > sz: d = sz - z
                elif z + d == 0: d = 1
                return x, y, z, w, h, d
            else: return [0, 0, 0] + list(self._volume.getSize())
        else: raise ValueError('No fixed volume.')

    def getRegistrationBoxMaskArea(self) -> SisypheVolume | None:
        """
        Generate a SisypheVolume binary mask corresponding to the registration area box.

        Returns
        -------
        SisypheVolume | None
            new SisypheVolume instance representing the binary mask, or None if the box covers the full volume.
        """
        if self.hasVolume():
            r = self.getRegistrationBoxMatrixArea()
            default = [0, 0, 0] + list(self._volume.getSize())
            if r != default:
                s = self._volume.getSize()
                # < Revision 26/01/2026
                # mask = zeros((s[2], s[1], s[0]), 'unit8')
                mask = zeros((s[2], s[1], s[0]), 'uint8')
                # area = ones((r[5], r[4], r[3]), 'unit8')
                # noinspection PyTypeChecker
                area = ones((r[5], r[4], r[3]), 'uint8')
                # Revision 26/01/2026 >
                mask[r[2]:r[2]+r[5], r[1]:r[1]+r[4], r[0]:r[0]+r[3]] = area
                v = SisypheVolume()
                v.copyFromNumpyArray(mask, self._volume.getSpacing())
                v.copyAttributesFrom(self._volume, display=False, slope=False)
                # < Revision 26/01/2026
                v.setFilename(self._volume.getFilename())
                # Revision 26/01/2026 >
                v.setFilenamePrefix('mask_')
                return v
            else: return None
        else: raise ValueError('No fixed volume.')

    def setRegistrationBoxArea(self,
                               area: list[float] | tuple[float, float, float, float, float, float],
                               signal: bool = True) -> None:
        """
        Set the registration area box from world coordinates.

        Parameters
        ----------
        area : list[float] | tuple[float, float, float, float, float, float]
            new registration area as [x, y, z, width, height, depth] in world coordinates.
        signal : bool, optional
            If True, emits the RegistrationBoxChanged signal for synchronization (default True).
        """
        self._regarea = list(area)
        p = self._getDisplayFromWorld(self._regarea[0],
                                      self._regarea[1],
                                      self._regarea[2])
        x1, y1 = self._getNormalizedViewportFromDisplay(p[0], p[1])
        p = self._getDisplayFromWorld(self._regarea[0] + self._regarea[3],
                                      self._regarea[1] + self._regarea[4],
                                      self._regarea[2] + self._regarea[5])
        x2, y2 = self._getNormalizedViewportFromDisplay(p[0], p[1])
        w = x1 - x2
        h = y2 - y1
        self._regbox.GetBorderRepresentation().SetPosition(x2, y1)
        self._regbox.GetBorderRepresentation().SetPosition2(w, h)
        self._renderwindow.Render()
        if signal:
            # noinspection PyUnresolvedReferences
            self.RegistrationBoxChanged.emit(self, self._regarea)

    def popupCropEnabled(self) -> None:
        """
        Enable the 'Box crop' action in the popup menu.
        """
        self._action['crop'].setVisible(True)

    def popupCropDisabled(self) -> None:
        """
        Disable the 'Box crop' action in the popup menu.
        """
        self._action['crop'].setVisible(False)

    def displayEdge(self) -> None:
        """
        Sets the display mode to show only the edge-detected (gradient) overlay.
        The reference SisypheVolume is hidden.
        """
        if self.hasVolume():
            self._action['displayedge'].setChecked(True)
            # volume OFF
            self.setVolumeVisibility(False, signal=True)
            # Edge volume ON
            self.setOverlayVisibility(self._EDGE, True, signal=True)
            # < Revision 05/09/2024
            # add self.setOverlayOpacity(1, 0.3, signal=True)
            self.setOverlayOpacity(self._EDGE, 1.0, signal=True)
            # Revision 05/09/2024 >

    def displayNative(self) -> None:
        """
        Set the display mode to show the reference SisypheVolume and the native overlay.
        The edge-detected overlay is hidden.
        """
        if self.hasVolume():
            self._action['displaynative'].setChecked(True)
            # volume ON
            self.setVolumeVisibility(True, signal=True)
            # Edge volume OFF
            self.setOverlayVisibility(self._EDGE, False, signal=True)

    def displayEdgeAndNative(self) -> None:
        """
        Sets the display mode to show the reference SisypheVolume, the native overlay, and the edge-detected overlay
        blended together.
        """
        if self.hasVolume():
            self._action['displayall'].setChecked(True)
            # volume ON
            self.setVolumeVisibility(True, signal=True)
            # Edge volume ON
            self.setOverlayVisibility(self._EDGE, True, signal=True)
            # < Revision 05/09/2024
            # add self.setOverlayOpacity(1, 0.3, signal=True)
            self.setOverlayOpacity(self._EDGE, 0.5, signal=True)
            # Revision 05/09/2024 >

    # Qt event

    def showEvent(self, a0: Optional[QShowEvent]):
        """
        Handles the Qt show event.
        Overrides the base class method to ensure the registration box area is correctly set when the widget is shown.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        a0 : QShowEvent
            show event.
        """
        super().showEvent(a0)
        self.setRegistrationBoxArea(self._regarea, signal=False)

    # Private event method

    def _onRightPressEvent(self, obj: vtkObject, evt_name: str):
        """
        Handles the right mouse button press VTK event to display the popup menu.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event (RightButtonPressEvent).
        """
        if self._menuflag:
            interactorstyle = self._window.GetInteractorStyle()
            x, y = interactorstyle.GetLastPos()
            p = self._getScreenFromDisplay(x, y)
            self._popup.popup(p)


class SliceROIViewWidget(SliceOverlayViewWidget):
    """
    SliceROIViewWidget class

    Description
    ~~~~~~~~~~~

    Specialized subclass of the SliceOverlayViewWidget class that adds comprehensive Region of Interest (ROI)
    management and editing capabilities.

    The main features are as follows:

    - ROI management: supports creating new ROIs, loading from and saving to files, and removing individual or all ROIs. It manages a collection of SisypheROI instances, allowing users to easily switch the active ROI for editing.
    - Interactive drawing and editing:

        - Advanced brush tools: features multiple brush types, including a solid disk (2D) or sphere (3D) for painting, and a threshold-based brush that applies the ROI only to voxels within a specific intensity range under the mouse pointer.
        - Adjustable brush size: the brush radius can be changed interactively using the mouse wheel combined with a modifier key, with a circular mouse pointer providing real-time visual feedback.
        - Eraser: Simple right-click functionality to erase parts of a ROI.

    - 2D and 3D processing functions: algorithms that can be applied to the current slice (2D) or the entire volume (3D).

        - Morphological operations: erode, dilate, opening, and closing.
        - Blob-based editing: allows users to select individual connected components (blobs) within a ROI and apply operations like copy, cut, paste, remove, or keep-only.
        - Segmentation algorithms: includes region growing (standard and confidence-based), active contours, and simple object/background segmentation based on intensity.

    - Undo/Redo functionality: maintains a history of modifications, allowing users to undo and redo drawing and processing steps for non-destructive editing.
    - Synchronization: it uses Qt signals and slots to synchronize all ROI-related actions, such as ROI selection, data modifications, attribute changes (e.g., color, opacity), tool settings (brush size, active tool), across linked SliceOverlayViewWidget.

    Inheritance
    ~~~~~~~~~~~

    QWidget -> AbstractViewWidget -> SliceViewWidget -> SliceOverlayViewWidget -> SliceROIViewWidget

    Creation: 12/04/2022
    Last revision: 10/07/2026
    """

    # Custom Qt signals

    ROIModified: pyqtSignal = pyqtSignal(QWidget)
    ROISelectionChanged: pyqtSignal = pyqtSignal(QWidget, str, object)
    ROIAttributesChanged: pyqtSignal = pyqtSignal(QWidget)
    BrushRadiusChanged: pyqtSignal = pyqtSignal(QWidget, int)
    ROIFlagChanged: pyqtSignal = pyqtSignal(QWidget, str, object)
    ROINameChanged: pyqtSignal = pyqtSignal(str, str)
    ROIListChanged: pyqtSignal = pyqtSignal(str)

    # Special method

    # noinspection unresolved-references
    def __init__(self,
                 overlays: SisypheVolumeCollection | None = None,
                 rois: SisypheROICollection | None = None,
                 draw: SisypheROIDraw | None = None,
                 meshes: SisypheMeshCollection | None = None,
                 parent: QWidget | None = None) -> None:
        """
        SliceROIViewWidget instance constructor.

        Parameters
        ----------
        overlays : SisypheVolumeCollection | None (optional)
            collection of SisypheVolume displayed in the viewport as overlays (default None).
        rois : SisypheROICollection | None (optional)
            collection of SisypheROI displayed in the viewport (default None).
        draw : SisypheROIDraw | None (optional)
            instance for ROI drawing and processing operations (default None).
        meshes : SisypheMeshCollection | None (optional)
            collection SisypheMesh displayed in the viewport (default None).
        parent: QWidget | None (optional)
            parent widget (default None).
        """
        super().__init__(overlays, meshes, parent)

        # Class attributes

        # SisypheROICollection
        if rois is not None and isinstance(rois, SisypheROICollection): self._rois = rois
        else: self._rois = SisypheROICollection()

        # SisypheROIDraw, draw functions for active roi
        if draw is not None and isinstance(draw, SisypheROIDraw): self._draw = draw
        else: self._draw = SisypheROIDraw()

        self._activeroi = None                  # str, name of active roi
        self._roimapper = None                  # mapper of the active roi vtkImageSlice
        self._activesliceroi = None             # vtkImageSlice, active roi
        self._slicerois = None                  # vtkImageSlice, inactive roi
        self._circle = None                     # vtkRegularPolygonSource, brush circle polydata
        self._brush = None                      # vtkActor, circle brush representation
        # < Revision 25/02/2026
        self._bbox = None                       # vtkPolyLineSource, bounding box selection polydata
        self._selectbox = None                  # vtkActor2D, bounding box representation
        # Revision 25/02/2026 >
        self._brushFlag0 = None
        # < Revision 26/02/2026
        self._sam: SegmentAnything | None = None
        # Revision 26/02/2026 >
        # < Revision 16/11/2026
        self._lastp: list[int] | None = None
        self._connectradius: Callable[[int], []] | None = None
        # Revision 16/11/2026 >

        self._initBrushActor()
        # < Revision 25/02/2026
        self._initBoundingBoxActor()
        # Revision 25/02/2026 >

        """
            Init window popup menu
            ->: new submenu/action added to SliceOverlayViewWidget ancestor class

            Synchronisation
            Orientation
                Axial
                Coronal
                Sagittal
            Zoom
                Zoom in
                Zoom out
                Default zoom
            Actions
                No action
                Move
                Move overlay
                Zoom
                Level/Window
                Cursor follows mouse
            Visibility
                Show cursor
                Show information
                Show orientation labels
                Show orientation marker
            ->  Show ROI (self._action['showROI'])
                Show colorbar
                Show ruler
                Show tooltip
                Show mesh
                Show all
                Hide all
            Information
                Identity
                Image attributes
                Acquisition attributes
                Cursor world coordinates
                Coordinates relative to AC
                Coordinates relative to PC
                Coordinates relative to mid AC-PC
                Frame coordinates
                ICBM coordinates
                Voxel value at mouse position
                Overlay voxel value at mouse position (self._menuOverlayVoxel)
                    No
            Orientation marker shape
                Cube
                Head
                Bust
                Body
                Axes
                Brain
            Colorbar position
                Left colorbar
                Right colorbar
                Top colorbar
                Bottom colorbar
            Ruler position
                Left ruler
                Right ruler
                Top ruler
                Bottom ruler
        ->  ROI (self._roitools)
            ->  New... (self._action['newroi'])
            ->  Load... (self._action['addroi'])
            ->  Remove active (self._action['removeroi'])
            ->  Remove all (self._action['removeallroi'])
            ->  Save active (self._action['saveroi'])
            ->  Save all (self._action['saverois'])
            ->  Set active ROI (self._currentroi)
                ---
            ->  Solid disk brush (self._action['brushflag'])
            ->  Threshold disk brush (self._action['thresholdbrush'])
            ->  Solid sphere brush (self._action['brushflag3'])
            ->  Threshold sphere brush' (self._action['thresholdbrush3'])
            ->  Draw solid rectangle (self._action['recflagt'])
            ->  Segment anything (self._action['samflag'])
            ->  Automatic hole filling (self._action['fillholesflag'])
                ---
            ->  2D functions (self._2d)
                ->  Erode (self._action['2derode'])
                ->  Dilate (self._action['2ddilate'])
                ->  Opening (self._action['2dopen'])
                ->  Closing (self._action['2dclose'])
                ---
                ->  Dilate selected blob (self._action['2dblobdilate'])
                ->  Erode selected blob (self._action['2dbloberode'])
                ->  Opening selected blob (self._action['2dblobopen'])
                ->  Closing selected blob (self._action['2dblobclose'])
                ---
                ->  Copy selected blob (self._action['2dblobcopy'])
                ->  Cut selected blob (self._action['2dblobcut'])
                ->  Paste selected blob (self._action['2dblobpaste'])
                ->  Remove selected blob (self._action['2dblobremove'])
                ->  Keep only selected blob (self._action['2dblobkeep'])
                ---
                ->  Thresholding in selected blob (self._action['2dblobthreshold'])
                ->  Region growing (self._action['2drgrowing'])
                ->  Region growing in selected blob (self._action['2dblobrgrowing'])
                ->  Region growing confidence (self._action['2drconfidence'])
                ->  Region growing confidence in selected blob (self._action['2dblobrconfidence'])
                ---
                ->  Fill from seed voxel (self._action['2dfill'])
                ->  Segment object (self._action['2dobject'])
                ->  Segment background (self._action['2dback']
                ->  Contrast inversion (self._action['2dinvert'])
                ->  Clear slice (self._action['2dclear'])
            ->  3D functions (self._3d)
                ->  Erode (self._action['3derode'])
                ->  Dilate (self._action['3ddilate'])
                ->  Opening (self._action['3dopen'])
                ->  Closing (self._action['3dclose'])
                ---
                ->  Dilate selected blob (self._action['3dblobdilate'])
                ->  Erode selected blob (self._action['3dbloberode'])
                ->  Opening selected blob (self._action['3dblobopen'])
                ->  Closing selected blob (self._action['3dblobclose'])
                ---
                ->  Copy selected blob (self._action['3dblobcopy'])
                ->  Cut selected blob (self._action['3dblobcut'])
                ->  Paste selected blob (self._action['3dblobpaste'])
                ->  Remove selected blob (self._action['3dblobremove'])
                ->  Keep only selected blob (self._action['3dblobkeep'])
                ---
                ->  Expand selected blob (self._action['3dblobexpand'])
                ->  Shrink selected blob (self._action['3dblobshrink'])
                ---            
                ->  Thresholding in selected blob (self._action['3dblobthreshold'])
                ->  Region growing (self._action['3drgrowing'])
                ->  Region growing in selected blob (self._action['3dblobrgrowing'])
                ->  Region growing confidence (self._action['3drconfidence'])
                ->  Region growing confidence in selected blob (self._action['3dblobrconfidence'])
                ->  Active contour (self._action['activecontour'])
                ---
                ->  Fill from seed voxel (self._action['3dfill'])
                ->  Segment object (self._action['3dobject'])
                ->  Segment background (self._action['3dback']
                ->  Contrast inversion (self._action['3dinvert'])
                ->  Clear (self._action['3dclear'])
                ---
            ->  Undo (self._action['undo'])
            ->  Redo (self._action['redo'])
            Tools
                Distance
                Orthogonal distances
                Angle
                Box
                Text
                Remove all
                Target
                Trajectory
            Move to target
            Save capture...
            Copy capture to clipboard
            Save captures from slice series...
        """

        self._action['newroi'] = QAction('New...', self)
        self._action['newroi'].triggered.connect(self.newROI)
        self._action['addroi'] = QAction('Load...', self)
        self._action['addroi'].triggered.connect(self.loadROI)
        self._action['removeroi'] = QAction('Remove active', self)
        self._action['removeroi'].triggered.connect(self.removeROI)
        self._action['removeallroi'] = QAction('Remove all', self)
        self._action['removeallroi'].triggered.connect(self.removeAllROI)
        self._action['saveroi'] = QAction('Save active', self)
        self._action['saveroi'].triggered.connect(self.saveROI)
        self._action['saverois'] = QAction('Save all', self)
        self._action['saverois'].triggered.connect(self.saveAllROI)
        self._action['undo'] = QAction('Undo', self)
        self._action['undo'].setShortcut(QKeySequence('Ctrl+Z'))
        self._action['undo'].setShortcutVisibleInContextMenu(True)
        self._action['undo'].triggered.connect(self.undo)
        self._action['redo'] = QAction('Redo', self)
        self._action['redo'].setShortcut(QKeySequence('Ctrl+Y'))
        self._action['redo'].setShortcutVisibleInContextMenu(True)
        self._action['redo'].triggered.connect(self.redo)
        self._action['brushflag'] = QAction('Solid disk brush', self)
        self._action['brushflag'].setCheckable(True)
        self._action['brushflag'].triggered.connect(
            lambda: self.setSolidBrushFlag(self._action['brushflag'].isChecked()))
        self._action['brushflag3'] = QAction('Solid sphere brush', self)
        self._action['brushflag3'].setCheckable(True)
        self._action['brushflag3'].triggered.connect(
            lambda: self.setSolidBrush3Flag(self._action['brushflag3'].isChecked()))
        self._action['thresholdbrush'] = QAction('Threshold disk brush', self)
        self._action['thresholdbrush'].setCheckable(True)
        self._action['thresholdbrush'].triggered.connect(
            lambda: self.setThresholdBrushFlag(self._action['thresholdbrush'].isChecked()))
        self._action['thresholdbrush3'] = QAction('Threshold sphere brush', self)
        self._action['thresholdbrush3'].setCheckable(True)
        self._action['thresholdbrush3'].triggered.connect(
            lambda: self.setThresholdBrush3Flag(self._action['thresholdbrush3'].isChecked()))
        self._action['fillholesflag'] = QAction('Automatic hole filling', self)
        self._action['fillholesflag'].setCheckable(True)
        self._action['fillholesflag'].triggered.connect(
            lambda: self.setFillHolesFlag(self._action['fillholesflag'].isChecked()))
        # < Revision 26/02/2026
        self._action['rectflag'] = QAction('Draw solid rectangle', self)
        self._action['rectflag'].setCheckable(True)
        self._action['rectflag'].triggered.connect(
            lambda: self.setDrawRectangleFlag(self._action['rectflag'].isChecked()))
        # < Revision 10/03/2026
        self._action['thresholdrectflag'] = QAction('Draw by thresholding within rectangle boundaries', self)
        self._action['thresholdrectflag'].setCheckable(True)
        self._action['thresholdrectflag'].triggered.connect(
            lambda: self.setDrawRectangleFlag(self._action['rectflag'].isChecked()))
        # Revision 10/03/2026 >
        self._action['samflag'] = QAction('Segment anything', self)
        self._action['samflag'].setCheckable(True)
        self._action['samflag'].triggered.connect(
            lambda: self.setSamFlag(self._action['samflag'].isChecked()))
        # Revision 26/02/2026 >
        # 2D ROI actions
        self._action['2derode'] = QAction('Erode', self)
        self._action['2derode'].triggered.connect(self.sliceErode)
        self._action['2ddilate'] = QAction('Dilate', self)
        self._action['2ddilate'].triggered.connect(self.sliceDilate)
        self._action['2dopen'] = QAction('Opening', self)
        self._action['2dopen'].triggered.connect(self.sliceOpen)
        self._action['2dclose'] = QAction('Closing', self)
        self._action['2dclose'].triggered.connect(self.sliceClose)
        self._action['2dblobdilate'] = QAction('Dilate selected blob', self)
        self._action['2dblobdilate'].setCheckable(True)
        self._action['2dblobdilate'].triggered.connect(self.set2DBlobDilateFlagOn)
        self._action['2dbloberode'] = QAction('Erode selected blob', self)
        self._action['2dbloberode'].setCheckable(True)
        self._action['2dbloberode'].triggered.connect(self.set2DBlobErodeFlagOn)
        self._action['2dblobopen'] = QAction('Opening selected blob', self)
        self._action['2dblobopen'].setCheckable(True)
        self._action['2dblobopen'].triggered.connect(self.set2DBlobOpenFlagOn)
        self._action['2dblobclose'] = QAction('Closing selected blob', self)
        self._action['2dblobclose'].setCheckable(True)
        self._action['2dblobclose'].triggered.connect(self.set2DBlobCloseFlagOn)
        self._action['2dblobcopy'] = QAction('Copy selected blob', self)
        self._action['2dblobcopy'].setCheckable(True)
        self._action['2dblobcopy'].triggered.connect(self.set2DBlobCopyFlagOn)
        self._action['2dblobcut'] = QAction('Cut selected blob', self)
        self._action['2dblobcut'].setCheckable(True)
        self._action['2dblobcut'].triggered.connect(self.set2DBlobCutFlagOn)
        self._action['2dblobpaste'] = QAction('Paste selected blob', self)
        self._action['2dblobpaste'].setCheckable(True)
        self._action['2dblobpaste'].triggered.connect(self.set2DBlobPasteFlagOn)
        self._action['2dblobremove'] = QAction('Remove selected blob', self)
        self._action['2dblobremove'].setCheckable(True)
        self._action['2dblobremove'].triggered.connect(self.set2DBlobRemoveFlagOn)
        self._action['2dblobkeep'] = QAction('Keep only selected blob', self)
        self._action['2dblobkeep'].setCheckable(True)
        self._action['2dblobkeep'].triggered.connect(self.set2DBlobKeepFlagOn)
        self._action['2dblobthreshold'] = QAction('Thresholding in selected blob', self)
        self._action['2dblobthreshold'].setCheckable(True)
        self._action['2dblobthreshold'].triggered.connect(self.set2DBlobThresholdFlagOn)
        self._action['2dfill'] = QAction('Fill from seed voxel', self)
        self._action['2dfill'].setCheckable(True)
        self._action['2dfill'].triggered.connect(self.set2DFillFlagOn)
        self._action['2drgrowing'] = QAction('Region growing', self)
        self._action['2drgrowing'].setCheckable(True)
        self._action['2drgrowing'].triggered.connect(self.set2DRegionGrowingFlagOn)
        self._action['2dblobrgrowing'] = QAction('Region growing in selected blob', self)
        self._action['2dblobrgrowing'].setCheckable(True)
        self._action['2dblobrgrowing'].triggered.connect(self.set2DBlobRegionGrowingFlagOn)
        self._action['2drconfidence'] = QAction('Region growing confidence', self)
        self._action['2drconfidence'].setCheckable(True)
        self._action['2drconfidence'].triggered.connect(self.set2DRegionConfidenceFlagOn)
        self._action['2dblobrconfidence'] = QAction('Region growing confidence in selected blob', self)
        self._action['2dblobrconfidence'].setCheckable(True)
        self._action['2dblobrconfidence'].triggered.connect(self.set2DBlobRegionConfidenceFlagOn)
        self._action['2dobject'] = QAction('Segment object', self)
        self._action['2dobject'].triggered.connect(self.sliceObject)
        self._action['2dback'] = QAction('Segment background', self)
        self._action['2dback'].triggered.connect(self.sliceBackground)
        self._action['2dinvert'] = QAction('Contrast inversion', self)
        self._action['2dinvert'].triggered.connect(self.sliceInvert)
        self._action['2dclear'] = QAction('Clear slice', self)
        self._action['2dclear'].triggered.connect(self.sliceClear)
        # 3D ROI actions
        self._action['3derode'] = QAction('Erode', self)
        self._action['3derode'].triggered.connect(self.roiErode)
        self._action['3ddilate'] = QAction('Dilate', self)
        self._action['3ddilate'].triggered.connect(self.roiDilate)
        self._action['3dopen'] = QAction('Opening', self)
        self._action['3dopen'].triggered.connect(self.roiOpen)
        self._action['3dclose'] = QAction('Closing', self)
        self._action['3dclose'].triggered.connect(self.roiClose)
        self._action['3dblobdilate'] = QAction('Dilate selected blob', self)
        self._action['3dblobdilate'].setCheckable(True)
        self._action['3dblobdilate'].triggered.connect(self.set3DBlobDilateFlagOn)
        self._action['3dbloberode'] = QAction('Erode selected blob', self)
        self._action['3dbloberode'].setCheckable(True)
        self._action['3dbloberode'].triggered.connect(self.set3DBlobErodeFlagOn)
        self._action['3dblobopen'] = QAction('Opening selected blob', self)
        self._action['3dblobopen'].setCheckable(True)
        self._action['3dblobopen'].triggered.connect(self.set3DBlobOpenFlagOn)
        self._action['3dblobclose'] = QAction('Closing selected blob', self)
        self._action['3dblobclose'].setCheckable(True)
        self._action['3dblobclose'].triggered.connect(self.set3DBlobCloseFlagOn)
        self._action['3dblobcopy'] = QAction('Copy selected blob', self)
        self._action['3dblobcopy'].setCheckable(True)
        self._action['3dblobcopy'].triggered.connect(self.set3DBlobCopyFlagOn)
        self._action['3dblobcut'] = QAction('Cut selected blob', self)
        self._action['3dblobcut'].setCheckable(True)
        self._action['3dblobcut'].triggered.connect(self.set3DBlobCutFlagOn)
        self._action['3dblobpaste'] = QAction('Paste selected blob', self)
        self._action['3dblobpaste'].setCheckable(True)
        self._action['3dblobpaste'].triggered.connect(self.set3DBlobPasteFlagOn)
        self._action['3dblobremove'] = QAction('Remove selected blob', self)
        self._action['3dblobremove'].setCheckable(True)
        self._action['3dblobremove'].triggered.connect(self.set3DBlobRemoveFlagOn)
        self._action['3dblobkeep'] = QAction('Keep only selected blob', self)
        self._action['3dblobkeep'].setCheckable(True)
        self._action['3dblobkeep'].triggered.connect(self.set3DBlobKeepFlagOn)
        self._action['3dblobexpand'] = QAction('Expand selected blob', self)
        self._action['3dblobexpand'].setCheckable(True)
        self._action['3dblobexpand'].triggered.connect(self.set3DBlobExpandFlagOn)
        self._action['3dblobshrink'] = QAction('Shrink selected blob', self)
        self._action['3dblobshrink'].setCheckable(True)
        self._action['3dblobshrink'].triggered.connect(self.set3DBlobShrinkFlagOn)
        self._action['3dblobthreshold'] = QAction('Thresholding in selected blob', self)
        self._action['3dblobthreshold'].setCheckable(True)
        self._action['3dblobthreshold'].triggered.connect(self.set3DBlobThresholdFlagOn)
        self._action['3dfill'] = QAction('Fill from seed voxel', self)
        self._action['3dfill'].setCheckable(True)
        self._action['3dfill'].triggered.connect(self.set2DFillFlagOn)
        self._action['3drgrowing'] = QAction('Region growing', self)
        self._action['3drgrowing'].setCheckable(True)
        self._action['3drgrowing'].triggered.connect(self.set3DRegionGrowingFlagOn)
        self._action['3dblobrgrowing'] = QAction('Region growing in selected blob', self)
        self._action['3dblobrgrowing'].setCheckable(True)
        self._action['3dblobrgrowing'].triggered.connect(self.set3DBlobRegionGrowingFlagOn)
        self._action['3drconfidence'] = QAction('Region growing confidence', self)
        self._action['3drconfidence'].setCheckable(True)
        self._action['3drconfidence'].triggered.connect(self.set3DRegionConfidenceFlagOn)
        self._action['3dblobrconfidence'] = QAction('Region growing confidence in selected blob', self)
        self._action['3dblobrconfidence'].setCheckable(True)
        self._action['3dblobrconfidence'].triggered.connect(self.set3DBlobRegionConfidenceFlagOn)
        self._action['activecontour'] = QAction('Active contour')
        self._action['activecontour'].setCheckable(True)
        self._action['activecontour'].triggered.connect(self.setActiveContourFlagOn)
        self._action['3dobject'] = QAction('Segment object', self)
        self._action['3dobject'].triggered.connect(self.roiObject)
        self._action['3dback'] = QAction('Segment background', self)
        self._action['3dback'].triggered.connect(self.roiBackground)
        self._action['3dinvert'] = QAction('Contrast inversion', self)
        self._action['3dinvert'].triggered.connect(self.roiInvert)
        self._action['3dclear'] = QAction('Clear', self)
        self._action['3dclear'].triggered.connect(self.roiClear)
        self._action['showROI'] = QAction('Show ROI', self)
        self._action['showROI'].setCheckable(True)
        self._action['showROI'].triggered.connect(
            lambda: self.setROIVisibility(self._action['showROI'].isChecked()))

        self._2d = QMenu('2D functions', self._popup)
        self._2d.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        self._2d.setWindowFlag(Qt.FramelessWindowHint, True)
        self._2d.setAttribute(Qt.WA_TranslucentBackground, True)
        self._2d.addAction(self._action['2derode'])
        self._2d.addAction(self._action['2ddilate'])
        self._2d.addAction(self._action['2dopen'])
        self._2d.addAction(self._action['2dclose'])
        self._2d.addSeparator()
        self._2d.addAction(self._action['2dbloberode'])
        self._2d.addAction(self._action['2dblobdilate'])
        self._2d.addAction(self._action['2dblobopen'])
        self._2d.addAction(self._action['2dblobclose'])
        self._2d.addSeparator()
        self._2d.addAction(self._action['2dblobcopy'])
        self._2d.addAction(self._action['2dblobcut'])
        self._2d.addAction(self._action['2dblobpaste'])
        self._2d.addAction(self._action['2dblobremove'])
        self._2d.addAction(self._action['2dblobkeep'])
        self._2d.addSeparator()
        self._2d.addAction(self._action['2dblobthreshold'])
        self._2d.addAction(self._action['2drgrowing'])
        self._2d.addAction(self._action['2dblobrgrowing'])
        self._2d.addAction(self._action['2drconfidence'])
        self._2d.addAction(self._action['2dblobrconfidence'])
        self._2d.addSeparator()
        self._2d.addAction(self._action['2dfill'])
        self._2d.addAction(self._action['2dobject'])
        self._2d.addAction(self._action['2dback'])
        self._2d.addAction(self._action['2dinvert'])
        self._2d.addAction(self._action['2dclear'])

        self._3d = QMenu('3D functions', self._popup)
        self._3d.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        self._3d.setWindowFlag(Qt.FramelessWindowHint, True)
        self._3d.setAttribute(Qt.WA_TranslucentBackground, True)
        self._3d.addAction(self._action['3derode'])
        self._3d.addAction(self._action['3ddilate'])
        self._3d.addAction(self._action['3dopen'])
        self._3d.addAction(self._action['3dclose'])
        self._3d.addSeparator()
        self._3d.addAction(self._action['3dbloberode'])
        self._3d.addAction(self._action['3dblobdilate'])
        self._3d.addAction(self._action['3dblobopen'])
        self._3d.addAction(self._action['3dblobclose'])
        self._3d.addSeparator()
        self._3d.addAction(self._action['3dblobcopy'])
        self._3d.addAction(self._action['3dblobcut'])
        self._3d.addAction(self._action['3dblobpaste'])
        self._3d.addAction(self._action['3dblobremove'])
        self._3d.addAction(self._action['3dblobkeep'])
        self._3d.addSeparator()
        self._3d.addAction(self._action['3dblobexpand'])
        self._3d.addAction(self._action['3dblobshrink'])
        self._3d.addSeparator()
        self._3d.addAction(self._action['3dblobthreshold'])
        self._3d.addAction(self._action['3drgrowing'])
        self._3d.addAction(self._action['3dblobrgrowing'])
        self._3d.addAction(self._action['3drconfidence'])
        self._3d.addAction(self._action['3dblobrconfidence'])
        self._3d.addAction(self._action['activecontour'])
        self._3d.addSeparator()
        self._3d.addAction(self._action['3dfill'])
        self._3d.addAction(self._action['3dobject'])
        self._3d.addAction(self._action['3dback'])
        self._3d.addAction(self._action['3dinvert'])
        self._3d.addAction(self._action['3dclear'])

        self._currentroi = QMenu('Set active ROI', self._popup)
        self._currentroi.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        self._currentroi.setWindowFlag(Qt.FramelessWindowHint, True)
        self._currentroi.setAttribute(Qt.WA_TranslucentBackground, True)
        self._roigroup = None

        self._roitools = QMenu('ROI', self._popup)
        self._roitools.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        self._roitools.setWindowFlag(Qt.FramelessWindowHint, True)
        self._roitools.setAttribute(Qt.WA_TranslucentBackground, True)
        self._roitools.addAction(self._action['newroi'])
        self._roitools.addAction(self._action['addroi'])
        self._roitools.addAction(self._action['removeroi'])
        self._roitools.addAction(self._action['removeallroi'])
        self._roitools.addAction(self._action['saveroi'])
        self._roitools.addAction(self._action['saverois'])
        self._roitools.addMenu(self._currentroi)
        self._roitools.addSeparator()
        self._roitools.addAction(self._action['brushflag'])
        self._roitools.addAction(self._action['thresholdbrush'])
        self._roitools.addAction(self._action['brushflag3'])
        self._roitools.addAction(self._action['thresholdbrush3'])
        # < Revision 26/02/2026
        self._roitools.addAction(self._action['rectflag'])
        # < Revision 10/03/2026
        self._roitools.addAction(self._action['thresholdrectflag'])
        # Revision 10/03/2026 >
        self._roitools.addAction(self._action['samflag'])
        # Revision 26/02/2026 >
        self._roitools.addAction(self._action['fillholesflag'])
        self._roitools.addSeparator()
        self._roitools.addMenu(self._2d)
        self._roitools.addMenu(self._3d)
        self._roitools.addSeparator()
        self._roitools.addAction(self._action['undo'])
        self._roitools.addAction(self._action['redo'])

        self._popup.insertMenu(self._popup.actions()[7], self._roitools)
        self._menuVisibility.insertAction(self._menuVisibility.actions()[4], self._action['showROI'])
        self.setROIMenuVisibilityOff()

        # Viewport tooltip

        self._tooltipstr += ('\n\nBrush controls:\n'
                             '\tLeft-click to brush, right-click to erase in draw mode,\n'
                             '\tMouse wheel + SHIFT key to change the brush size.')
        if self._action['showtooltip'].isChecked(): self.setToolTip(self._tooltipstr)
        else: self.setToolTip('')

        # < Revision 18/11/2026
        # Timer

        # self._timer = QTimer()
        # self._timer.timeout.connect(self._onTimer)
        # Revision 18/11/2026 >

    """
    Private attributes

    _rois           SisypheROICollection
    _activeroi      str, name of active SisypheROI
    _roimapper      vtkImageSliceMapper, active roi vtkImageSlice instance
    _activesliceroi vtkImageSlice, active roi
    _slicerois      vtkImageSlice, inactive rois
    _draw           SisypheROIDraw
    _sam            SegmentAnything
    _circle         vtkRegularPolygonSource, brush circle source
    _brush          vtkActor, circle brush representation
    _bbox           vtkPolyLineSource, bounding box selection source
    _selectbox      vtkActor, bounding box representation
    _brushFlag      bool, brush flag (active/inactive) for mouse event
    _fsettings      SisypheSettings
    """

    # Private methods

    # < Revision 26/02/2026
    def _initBoundingBoxActor(self) -> None:
        """
        Initializes the vtkActor used to represent the bounding box of selection.
        Sets up its geometry, mapper, and visual properties.
        """
        self._bbox = vtkPolyLineSource()
        pts = vtkPoints()
        pts.InsertNextPoint(0, 1, 0)
        pts.InsertNextPoint(0, 0, 0)
        pts.InsertNextPoint(1, 0, 0)
        pts.InsertNextPoint(1, 1, 0)
        pts.InsertNextPoint(0, 1, 0)
        self._bbox.SetPoints(pts)
        mapper = vtkPolyDataMapper2D()
        mapper.SetInputConnection(self._bbox.GetOutputPort())
        mapper.ScalarVisibilityOff()
        self._selectbox = vtkActor2D()
        self._selectbox.SetMapper(mapper)
        self._selectbox.GetProperty().SetLineWidth(self._lwidth)
        self._selectbox.GetProperty().SetColor(1.0, 1.0, 1.0)
        self._selectbox.SetVisibility(False)
        self._renderer.AddActor(self._selectbox)
    # Revision 26/02/2026 >

    def _initBrushActor(self) -> None:
        """
        Initializes the vtkActor used to represent the circular brush cursor.
        Sets up its geometry, mapper, and visual properties.
        """
        r = self._draw.getBrushRadius()  # + 0.5
        self._circle = vtkRegularPolygonSource()
        self._circle.GeneratePolygonOff()
        self._circle.SetNumberOfSides(int(10 * r))
        self._circle.SetRadius(r)
        self._circle.SetCenter(0, 0, 0)
        if self._orient == 0: self._circle.SetNormal(0.0, 0.0, 1.0)
        elif self._orient == 1: self._circle.SetNormal(0.0, 1.0, 0.0)
        elif self._orient == 2: self._circle.SetNormal(1.0, 0.0, 0.0)
        mapper = vtkPolyDataMapper()
        mapper.SetInputConnection(self._circle.GetOutputPort())
        mapper.ScalarVisibilityOff()
        self._brush = vtkActor()
        self._brush.SetMapper(mapper)
        self._brush.GetProperty().EdgeVisibilityOn()
        self._brush.GetProperty().SetLineWidth(self._lwidth)
        self._brush.GetProperty().SetColor(1.0, 1.0, 1.0)
        self._renderer.AddActor(self._brush)

    def _updateActiveSliceROI(self) -> None:
        """
        Updates the vtkImageSlice for the currently active ROI.
        Replaces the existing active ROI slice with a new one based on the current active ROI's data and properties.
        """
        if self._activeroi is not None:
            # delete previous self._activesliceroi vtkImageSlice
            if self._activesliceroi is not None:
                if self._stack.HasImage(self._activesliceroi): self._stack.RemoveImage(self._activesliceroi)
                del self._activesliceroi
                self._activesliceroi = None
            # delete r mapper
            if self._roimapper is not None:
                del self._roimapper
                self._roimapper = None
            if self.hasROI():
                # create new self._activesliceroi vtkImageSlice and vtkImageSliceMapper
                roi = self._rois[self._activeroi]
                self._roimapper = vtkImageSliceMapper()
                self._roimapper.BorderOff()
                self._roimapper.SliceAtFocalPointOn()
                self._roimapper.SliceFacesCameraOn()
                self._roimapper.SetInputData(roi.getVTKImage())
                self._activesliceroi = vtkImageSlice()
                self._activesliceroi.SetMapper(self._roimapper)
                self._activesliceroi.SetVisibility(roi.getVisibility())
                prop = self._activesliceroi.GetProperty()
                prop.SetLayerNumber(51)
                prop.SetInterpolationTypeToNearest()
                prop.SetLookupTable(roi.getvtkLookupTable())
                prop.UseLookupTableScalarRangeOn()
                prop.SetOpacity(roi.getAlpha())
                self._stack.AddImage(self._activesliceroi)
            else: self._activeroi = None

    # < Revision 02/11/2024
    # add blended parameter
    def _updateSliceROI(self, blended: vtkImageData | None = None) -> None:
        """
        Updates the vtkImageSlice for the inactive ROIs.
        Blends all visible, inactive ROIs into a single vtkImageSlice for efficient rendering.

        Parameters
        ----------
        blended : vtkImageData | None (optional)
            pre-blended image to use, for synchronization purposes (default None).
        """
        if self._slicerois is not None:
            # delete previous non-active rois vtkImageSlice (self._slicerois)
            if self._stack.HasImage(self._slicerois):
                self._stack.RemoveImage(self._slicerois)
            del self._slicerois
            self._slicerois = None
        if self.getNumberOfROI() > 1:
            if blended is None:
                # create new non-active rois vtkImageSlice (self._slicerois)
                blend = vtkImageBlend()
                blend.SetBlendModeToCompound()
                blend.CompoundAlphaOn()
                index = 0
                # < Revision 22/03/2025
                for roi in self._rois:
                    if roi.getName() != self._activeroi and roi.getVisibility():
                        rgb = vtkImageMapToColors()
                        rgb.SetOutputFormatToRGBA()
                        rgb.SetInputData(roi.getVTKImage())
                        rgb.SetLookupTable(roi.getvtkLookupTable())
                        rgb.Update()
                        # blended image is used later, without vtkImageBlend processing, if only one roi.
                        blended = rgb.GetOutput()
                        blend.AddInputData(blended)
                        blend.SetOpacity(index, roi.getAlpha())
                        index += 1
                # use vtkImageBlend to process blended image only if more than one roi (index > 1).
                # if only one roi (index = 1), blended image is already computed in the previous loop,
                # no need for vtkImageBlend processing.
                if index > 1:
                    blend.Update()
                    blended = blend.GetOutput()
                # Revision 22/03/2025 >
            if blended is not None:
                mapper = vtkImageSliceMapper()
                mapper.BorderOff()
                mapper.SliceAtFocalPointOn()
                mapper.SliceFacesCameraOn()
                mapper.SetInputData(blended)
                self._slicerois = vtkImageSlice()
                self._slicerois.SetMapper(mapper)
                prop = self._slicerois.GetProperty()
                prop.SetLayerNumber(50)
                prop.SetInterpolationTypeToNearest()
                self._stack.AddImage(self._slicerois)
    # Revision 02/11/2024 >

    def _updateBrush(self) -> None:
        """
        Updates the brush actor's properties (size, orientation, color) based on the current settings.
        """
        if self._volume is not None:
            r = self._draw.getBrushRadius()  # + 0.5
            self._circle.SetNumberOfSides(int(10 * r))
            self._circle.SetRadius(r * self._volume.getSpacing()[self._orient])
            if self._orient == 0: self._circle.SetNormal(0.0, 0.0, 1.0)
            elif self._orient == 1: self._circle.SetNormal(0.0, 1.0, 0.0)
            elif self._orient == 2: self._circle.SetNormal(1.0, 0.0, 0.0)
            self._circle.Update()
            if self._activeroi is not None:
                self._brush.GetProperty().SetColor(self._rois[self._activeroi].getColor())
            # < Revision 18/11/2026
            self._brush.SetVisibility(False)
            # Revision 18/11/2026 >

    def _updateExclusiveFlags(self, flag: str = '') -> None:
        """
        Manages the check state of mutually exclusive ROI tool actions in the popup menu.

        Parameters
        ----------
        flag : str (optional)
            name of the flag to be set as active. If empty, all flags are deactivated.
        """
        if isinstance(flag, str):
            # < Revision 26/02/2026
            # add 'rectflag', 'thresholdrectflag' & 'samflag' actions
            flags = ['brushflag', 'thresholdbrush', 'brushflag3', 'thresholdbrush3', '2dblobdilate',
                     '2dbloberode', '2dblobopen', '2dblobclose', '2dblobcopy', '2dblobcut', '2dblobpaste',
                     '2dblobremove', '2dblobkeep', '2dblobthreshold', '2dfill', '2drgrowing', '2dblobrgrowing',
                     '2drconfidence', '2dblobrconfidence', '3dblobdilate', '3dbloberode', '3dblobopen', '3dblobclose',
                     '3dblobcopy', '3dblobcut', '3dblobpaste', '3dblobremove', '3dblobkeep', '3dblobexpand',
                     '3dblobshrink', '3dblobthreshold', '3dfill', '3drgrowing', '3dblobrgrowing', '3drconfidence',
                     '3dblobrconfidence', 'activecontour', 'rectflag', 'thresholdrectflag', 'samflag']
            # Revision 26/02/2026 >
            if flag in flags:
                for f in flags:
                    self._action[f].setChecked(f == flag)
                if self.getBrushFlag() > 0:
                    self._brush.SetVisibility(True)
                    self.setDefaultMouseCursor()
                else:
                    self._brush.SetVisibility(False)
                    self.setCrossHairMouseCursor()
            else:
                for f in flags:
                    self._action[f].setChecked(False)
                self._brush.SetVisibility(False)
                self.setDefaultMouseCursor()
        else: raise TypeError('parameter type {} is not str.'.format(type(flag)))

    def _updateROIMenu(self) -> None:
        """
        Rebuilds the 'Set active ROI' submenu based on the current list of ROIs.
        """
        self._currentroi.clear()
        if len(self._rois) > 0:
            self.setROIMenuVisibilityOn()
            self._roigroup = QActionGroup(self._popup)
            self._roigroup.setExclusive(True)
            for roi in self._rois:
                r = QAction(roi.getName(), self)
                self._roigroup.addAction(r)
                r.setCheckable(True)
                r.setChecked(self._activeroi == roi.getName())
                r.triggered.connect(lambda: self.setActiveROI(self._roigroup.checkedAction().text(), signal=True))
                self._currentroi.addAction(r)
        else: self.setROIMenuVisibilityOff()

    def _updateCameraOrientation(self) -> None:
        """
        Overrides the base class method to update the brush and ROI visibility based on the new orientation.
        Currently, this method calls the superclass's implementation.
        """
        super()._updateCameraOrientation()
        self._updateBrush()
        # < Revision 06/11/2025
        # if not self.isCurrentOrientationIsotropic(): self.setROIVisibilityOff()
        # else: self.setROIVisibilityOn()
        self.setROIVisibilityOn()
        # Revision 06/11/2025 >

    def _getClickedMatrixCoordinate(self) -> list[int]:
        """
        Converts the last clicked display coordinates to matrix (voxel) coordinates.

        Returns
        -------
        list[int]
            (x, y, z) matrix coordinates corresponding to the last mouse click.
        """
        last = self._window.GetInteractorStyle().GetLastPos()
        p = list(self._getWorldFromDisplay(last[0], last[1]))
        f = self._renderer.GetActiveCamera().GetFocalPoint()
        d = 2 - self._orient
        p[d] = f[d]
        p = self._getWorldToMatrixCoordinate(p)
        return p

    # Public synchronization event methods

    def synchroniseROISelectionChanged(self, obj: QWidget, r: str, blended: vtkImageData | None) -> None:
        """
        Synchronizes the active ROI selection from another SliceROIViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceROIViewWidget instance that emitted the signal.
        r : str
            name of the new active ROI.
        blended : vtkImageData | None (optional)
            pre-blended image to use, for synchronization purposes (default None).
        """
        if obj != self and self.hasVolume():
            # < Revision 02/11/2024
            # < Revision 26/06/2026
            # rois = obj._slicerois
            # if rois is None: blended = None
            # else: blended = rois.GetMapper().GetInput()
            # Revision 26/06/2026 >
            # Revision 02/11/2024 >
            self.setActiveROI(r, blended, signal=False)

    def synchroniseROIAttributesChanged(self, obj: QWidget) -> None:
        """
        Synchronizes ROI attribute changes (e.g., color, visibility) from another SliceROIViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceROIViewWidget instance that emitted the signal.
        """
        if obj != self and self.hasVolume():
            # < Revision 02/11/2024
            # noinspection PyProtectedMember
            rois = obj._slicerois
            if rois is None: blended = None
            else: blended = rois.GetMapper().GetInput()
            # Revision 02/11/2024 >
            self.updateROIAttributes(blended, signal=False)

    def synchroniseROIModified(self, obj: QWidget) -> None:
        """
        Synchronizes ROI data modifications from another SliceROIViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceROIViewWidget instance that emitted the signal.
        """
        if obj != self and self.hasVolume():
            self.updateROIDisplay()

    def synchroniseBrushRadiusChanged(self, obj: QWidget, radius: int) -> None:
        """
        Synchronizes the brush radius from another SliceROIViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceROIViewWidget instance that emitted the signal.
        radius : int
            new brush radius in voxels.
        """
        if obj != self and self.hasVolume():
            self.setBrushRadius(radius, signal=False)

    def synchroniseROIFlagChanged(self, obj: QWidget, function: str, param: Any) -> None:
        """
        Synchronizes a generic ROI-related flag or method call from another SliceROIViewWidget instance.

        Parameters
        ----------
        obj : QWidget
            SliceROIViewWidget instance that emitted the signal.
        function : str
            name of the method to call.
        param : Any
            parameter to pass to the method.
        """
        if obj != self and self.hasVolume():
            f = getattr(self, function)
            if param is None: f(signal=False)
            else: f(param, signal=False)

    # < Revision 18/11/2026
    # add synchroniseFocusChanged method
    def synchroniseFocusChanged(self, obj: QWidget) -> None:
        if obj != self:
            self._focus = False
            if self.hasROI() and self.getROIVisibility():
                if self.getBrushFlag() > 0:
                    self._brush.SetVisibility(False)
                    self._renderwindow.Render()
            elif self._action['showinfo'].isChecked:
                self._info['bottomright'].SetVisibility(False)
                self._renderwindow.Render()
    # Revision 18/11/2026 >

    # Public methods

    def getSliceIndex(self) -> int:
        """
        Get the integer index of the currently displayed slice.

        Returns
        -------
        int
            current slice index.
        """
        f = self._renderer.GetActiveCamera().GetFocalPoint()
        d = 2 - self._orient
        s = self._volume.getSpacing()
        return int(round(f[d] / s[d]))

    def removeVolume(self) -> None:
        """
        Remove the reference SisypheVolume and all associated ROIs.
        Currently, this method calls the superclass's implementation.
        """
        self.removeAllROI()
        super().removeVolume()

    def setVolume(self, volume: SisypheVolume) -> None:
        """
        Set the reference SisypheVolume and configures ROI-related components.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        volume : SisypheVolume
            reference SisypheVolume to display.
        """
        super().setVolume(volume)
        self._draw.setVolume(volume)
        self._rois.setReferenceID(volume)
        self._updateBrush()
        self._brush.SetVisibility(False)

    def setROICollection(self, rois: SisypheROICollection) -> None:
        """
        Set the SisypheROICollection instance for the widget and activates the first ROI.

        Parameters
        ----------
        rois : SisypheROICollection
            collection of ROIs to manage.
        """
        if isinstance(rois, SisypheROICollection):
            self._rois = rois
            self.setActiveROI(self._rois[0].getName(), signal=False)
        else: raise TypeError('parameter type {} is not SisypheROICollection.'.format(type(rois)))

    def getROICollection(self) -> SisypheROICollection:
        """
        Get the SisypheROICollection instance of the widget.

        Returns
        -------
        SisypheROICollection
            managed ROI collection.
        """
        return self._rois

    def newROI(self) -> None:
        """
        Create a new, empty SisypheROI instance, adds it to the collection, and sets it as active.
        """
        roi = SisypheROI(self._volume)
        roi.setAlpha(0.5)
        roi.setName('ROI' + str(len(self._rois)))
        self._rois.append(roi)
        self.setActiveROI(roi, signal=True)
        # noinspection PyUnresolvedReferences
        self.ROIListChanged.emit(roi.getName())
        if not self._action['showROI'].isChecked(): self._action['showROI'].setChecked(True)

    def addROI(self, roi: SisypheROI) -> None:
        """
        Add a pre-existing SisypheROI instance to the collection and sets it as active.

        Parameters
        ----------
        roi : SisypheROI
            SisypheROI instance to add.
        """
        if isinstance(roi, SisypheROI):
            roi.setOrigin(self._volume.getOrigin())
            if roi.getName() == '': roi.setName('ROI' + str(len(self._rois)))
            self._rois.append(roi)
            self.setActiveROI(roi, signal=True)
            # noinspection PyUnresolvedReferences
            self.ROIListChanged.emit(roi.getName())
            if not self._action['showROI'].isChecked(): self._action['showROI'].setChecked(True)
        else: raise TypeError('parameter type {} is not SisypheROI.'.format(type(roi)))

    def loadROI(self, filenames: str | list[str] | None = None) -> None:
        """
        Load one or more SisypheROI instances from files (.xroi) and adds them to the collection.

        Parameters
        ----------
        filenames : str | list[str] | None, optional
            single path or list of paths to SisypheROI files (.xroi). If None, a file dialog is shown.
        """
        if filenames is None:
            filt = 'SisypheROI (*{})'.format(SisypheROI.getFileExt())
            filenames = QFileDialog.getOpenFileNames(self, 'Load Sisyphe ROI',
                                                     dirname(self._volume.getFilename()), filt)
            QApplication.processEvents()
        elif isinstance(filenames, str): filenames = [filenames]
        if filenames:
            chdir(filenames[0])
            for filename in filenames:
                filename = abspath(filename)
                roi = SisypheROI()
                try:
                    roi.load(filename)
                    if roi.getReferenceID() == self._volume.getID():
                        roi.setOrigin(self._volume.getOrigin())
                        self._rois.append(roi)
                        self.setActiveROI(roi, signal=True)
                        # noinspection PyUnresolvedReferences
                        self.ROIListChanged.emit(roi.getName())
                        if not self._action['showROI'].isChecked(): self._action['showROI'].setChecked(True)
                    else: messageBox(self, 'Load Sisyphe ROI', 'ROI ID is not same as reference volume.')
                except Exception as msg:
                    messageBox(self, title='Load {} error'.format(basename(filename)), text='{}'.format(msg))

    def removeROI(self) -> None:
        """
        Remove the currently active SisypheROI instance from the collection.
        """
        if self.hasROI():
            if self._activeroi in self._rois: del self._rois[self._activeroi]
            if self._rois.count() > 0:
                self.setActiveROI(self._rois[0].getName(), signal=True)
                # noinspection PyUnresolvedReferences
                self.ROIListChanged.emit(self._rois[0].getName())
            else:
                self.updateROIAttributes()
                # noinspection PyUnresolvedReferences
                self.ROIAttributesChanged.emit(self)
                if self._draw.getUndo(): self._draw.clearLIFO()
                # noinspection PyUnresolvedReferences
                self.ROIListChanged.emit('')

    def removeAllROI(self) -> None:
        """
        Removes all SisypheROI instance from the collection.
        """
        if self.hasROI():
            self._rois.clear()
            self.updateROIAttributes()
            # noinspection PyUnresolvedReferences
            self.ROIAttributesChanged.emit(self)
            if self._draw.getUndo(): self._draw.clearLIFO()
            # noinspection PyUnresolvedReferences
            self.ROIListChanged.emit('')

    def saveROI(self) -> None:
        """
        Save the currently active SisypheROI instance to its file. If no file is associated, a save dialog is shown.
        """
        if self.hasROI():
            roi = self._rois[self._activeroi]
            try:
                if not roi.hasFilename():
                    filename = join(dirname(self._volume.getFilename()), roi.getName()) + roi.getFileExt()
                    roi.save(filename)
                else: roi.save()
                if self._draw.getUndo(): self._draw.clearLIFO()
            except Exception as msg:
                messageBox(self, title='Save {} error'.format(basename(roi.getFilename())), text='{}'.format(msg))

    def saveAllROI(self) -> None:
        """
        Save all SisypheROI instances in the collection to their respective files.
        """
        if self.hasROI():
            for roi in self._rois:
                try:
                    if not roi.hasFilename():
                        filename = join(dirname(self._volume.getFilename()), roi.getName()) + roi.getFileExt()
                        roi.save(filename)
                    else: roi.save()
                    QApplication.processEvents()
                except Exception as msg:
                    messageBox(self, title='Save {} error'.format(basename(roi.getFilename())), text='{}'.format(msg))
                    return
            if self._draw.getUndo(): self._draw.clearLIFO()

    def getNumberOfROI(self) -> int:
        """
        Gets the total number of SisypheROI instance in the collection.

        Returns
        -------
        int
            number of SisypheROI instance.
        """
        return len(self._rois)

    def hasROI(self) -> bool:
        """
        Check if the widget contains any SisypheROI instances.

        Returns
        -------
        bool
            True if at least one SisypheROI instance exists, False otherwise.
        """
        return len(self._rois) > 0

    # < Revision 02/11/2024
    # add blended parameter
    def setActiveROI(self,
                     r: str | SisypheROI,
                     blended: vtkImageData | None = None,
                     signal: bool = True) -> None:
        """
        Set the specified SisypheROI instance as the active one for drawing and editing.

        Parameters
        ----------
        r : str | SisypheROI
            SisypheROI instance to activate, identified by its name or instance.
        blended : vtkImageData | None (optional)
            pre-blended image of non-active SisypheROI instances for synchronization (default None).
        signal : bool, optional
            If True, emits the ROISelectionChanged signal (default True).
        """
        if self.hasROI():
            if isinstance(r, SisypheROI): r = r.getName()
            if isinstance(r, str):
                if r != self._activeroi:
                    if r in self._rois:
                        self._activeroi = r
                        self._draw.setROI(self._rois[r])
                        # < Revision 02/11/2024
                        # self.updateROIAttributes()
                        self.updateROIAttributes(blended, signal=False)
                        # Revision 02/11/2024 >
                        if signal:
                            if blended is None:
                                if self._slicerois is not None:
                                    blended = self._slicerois.GetMapper().GetInput()
                            # noinspection PyUnresolvedReferences
                            self.ROISelectionChanged.emit(self, r, blended)
    # Revision 02/11/2024 >

    def getActiveROI(self) -> SisypheROI | None:
        """
        Get the currently active SisypheROI instance.

        Returns
        -------
        SisypheROI | None
            active SisypheROI instance, or None if no ROI is active.
        """
        if self.hasROI():
            if self._activeroi is not None: return self._rois[self._activeroi]
            else: return None
        else: raise AttributeError('No ROI.')

    def getROI(self, name: str) -> SisypheROI:
        """
        Get a specific SisypheROI instance by its name.

        Parameters
        ----------
        name : str
            name of the ROI to retrieve.

        Returns
        -------
        SisypheROI
            SisypheROI instance with the specified name.
        """
        if isinstance(name, str): return self._rois[name]
        else: raise TypeError('parameter type {} is not str.'.format(type(name)))

    def getROINames(self) -> list[str]:
        """
        Get a list of all SisypheROI instance names in the collection.

        Returns
        -------
        list[str]
            list of SisypheROI instance names.
        """
        return self._rois.keys()

    def updateROIName(self, old: str, name: str) -> None:
        """
        Update the internal active SisypheROI instance name if it has been changed externally.

        Parameters
        ----------
        old : str
            old name of the SisypheROI instance.
        name : str
            new name of the SisypheROI instance.
        """
        if self._activeroi == old:
            self._activeroi = name

    def getDrawInstance(self) -> SisypheROIDraw:
        """
        Get the SisypheROIDraw instance used for drawing operations.

        Returns
        -------
        SisypheROIDraw
            current drawing utility instance.
        """
        return self._draw

    def setDrawInstance(self, draw: SisypheROIDraw) -> None:
        """
        Set the SisypheROIDraw instance to be used for drawing operations.

        Parameters
        ----------
        draw : SisypheROIDraw
            new drawing utility instance.
        """
        if isinstance(draw, SisypheROIDraw): self._draw = draw
        else: raise TypeError('parameter type {} is not SisypheROIDraw'.format(type(draw)))

    # noinspection unresolved-references
    def setBrushRadius(self, r: int, signal: bool = True) -> None:
        """
        Sets the radius of the drawing brush.

        Parameters
        ----------
        r : int
            new brush radius in pixels.
        signal : bool, optional
            If True, emits the BrushRadiusChanged signal (default True).
        """
        if isinstance(r, int):
            self._draw.setBrushRadius(r)
            self._updateBrush()
            if signal:
                self.BrushRadiusChanged.emit(self, r)
                self._brush.SetVisibility(True)
        else: raise TypeError('parameter type {} is not int.'.format(type(r)))

    def getBrushRadius(self) -> int:
        """
        Get the current radius of the drawing brush.

        Returns
        -------
        int
            current brush radius in pixels.
        """
        return self._draw.getBrushRadius()

    def setMorphologyRadius(self, r: int | float) -> None:
        """
        Set the radius for morphological operations (e.g., erode, dilate).

        Parameters
        ----------
        r : int | float
            new radius for morphological kernels.
        """
        if isinstance(r, (int, float)): self._draw.setMorphologyRadius(r)
        else: raise TypeError('parameter type {} is not int or float.'.format(type(r)))

    def getMorphologyRadius(self) -> int:
        """
        Get the current radius for morphological operations.

        Returns
        -------
        int
            current morphological kernel radius.
        """
        return self._draw.getMorphologyRadius()

    def setBrushVisibility(self, v: bool) -> None:
        """
        Set the visibility of the brush cursor.

        Parameters
        ----------
        v : bool
            True to show the brush, False to hide it.
        """
        if isinstance(v, bool):
            self._brush.SetVisibility(v)
            if v:
                f = self._renderer.GetActiveCamera().GetFocalPoint()
                self._brush.SetPosition(f)
            self._renderwindow.Render()
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def getBrushVisibility(self) -> bool:
        """
        Get the current visibility of the brush cursor.

        Returns
        -------
        bool
            True if the brush is visible, False otherwise.
        """
        return self._brush.GetVisibility()

    def setBrushVisibilityOn(self) -> None:
        """
        Show the brush cursor.
        """
        self.setBrushVisibility(True)

    def setBrushVisibilityOff(self) -> None:
        """
        Hide the brush cursor.
        """
        self.setBrushVisibility(False)

    def setROIVisibility(self, v: bool, signal: bool = True) -> None:
        """
        Set the visibility of all ROI layers.

        Parameters
        ----------
        v : bool
            True to show ROIs, False to hide them.
        signal : bool, optional
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self._activesliceroi is not None:
            if isinstance(v, bool):
                if self._slicerois is not None: self._slicerois.SetVisibility(v)
                if self._activesliceroi is not None: self._activesliceroi.SetVisibility(v)
                self._action['showROI'].setChecked(v)
                if not v: self.setSolidBrushFlag(v, signal=False)
                self.setROIMenuVisibility(v)
                self._renderwindow.Render()
                if signal:
                    # noinspection PyUnresolvedReferences
                    self.ROIFlagChanged.emit(self, 'setROIVisibility', v)
            else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setROIVisibilityOn(self, signal: bool = True) -> None:
        """
        Show all ROI layers.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setROIVisibility(True, signal)

    def setROIVisibilityOff(self, signal: bool = True) -> None:
        """
        Hide all ROI layers.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setROIVisibility(False, signal)

    def getROIVisibility(self) -> bool:
        """
        Get the visibility state of the active ROI layer.

        Returns
        -------
        bool
            True if the active ROI is visible, False otherwise.
        """
        if self._activesliceroi is not None: return self._activesliceroi.GetVisibility() > 0
        else: return False

    def setROIMenuVisibility(self, v: bool) -> None:
        """
        Enable or disable the ROI tools in the popup menu.

        Parameters
        ----------
        v : bool
            True to enable the menu, False to disable it.
        """
        if isinstance(v, bool):
            self._2d.setEnabled(v)
            self._3d.setEnabled(v)
            self._currentroi.setEnabled(v)
            self._action['removeroi'].setEnabled(v)
            self._action['removeallroi'].setEnabled(v)
            self._action['saveroi'].setEnabled(v)
            self._action['saverois'].setEnabled(v)
            self._action['brushflag'].setEnabled(v)
            self._action['thresholdbrush'].setEnabled(v)
            self._action['brushflag3'].setEnabled(v)
            self._action['thresholdbrush3'].setEnabled(v)
            self._action['fillholesflag'].setEnabled(v)
            self._action['undo'].setEnabled(v and self.getUndo())
            self._action['redo'].setEnabled(v and self.getUndo())
            self._action['showROI'].setEnabled(self.hasROI())
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def setROIMenuVisibilityOn(self) -> None:
        """
        Enable the ROI tools in the popup menu.
        """
        self.setROIMenuVisibility(True)

    def setROIMenuVisibilityOff(self) -> None:
        """
        Disable the ROI tools in the popup menu.
        """
        self.setROIMenuVisibility(False)

    def getROIMenuVisibility(self) -> bool:
        """
        Get the enabled state of the ROI tools menu.

        Returns
        -------
        bool
            True if the menu is enabled, False otherwise.
        """
        return self._roitools.isEnabled()

    def setNoROIFlag(self, signal: bool = True) -> None:
        """
        Deactivate all ROI drawing and editing tool flags.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self._updateExclusiveFlags()
        if signal:
            # noinspection PyUnresolvedReferences
            self.ROIFlagChanged.emit(self, 'setNoROIFlag', None)

    def setSolidBrushFlag(self, f: bool, signal: bool = True) -> None:
        """
        Activate or deactivate the solid 2D disk brush tool.

        Parameters
        ----------
        f : bool
            True to activate the tool, False to deactivate.
        signal : bool, optional
            If True, emits the ROIFlagChanged signal (default True).
        """
        if isinstance(f, bool):
            if self.hasROI() and self.getROIVisibility() and f:
                self._updateExclusiveFlags('brushflag')
                self._draw.setBrushType('solid')
            else: self._updateExclusiveFlags()
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'setSolidBrushFlag', f)
        else: raise TypeError('parameter type {} is not bool.'.format(f))

    def setSolidBrushFlagOn(self, signal: bool = True) -> None:
        """
        Activate the solid 2D disk brush tool.

        Parameters
        ----------
        signal : bool, optional
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setSolidBrushFlag(True, signal)

    def setSolidBrushFlagOff(self, signal: bool = True) -> None:
        """
        Deactivate the solid 2D disk brush tool.

        Parameters
        ----------
        signal : bool, optional
            If True, emits the `ROIFlagChanged` signal (default True).
        """
        self.setSolidBrushFlag(False, signal)

    def getSolidBrushFlag(self) -> bool:
        """
        Get the active state of the solid 2D disk brush tool.

        Returns
        -------
        bool
            True if the tool is active, False otherwise.
        """
        return self._action['brushflag'].isChecked()

    def setSolidBrush3Flag(self, f: bool, signal: bool = True) -> None:
        """
        Activate or deactivate the solid 3D sphere brush tool.

        Parameters
        ----------
        f : bool
            True to activate the tool, False to deactivate.
        signal : bool, optional
            If True, emits the ROIFlagChanged signal (default True).
        """
        if isinstance(f, bool):
            if self.hasROI() and self.getROIVisibility() and f:
                self._updateExclusiveFlags('brushflag3')
                self._draw.setBrushType('solid3')
            else: self._updateExclusiveFlags()
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'setSolidBrush3Flag', f)
        else: raise TypeError('parameter type {} is not bool.'.format(f))

    def setSolidBrush3FlagOn(self, signal: bool = True) -> None:
        """
        Activate the solid 3D sphere brush tool.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setSolidBrush3Flag(True, signal)

    def setSolidBrush3FlagOff(self, signal: bool = True) -> None:
        """
        Deactivate the solid 3D sphere brush tool.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setSolidBrush3Flag(False, signal)

    def getSolidBrush3Flag(self) -> bool:
        """
        Get the active state of the solid 3D sphere brush tool.

        Returns
        -------
        bool
            True if the tool is active, False otherwise.
        """
        return self._action['brushflag3'].isChecked()

    def setThresholdBrushFlag(self, f: bool, signal: bool = True) -> None:
        """
        Activate or deactivate the threshold-based 2D disk brush tool.

        Parameters
        ----------
        f : bool
            True to activate the tool, False to deactivate.
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if isinstance(f, bool):
            if self.hasROI() and self.getROIVisibility() and f:
                self._updateExclusiveFlags('thresholdbrush')
                self._draw.setBrushType('threshold')
            else: self._updateExclusiveFlags()
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'setThresholdBrushFlag', f)
        else: raise TypeError('parameter type {} is not bool.'.format(f))

    def setThresholdBrushFlagOn(self, signal: bool = True) -> None:
        """
        Activate the threshold-based 2D disk brush tool.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setSolidBrushFlag(True, signal)

    def setThresholdBrushFlagOff(self, signal: bool = True) -> None:
        """
        Deactivate the threshold-based 2D disk brush tool.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setSolidBrushFlag(False, signal)

    def getThresholdBrushFlag(self) -> bool:
        """
        Get the active state of the threshold-based 2D disk brush tool.

        Returns
        -------
        bool
            True if the tool is active, False otherwise.
        """
        return self._action['thresholdbrush'].isChecked()

    def setThresholdBrush3Flag(self, f: bool, signal: bool = True) -> None:
        """
        Activate or deactivate the threshold-based 3D sphere brush tool.

        Parameters
        ----------
        f : bool
            True to activate the tool, False to deactivate.
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if isinstance(f, bool):
            if self.hasROI() and self.getROIVisibility() and f:
                self._updateExclusiveFlags('thresholdbrush3')
                self._draw.setBrushType('threshold3')
            else: self._updateExclusiveFlags()
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'setThresholdBrush3Flag', f)
        else: raise TypeError('parameter type {} is not bool.'.format(f))

    def setThresholdBrush3FlagOn(self, signal: bool = True) -> None:
        """
        Activate the threshold-based 3D sphere brush tool.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setSolidBrush3Flag(True, signal)

    def setThresholdBrush3FlagOff(self, signal: bool = True) -> None:
        """
        Deactivate the threshold-based 3D sphere brush tool.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setSolidBrush3Flag(False, signal)

    def getThresholdBrush3Flag(self) -> bool:
        """
        Gets the active state of the threshold-based 3D sphere brush tool.

        Returns
        -------
        bool
            True if the tool is active, False otherwise.
        """
        return self._action['thresholdbrush3'].isChecked()

    def getBrushFlag(self) -> int:
        """
        Get an integer code representing the currently active brush tool.

        Returns
        -------
        int
            1 for solid 2D, 2 for threshold 2D, 3 for solid 3D, 4 for threshold 3D, 0 for none.
        """
        if self._action['brushflag'].isChecked(): return 1
        elif self._action['thresholdbrush'].isChecked(): return 2
        elif self._action['brushflag3'].isChecked(): return 3
        elif self._action['thresholdbrush3'].isChecked(): return 4
        else: return 0

    def get2DBrushFlag(self) -> bool:
        """
        Check if any 2D brush tool is active.

        Returns
        -------
        bool
            True if a 2D brush is active, False otherwise.
        """
        return self._action['brushflag'].isChecked() or \
               self._action['thresholdbrush'].isChecked()

    def get3DBrushFlag(self) -> bool:
        """
        Check if any 3D brush tool is active.

        Returns
        -------
        bool
            True if a 3D brush is active, False otherwise.
        """
        return self._action['brushflag3'].isChecked() or \
               self._action['thresholdbrush3'].isChecked()

    # < Revision 26/02/2026
    # add setDrawRectangleFlag method
    def setDrawRectangleFlag(self, f: bool, signal: bool = True) -> None:
        """
        Activate or deactivate rectangle drawing tool.

        Parameters
        ----------
        f : bool
            True to activate drawing tool, False to deactivate.
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if isinstance(f, bool):
            if self.hasROI() and self.getROIVisibility() and f:
                self._updateExclusiveFlags('rectflag')
            else: self._updateExclusiveFlags()
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'setDrawRectangleFlag', f)
        else: raise TypeError('parameter type {} is not bool.'.format(type(f)))
    # Revision 26/02/2026 >

    # < Revision 26/02/2026
    # add getDrawRectangleFlag method
    def getDrawRectangleFlag(self) -> bool:
        """
        Get the state of the rectangle drawing tool.

        Returns
        -------
        bool
            True if drawing tool is active, False otherwise.
        """
        return self._action['rectflag'].isChecked()
    # Revision 26/02/2026 >

    # < Revision 10/03/2026
    # add setDrawRectangleFlag method
    def setDrawThresholdRectangleFlag(self, f: bool, signal: bool = True) -> None:
        """
        Activate or deactivate drawing tool by thresholding within rectangle boundaries.

        Parameters
        ----------
        f : bool
            True to activate drawing tool, False to deactivate.
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if isinstance(f, bool):
            if self.hasROI() and self.getROIVisibility() and f:
                self._updateExclusiveFlags('thresholdrectflag')
            else: self._updateExclusiveFlags()
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'setDrawThresholdRectangleFlag', f)
        else: raise TypeError('parameter type {} is not bool.'.format(type(f)))
    # Revision 10/03/2026 >

    # < Revision 10/03/2026
    # add getDrawRectangleFlag method
    def getDrawThresholdRectangleFlag(self) -> bool:
        """
        Get the state of the drawing tool by thresholding within rectangle boundaries.

        Returns
        -------
        bool
            True if drawing tool is active, False otherwise.
        """
        return self._action['thresholdrectflag'].isChecked()
    # Revision 10/03/2026 >

    # < Revision 26/02/2026
    # add setSamFlag method
    def setSamFlag(self, f: bool, signal: bool = True) -> None:
        """
        Activate or deactivate segment anything tool.

        Parameters
        ----------
        f : bool
            True to activate segment anything tool, False to deactivate.
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if isinstance(f, bool):
            if self.hasROI() and self.getROIVisibility() and f:
                self._updateExclusiveFlags('samflag')
            else: self._updateExclusiveFlags()
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'setSamFlag', f)
        else: raise TypeError('parameter type {} is not bool.'.format(type(f)))
    # Revision 26/02/2026 >

    # < Revision 26/02/2026
    # add getSamFlag method
    def getSamFlag(self) -> bool:
        """
        Get the state of the segment anything tool.

        Returns
        -------
        bool
            True if segment anything tool is active, False otherwise.
        """
        return self._action['samflag'].isChecked()
    # Revision 26/02/2026 >

    def setFillHolesFlag(self, f: bool, signal: bool = True) -> None:
        """
        Activate or deactivate automatic hole filling after a brush stroke.

        Parameters
        ----------
        f : bool
            True to activate hole filling, False to deactivate.
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if isinstance(f, bool):
            self._action['fillholesflag'].setChecked(f)
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'setFillHolesFlag', f)
        else: raise TypeError('parameter type {} is not bool.'.format(type(f)))

    def setFillHolesFlagOn(self, signal: bool = True) -> None:
        """
        Activate automatic hole filling.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setFillHolesFlag(True, signal)

    def setFillHolesFlagOff(self, signal: bool = True) -> None:
        """
        Deactivate automatic hole filling.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setFillHolesFlag(False, signal)

    def getFillHolesFlag(self) -> bool:
        """
        Get the state of the automatic hole filling feature.

        Returns
        -------
        bool
            True if hole filling is active, False otherwise.
        """
        return self._action['fillholesflag'].isChecked()

    def set2DBlobDilateFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Dilate Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked blob undergoes a 2D morphological dilatation.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobdilate'].setChecked(True)
            self._updateExclusiveFlags('2dblobdilate')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobDilateFlagOn', None)

    def set2DBlobErodeFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Erode Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked blob undergoes a 2D morphological erosion.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dbloberode'].setChecked(True)
            self._updateExclusiveFlags('2dbloberode')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobErodeFlagOn', None)

    def set2DBlobCloseFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Closing on Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked blob undergoes a 2D morphological closing.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobclose'].setChecked(True)
            self._updateExclusiveFlags('2dblobclose')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobCloseFlagOn', None)

    def set2DBlobOpenFlagOn(self, signal: bool = True) -> None:
        """
        Activates the '2D Opening on Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked blob undergoes a 2D morphological opening.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobopen'].setChecked(True)
            self._updateExclusiveFlags('2dblobopen')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobOpenFlagOn', None)

    def set2DBlobCopyFlagOn(self, signal: bool = True) -> None:
        """
        Activates the '2D Copy Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked blob is copied to the clipboard.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobcopy'].setChecked(True)
            self._updateExclusiveFlags('2dblobcopy')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobCopyFlagOn', None)

    def set2DBlobCutFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Cut Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked blob is cut to the clipboard.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobcut'].setChecked(True)
            self._updateExclusiveFlags('2dblobcut')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobCutFlagOn', None)

    def set2DBlobPasteFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Paste Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the blob on the clipboard is copied wherever the cross-shaped cursor is positioned.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobpaste'].setChecked(True)
            self._updateExclusiveFlags('2dblobpaste')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobPasteFlagOn', None)

    def set2DBlobRemoveFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Remove Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked blob is removed.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobremove'].setChecked(True)
            self._updateExclusiveFlags('2dblobremove')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobRemoveFlagOn', None)

    def set2DBlobKeepFlagOn(self, signal: bool = True) -> None:
        """
        Activates the '2D Keep Only Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, all the blobs are removed except for the blob that is left-clicked.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobkeep'].setChecked(True)
            self._updateExclusiveFlags('2dblobkeep')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobKeepFlagOn', None)

    def set2DBlobThresholdFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Thresholding in Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, a threshold is apllied in the left-clicked blob.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobthreshold'].setChecked(True)
            self._updateExclusiveFlags('2dblobthreshold')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobThresholdFlagOn', None)

    def set2DFillFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Fill from Seed' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked hole is filled.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dfill'].setChecked(True)
            self._updateExclusiveFlags('2dfill')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DFillFlagOn', None)

    def set2DRegionGrowingFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Region Growing' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked pixel is used as the seed for the region growing processing.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2drgrowing'].setChecked(True)
            self._updateExclusiveFlags('2drgrowing')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DRegionGrowingFlagOn', None)

    def set2DBlobRegionGrowingFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Region Growing in Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked pixel of a blob is used as the seed. The region growing processing is restricted
        to the blob area.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobrgrowing'].setChecked(True)
            self._updateExclusiveFlags('2dblobrgrowing')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobRegionGrowingFlagOn', None)

    def set2DRegionConfidenceFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Confidence Connected Region Growing' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked pixel is used as the seed for the region confidence processing.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2drconfidence'].setChecked(True)
            self._updateExclusiveFlags('2drconfidence')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DRegionConfidenceFlagOn', None)

    def set2DBlobRegionConfidenceFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '2D Confidence Connected Region Growing in Selected Blob' tool.
        The processing of this 2D tool is limited to the current displayed slice.
        In this mode, the left-clicked pixel of a blob is used as the seed. The region confidence processing is
        restricted to the blob area.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['2dblobrconfidence'].setChecked(True)
            self._updateExclusiveFlags('2dblobrconfidence')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set2DBlobRegionConfidenceFlagOn', None)

    def set3DBlobDilateFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Dilate Selected Blob' tool.
        In this mode, the left-clicked blob undergoes a 3D morphological dilatation.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobdilate'].setChecked(True)
            self._updateExclusiveFlags('3dblobdilate')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobDilateFlagOn', None)

    def set3DBlobErodeFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Erode Selected Blob' tool.
        In this mode, the left-clicked blob undergoes a 3D morphological erosion.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dbloberode'].setChecked(True)
            self._updateExclusiveFlags('3dbloberode')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobErodeFlagOn', None)

    def set3DBlobCloseFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Closing on Selected Blob' tool.
        In this mode, the left-clicked blob undergoes a 3D morphological closing.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobclose'].setChecked(True)
            self._updateExclusiveFlags('3dblobclose')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobCloseFlagOn', None)

    def set3DBlobOpenFlagOn(self, signal: bool = True) -> None:
        """
        Activates the '3D Opening on Selected Blob' tool.
        In this mode, the left-clicked blob undergoes a 3D morphological opening.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobopen'].setChecked(True)
            self._updateExclusiveFlags('3dblobopen')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobOpenFlagOn', None)

    def set3DBlobCopyFlagOn(self, signal: bool = True) -> None:
        """
        Activates the '3D Copy Selected Blob' tool.
        In this mode, the left-clicked blob is copied to the clipboard.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobcopy'].setChecked(True)
            self._updateExclusiveFlags('3dblobcopy')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobCopyFlagOn', None)

    def set3DBlobCutFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Cut Selected Blob' tool.
        In this mode, the left-clicked blob is cut to the clipboard.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobcut'].setChecked(True)
            self._updateExclusiveFlags('3dblobcut')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobCutFlagOn', None)

    def set3DBlobPasteFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Paste Selected Blob' tool.
        In this mode, the blob on the clipboard is copied wherever the cross-shaped cursor is positioned.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobpaste'].setChecked(True)
            self._updateExclusiveFlags('3dblobpaste')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobPasteFlagOn', None)

    def set3DBlobRemoveFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Remove Selected Blob' tool.
        In this mode, the left-clicked blob is removed.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobremove'].setChecked(True)
            self._updateExclusiveFlags('3dblobremove')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobRemoveFlagOn', None)

    def set3DBlobKeepFlagOn(self, signal: bool = True) -> None:
        """
        Activates the '3D Keep Only Selected Blob' tool.
        In this mode, all the blobs are removed except for the blob that is left-clicked.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobkeep'].setChecked(True)
            self._updateExclusiveFlags('3dblobkeep')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobKeepFlagOn', None)

    def set3DBlobExpandFlagOn(self, v: float, signal: bool = True) -> None:
        """
        Activate the '3D Expand Selected Blob' tool.
        In this mode, the left-clicked blob is expanded with a margin.

        Parameters
        ----------
        v : float
            margin, in mm, to expand the blob.
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobexpand'].setChecked(True)
            self._draw.setThickness(v)
            self._updateExclusiveFlags('3dblobexpand')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobExpandFlagOn', v)

    def set3DBlobShrinkFlagOn(self, v: float, signal: bool = True) -> None:
        """
        Activates the '3D Shrink Selected Blob' tool.
        In this mode, the left-clicked blob is shrinked with a margin.

        Parameters
        ----------
        v : float
            margin, in mm, to shrink the blob.
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobshrink'].setChecked(True)
            self._draw.setThickness(v)
            self._updateExclusiveFlags('3dblobshrink')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobShrinkFlagOn', v)

    def set3DBlobThresholdFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Thresholding in Selected Blob' tool.
        In this mode, a threshold is apllied in the left-clicked blob.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobthreshold'].setChecked(True)
            self._updateExclusiveFlags('3dblobthreshold')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobThresholdFlagOn', None)

    def set3DFillFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Fill from Seed' tool.
        In this mode, the left-clicked hole is filled.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dfill'].setChecked(True)
            self._updateExclusiveFlags('3dfill')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DFillFlagOn', None)

    def set3DRegionGrowingFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Region Growing' tool.
        In this mode, the left-clicked voxel is used as the seed for the region growing processing.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3drgrowing'].setChecked(True)
            self._updateExclusiveFlags('3drgrowing')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DRegionGrowingFlagOn', None)

    def set3DBlobRegionGrowingFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Region Growing in Selected Blob' tool.
        In this mode, the left-clicked voxel of a blob is used as the seed. The region growing processing is restricted
        to the blob area.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobrgrowing'].setChecked(True)
            self._updateExclusiveFlags('3dblobrgrowing')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobRegionGrowingFlagOn', None)

    def set3DRegionConfidenceFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Confidence Connected Region Growing' tool.
        In this mode, the left-clicked pixel is used as the seed for the region confidence processing.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3drconfidence'].setChecked(True)
            self._updateExclusiveFlags('3drconfidence')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DRegionConfidenceFlagOn', None)

    def set3DBlobRegionConfidenceFlagOn(self, signal: bool = True) -> None:
        """
        Activate the '3D Confidence Connected Region Growing in Selected Blob' tool.
        In this mode, the left-clicked voxel of a blob is used as the seed. The region confidence processing is
        restricted to the blob area.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            self._action['3dblobrconfidence'].setChecked(True)
            self._updateExclusiveFlags('3dblobrconfidence')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'set3DBlobRegionConfidenceFlagOn', None)

    def setActiveContourFlagOn(self, signal: bool = True) -> None:
        """
        Activate the 'Active Contour' segmentation tool.
        In this mode, the left-clicked voxel is used to initialize the active contour.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if self.hasROI() and self.getROIVisibility():
            # < Revision 16/11/2026
            self._lastp = None
            # Revision 16/11/2026 >
            self._action['activecontour'].setChecked(True)
            self._updateExclusiveFlags('activecontour')
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'setActiveContourFlagOn', None)

    def get2DBlobDilateFlag(self) -> bool:
        """
        Get the current state of the '2D Dilate Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobdilate'].isChecked()
        else: return False

    def get2DBlobErodeFlag(self) -> bool:
        """
        Get the current state of the '2D Erode Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dbloberode'].isChecked()
        else: return False

    def get2DBlobCloseFlag(self) -> bool:
        """
        Get the current state of the '2D Closing Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobclose'].isChecked()
        else: return False

    def get2DBlobOpenFlag(self) -> bool:
        """
        Get the current state of the '2D Opening Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobopen'].isChecked()
        else: return False

    def get2DBlobCopyFlag(self) -> bool:
        """
        Get the current state of the '2D Copy Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobcopy'].isChecked()
        else: return False

    def get2DBlobCutFlag(self) -> bool:
        """
        Get the current state of the '2D Cut Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobcut'].isChecked()
        else: return False

    def get2DBlobPasteFlag(self) -> bool:
        """
        Get the current state of the '2D Paste Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobpaste'].isChecked()
        else: return False

    def get2DBlobRemoveFlag(self) -> bool:
        """
        Get the current state of the '2D Remove Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobremove'].isChecked()
        else: return False

    def get2DBlobKeepFlag(self) -> bool:
        """
        Get the current state of the '2D Keep Only Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobkeep'].isChecked()
        else: return False

    def get2DBlobThresholdFlag(self) -> bool:
        """
        Get the current state of the '2D Thresholding in Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobthreshold'].isChecked()
        else: return False

    def get2DFillFlag(self) -> bool:
        """
        Get the current state of the '2D Fill from Seed' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dfill'].isChecked()
        else: return False

    def get2DRegionGrowingFlag(self) -> bool:
        """
        Get the current state of the '2D Region Growing' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2drgrowing'].isChecked()
        else: return False

    def get2DBlobRegionGrowingFlag(self) -> bool:
        """
        Get the current state of the '2D Region Growing in Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobrgrowing'].isChecked()
        else: return False

    def get2DRegionConfidenceFlag(self) -> bool:
        """
        Get the current state of the '2D Confidence Connected Region Growing' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2drconfidence'].isChecked()
        else: return False

    def get2DBlobRegionConfidenceFlag(self) -> bool:
        """
        Get the current state of the '2D Confidence Connected Region Growing in Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['2dblobrconfidence'].isChecked()
        else: return False

    def get3DBlobDilateFlag(self) -> bool:
        """
        Get the current state of the '3D Dilate Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobdilate'].isChecked()
        else: return False

    def get3DBlobErodeFlag(self) -> bool:
        """
        Get the current state of the '3D Erode Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dbloberode'].isChecked()
        else: return False

    def get3DBlobCloseFlag(self) -> bool:
        """
        Get the current state of the '3D Closing Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobclose'].isChecked()
        else: return False

    def get3DBlobOpenFlag(self) -> bool:
        """
        Get the current state of the '3D Opening Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobopen'].isChecked()
        else: return False

    def get3DBlobCopyFlag(self) -> bool:
        """
        Get the current state of the '3D Copy Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobcopy'].isChecked()
        else: return False

    def get3DBlobCutFlag(self) -> bool:
        """
        Get the current state of the '3D Cut Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobcut'].isChecked()
        else: return False

    def get3DBlobPasteFlag(self) -> bool:
        """
        Get the current state of the '3D Paste Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobpaste'].isChecked()
        else: return False

    def get3DBlobRemoveFlag(self) -> bool:
        """
        Get the current state of the '3D Remove Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobremove'].isChecked()
        else: return False

    def get3DBlobKeepFlag(self) -> bool:
        """
        Get the current state of the '3D Keep Only Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobkeep'].isChecked()
        else: return False

    def get3DBlobExpandFlag(self) -> bool:
        """
        Get the current state of the '3D Expand Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobexpand'].isChecked()
        else: return False

    def get3DBlobShrinkFlag(self) -> bool:
        """
        Get the current state of the '3D Shrink Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobshrink'].isChecked()
        else: return False

    def get3DBlobThresholdFlag(self) -> bool:
        """
        Get the current state of the '3D Thresholding in Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobthreshold'].isChecked()
        else: return False

    def get3DFillFlag(self) -> bool:
        """
        Get the current state of the '3D Fill from Seed' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dfill'].isChecked()
        else: return False

    def get3DRegionGrowingFlag(self) -> bool:
        """
        Get the current state of the '3D Region Growing' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3drgrowing'].isChecked()
        else: return False

    def get3DBlobRegionGrowingFlag(self) -> bool:
        """
        Get the current state of the '3D Region Growing in Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobrgrowing'].isChecked()
        else: return False

    def get3DRegionConfidenceFlag(self) -> bool:
        """
        Get the current state of the '3D Confidence Connected Region Growing' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3drconfidence'].isChecked()
        else: return False

    def get3DBlobRegionConfidenceFlag(self) -> bool:
        """
        Get the current state of the '3D Confidence Connected Region Growing in Selected Blob' tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['3dblobrconfidence'].isChecked()
        else: return False

    def getActiveContourFlag(self) -> bool:
        """
        Get the current state of the 'Active Contour' segmentation tool.

        Returns
        -------
        bool
            True if tool is activated.
        """
        if self.hasROI() and self.getROIVisibility():
            return self._action['activecontour'].isChecked()
        else: return False

    def setUndoOn(self, signal: bool = True) -> None:
        """
        Enable the undo/redo functionality.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setUndo(True, signal)

    def setUndoOff(self, signal: bool = True) -> None:
        """
        Disable the undo/redo functionality.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        self.setUndo(False, signal)

    def setUndo(self, v: bool, signal: bool = True) -> None:
        """
        Set the state of the undo/redo functionality.

        Parameters
        ----------
        v : bool
            True to enable undo/redo, False to disable.
        signal : bool (optional)
            If True, emits the ROIFlagChanged signal (default True).
        """
        if isinstance(v, bool):
            self._draw.setUndo(v)
            self._action['undo'].setEnabled(v)
            self._action['redo'].setEnabled(v)
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIFlagChanged.emit(self, 'setUndo', v)
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def getUndo(self) -> bool:
        """
        Get the current state of the undo/redo functionality.

        Returns
        -------
        bool
            True if undo/redo is enabled, False otherwise.
        """
        return self._draw.getUndo()

    def sliceMinus(self) -> None:
        """
        Navigate to the previous slice and updates the brush position.
        Currently, this method calls the superclass's implementation.
        """
        super().sliceMinus()
        if self.hasROI() and self.getROIVisibility() and self.getBrushFlag() > 0:
            p = list(self._brush.GetPosition())
            f = self._renderer.GetActiveCamera().GetFocalPoint()
            d = 2 - self._orient
            p[d] = f[d] - 1.0
            self._brush.SetPosition(p)
            self._renderwindow.Render()

    def slicePlus(self) -> None:
        """
        Navigate to the next slice and updates the brush position.
        Currently, this method calls the superclass's implementation.
        """
        super().slicePlus()
        if self.hasROI() and self.getROIVisibility() and self.getBrushFlag() > 0:
            p = list(self._brush.GetPosition())
            f = self._renderer.GetActiveCamera().GetFocalPoint()
            d = 2 - self._orient
            p[d] = f[d] - 1.0
            self._brush.SetPosition(p)
            self._renderwindow.Render()

    def undo(self) -> None:
        """
        Perform an undo operation on the active ROI.
        """
        self._draw.popUndoLIFO()
        self._roimapper.GetInput().Modified()
        self._renderwindow.Render()
        # noinspection PyUnresolvedReferences
        self.ROIModified.emit(self)

    def redo(self) -> None:
        """
        Perform a redo operation on the active ROI.
        """
        self._draw.popRedoLIFO()
        self._roimapper.GetInput().Modified()
        self._renderwindow.Render()
        # noinspection PyUnresolvedReferences
        self.ROIModified.emit(self)

    def updateROIDisplay(self, signal: bool = False) -> None:
        """
        Force a modification and re-render of the ROI data.

        Parameters
        ----------
        signal : bool (optional)
            If True, emits the ROIModified signal (default False).
        """
        if self._volume is not None:
            if self._roimapper is not None:  self._roimapper.GetInput().Modified()
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIModified.emit(self)
            self._renderwindow.Render()

    # < Revision 02/11/2024
    # add blended parameter
    def updateROIAttributes(self,
                            blended: vtkImageData | None = None,
                            signal: bool = False):
        """
        Perform a full update of all ROI-related visual components.

        Parameters
        ----------
        blended : vtkImageData | None (optional)
            pre-blended image of non-active ROIs for synchronization (default None).
        signal : bool (optional)
            If True, emits the ROIAttributesChanged signal (default False).
        """
        if self._volume is not None:
            self._updateSliceROI(blended)
            self._updateActiveSliceROI()
            self._updateBrush()
            self._updateROIMenu()
            self._renderwindow.Render()
            if self._rois.count() == 0:
                self._draw.removeROI()
            if signal:
                # noinspection PyUnresolvedReferences
                self.ROIAttributesChanged.emit(self)
    # Revision 02/11/2024 >

    def getPopupROI(self) -> QMenu:
        """
        Get the 'ROI' tools submenu from the popup menu.

        Returns
        -------
        QMenu
            'ROI' submenu.
        """
        return self._roitools

    def popupROIEnabled(self) -> None:
        """
        Enable the 'ROI' tools submenu in the popup menu.
        """
        # noinspection unresolved-references
        self._roitools.menuAction().setVisible(True)

    def popupROIDisabled(self) -> None:
        """
        Disable the 'ROI' tools submenu in the popup menu.
        """
        # noinspection unresolved-references
        self._roitools.menuAction().setVisible(False)

    # 2D ROI functions

    def sliceFlip(self, flipx: bool, flipy: bool) -> None:
        """
        Flip the current slice of the active ROI horizontally and/or vertically.

        Parameters
        ----------
        flipx : bool
            True to flip horizontally.
        flipy : bool
            True to flip vertically.
        """
        if self.hasROI() and self.getROIVisibility():
            index = self.getSliceIndex()
            self._draw.flipSlice(index, self._orient, flipx, flipy)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def sliceMove(self, movex: int, movey: int) -> None:
        """
        Shift the current slice of the active ROI by a given offset.

        Parameters
        ----------
        movex : int
            shift amount in the x-direction (in voxels).
        movey : int
            shift amount in the y-direction (in voxels).
        """
        if self.hasROI() and self.getROIVisibility():
            index = self.getSliceIndex()
            self._draw.shiftSlice(index, self._orient, movex, movey)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def sliceDilate(self) -> None:
        """
        Apply a 2D morphological dilation to the current slice of the active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            index = self.getSliceIndex()
            self._draw.morphoSliceDilate(index, self._orient)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def sliceErode(self) -> None:
        """
        Apply a 2D morphological erosion to the current slice of the active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            index = self.getSliceIndex()
            self._draw.morphoSliceErode(index, self._orient)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def sliceOpen(self) -> None:
        """
        Apply a 2D morphological opening to the current slice of the active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            index = self.getSliceIndex()
            self._draw.morphoSliceOpening(index, self._orient)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def sliceClose(self) -> None:
        """
        Apply a 2D morphological closing to the current slice of the active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            index = self.getSliceIndex()
            self._draw.morphoSliceClosing(index, self._orient)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def sliceBackground(self) -> None:
        """
        Segment the background of the reference SisypheVolume on the current slice and adds it to the active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            index = self.getSliceIndex()
            self._draw.backgroundSegmentSlice(index, self._orient)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def sliceObject(self) -> None:
        """
        Segment the foreground object of the reference SisypheVolume on the current slice and adds it to the active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            index = self.getSliceIndex()
            self._draw.objectSegmentSlice(index, self._orient)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def sliceInvert(self) -> None:
        """
        Invert the binary values of the current slice of the active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            index = self.getSliceIndex()
            self._draw.binaryNotSlice(index, self._orient)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def sliceClear(self) -> None:
        """
        Clear all voxels on the current slice of the active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            index = self.getSliceIndex()
            self._draw.clearSlice(index, self._orient)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def sliceDrawSelection(self) -> None:
        """
        Draw mouse selection area on the current slice of the active ROI.
        """
        if self._selectbox.GetVisibility():
            pts = list()
            i: cython.int
            for i in range(self._bbox.GetPoints().GetNumberOfPoints()-1):
                p = self._bbox.GetPoints().GetPoint(i)
                p = list(self._getWorldFromDisplay(p[0], p[1]))
                f = self._renderer.GetActiveCamera().GetFocalPoint()
                d = 2 - self._orient
                p[d] = f[d]
                pts.append(array(self._getWorldToMatrixCoordinate(p)))
                if i == 0: pmin = pts[0]
                else:
                    # noinspection PyUnboundLocalVariable
                    if all(pmin > pts[-1]): pmin = pts[-1]
            i = argmax(abs(pts[1] - pts[0]))
            h = pts[1][i] - pts[0][i]
            i = argmax(abs(pts[3] - pts[0]))
            w = pts[3][i] - pts[0][i]
            pmin = pmin.astype(int)
            # < Revision 10/03/2026
            # self._draw.drawRectangle(pmin.tolist(), [w, h], self._orient)
            if self._action['rectflag'].isChecked():
                self._draw.drawRectangle(pmin.tolist(), [w, h], self._orient)
            elif self._action['thresholdrectflag'].isChecked():
                self._draw.drawThresholdedRectangle(pmin.tolist(), [w, h], self._orient)
            # Revision 10/03/2026 >
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    # < Revision 05/03/2026
    # add sliceEraseSelection method
    def sliceEraseSelection(self) -> None:
        """
        Erase mouse selection area on the current slice of the active ROI.
        """
        if self._selectbox.GetVisibility():
            pts = list()
            i: cython.int
            for i in range(self._bbox.GetPoints().GetNumberOfPoints()-1):
                p = self._bbox.GetPoints().GetPoint(i)
                p = list(self._getWorldFromDisplay(p[0], p[1]))
                f = self._renderer.GetActiveCamera().GetFocalPoint()
                d = 2 - self._orient
                p[d] = f[d]
                pts.append(array(self._getWorldToMatrixCoordinate(p)))
                if i == 0: pmin = pts[0]
                else:
                    # noinspection PyUnboundLocalVariable
                    if all(pmin > pts[-1]): pmin = pts[-1]
            i = argmax(abs(pts[1] - pts[0]))
            h = pts[1][i] - pts[0][i]
            i = argmax(abs(pts[3] - pts[0]))
            w = pts[3][i] - pts[0][i]
            pmin = pmin.astype(int)
            self._draw.drawRectangle(pmin.tolist(), [w, h], self._orient, 0)
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)
    # Revision 05/03/2026 >

    def setSamModel(self, model: SegmentAnything) -> None:
        """
        Set the SegmentAnything pre-trained model attribute.

        Parameters
        ----------
        model : SegmentAnything
            Segment Anything (MedSAM) pre-trained model
        """
        self._sam = model

    def getSamModel(self) -> SegmentAnything:
        """
        Get the SegmentAnything pre-trained model attribute.

        Returns
        -------
        SegmentAnything
            Segment Anything (MedSAM) pre-trained model
        """
        return self._sam

    # noinspection unbound-local-variable,unresolved-references
    def sliceSam(self) -> None:
        """
        Segment the current slice of the active ROI with the SegmentAnything pre-trained model in the mouse selection area.
        """
        if self._sam:
            if self._selectbox.GetVisibility():
                wait = DialogWait()
                wait.open()
                wait.setInformationText('Segment anything processing...')
                try:
                    # bounding box
                    pts = list()
                    i: cython.int
                    for i in range(self._bbox.GetPoints().GetNumberOfPoints() - 1):
                        p = self._bbox.GetPoints().GetPoint(i)
                        p = list(self._getWorldFromDisplay(p[0], p[1]))
                        f = self._renderer.GetActiveCamera().GetFocalPoint()
                        d = 2 - self._orient
                        p[d] = f[d]
                        pts.append(array(self._getWorldToMatrixCoordinate(p)))
                        if i == 0:
                            pmin = pts[0]
                            pmax = pts[0]
                        else:
                            if all(pts[-1] <= pmin): pmin = pts[-1]
                            if all(pts[-1] >= pmax): pmax = pts[-1]
                    pmin = pmin.astype(int).tolist()
                    pmax = pmax.astype(int).tolist()
                    if self._orient == 0: bbox = [pmin[0], pmin[1], pmax[0], pmax[1]]
                    elif self._orient == 1: bbox = [pmin[0], pmin[2], pmax[0], pmax[2]]
                    else: bbox = [pmin[1], pmin[2], pmax[1], pmax[2]]
                    # Segment anything
                    self._sam.setROI(self._draw.getROI())
                    self._sam.setSlice(self.getVolume(), self.getSliceIndex(), self._orient)
                    self._sam.segment(bbox)
                    self._draw.appendSliceToLIFO(self.getSliceIndex(), self._orient)
                    self._roimapper.GetInput().Modified()
                    self._renderwindow.Render()
                    self.ROIModified.emit(self)
                except:
                    wait.hide()
                    messageBox(self,
                               title='Segment anything',
                               text='Segment anything error.')
                wait.close()
        else:
            messageBox(self,
                       title='Segment anything' ,
                       text='No segment anything model.')

    # 3D ROI functions

    def roiDilate(self) -> None:
        """
        Apply a 3D morphological dilation to the entire active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            self._draw.morphoDilate()
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def roiErode(self) -> None:
        """
        Apply a 3D morphological erosion to the entire active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            self._draw.morphoErode()
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def roiOpen(self) -> None:
        """
        Apply a 3D morphological opening to the entire active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            self._draw.morphoOpening()
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def roiClose(self) -> None:
        """
        Apply a 3D morphological closing to the entire active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            self._draw.morphoClosing()
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def roiBackground(self) -> None:
        """
        Segment the background of the entire reference volume and adds it to the active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            self._draw.backgroundSegment()
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def roiObject(self) -> None:
        """
        Segment the foreground object of the entire reference volume and adds it to the active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            self._draw.objectSegment()
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def roiInvert(self) -> None:
        """
        Invert the binary values of the entire active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            self._draw.binaryNOT()
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def roiClear(self) -> None:
        """
        Clear all voxels in the entire active ROI.
        """
        if self.hasROI() and self.getROIVisibility():
            self._draw.clear()
            self._roimapper.GetInput().Modified()
            self._renderwindow.Render()
            # noinspection PyUnresolvedReferences
            self.ROIModified.emit(self)

    def updateRender(self) -> None:
        """
        Force a modification of the ROI data and re-renders the scene.
        Currently, this method calls the superclass's implementation.
        """
        self._roimapper.GetInput().Modified()
        super().updateRender()

    def connectBrushRadius(self, func: Callable[[int], []] | None = None) -> None:
        self._connectradius = func

    # Private event methods

    def _onWheelForwardEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles the mouse wheel forward VTK event to decrease brush size when Alt is pressed.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event.
        """
        # Brush radius Shift + Wheel
        if self.hasROI() and self.getROIVisibility():

            if (self.getBrushFlag() and
                self._interactor.GetShiftKey()):

                # < Revision 17/11/2026
                # change brush radius
                if self._connectradius is not None:
                    self._connectradius(1)
                    self._brush.SetVisibility(True)
                return
                # Revision 17/11/2026 >

            # < Revision 19/11/2026
            elif (self.getActiveContourFlag() and
                  self._interactor.GetShiftKey()):

                if self._lastp is not None:
                    v = self._draw.getActiveContourNumberOfIterations() + 500
                    if v < 10500:
                        self._draw.setActiveContourNumberOfIterations(v)
                        wait = DialogWait()
                        wait.setInformationText('Active contour segmentation...')
                        wait.addInformationText('{} iterations'.format(self._draw.getActiveContourNumberOfIterations()))
                        wait.open()
                        QApplication.processEvents()
                        self._draw.popUndoLIFO()
                        self._draw.activeContourSegmentation(self._lastp[0],
                                                             self._lastp[1],
                                                             self._lastp[2], wait)
                        wait.close()
                        self._roimapper.GetInput().Modified()
                        self._renderwindow.Render()
                    return

            elif ((self.get2DRegionConfidenceFlag() or self.get2DBlobRegionConfidenceFlag())
                  and self._interactor.GetShiftKey()):

                if self._lastp is not None:
                    v = self._draw.getConfidenceConnectedSigma() + 0.5
                    if v < 5.5:
                        self._draw.setConfidenceConnectedSigma(v)
                        self._draw.popUndoLIFO()
                        index = self.getSliceIndex()
                        if self.get2DRegionConfidenceFlag():
                            self._draw.regionGrowingConfidenceSlice(index,
                                                                    self._orient,
                                                                    self._lastp[0],
                                                                    self._lastp[1],
                                                                    self._lastp[2])
                        else:
                            self._draw.regionGrowingConfidenceBlobSlice(index,
                                                                        self._orient,
                                                                        self._lastp[0],
                                                                        self._lastp[1],
                                                                        self._lastp[2])
                        self._roimapper.GetInput().Modified()
                        self._renderwindow.Render()
                    return

            elif ((self.get3DRegionConfidenceFlag() or self.get3DBlobRegionConfidenceFlag())
                  and self._interactor.GetShiftKey()):

                if self._lastp is not None:
                    v = self._draw.getConfidenceConnectedSigma() + 0.5
                    if v < 5.5:
                        self._draw.setConfidenceConnectedSigma(v)
                        wait = DialogWait()
                        wait.setInformationText('Region confidence connected segmentation...')
                        wait.addInformationText('Sigma {}'.format(v))
                        wait.open()
                        QApplication.processEvents()
                        self._draw.popUndoLIFO()
                        if self.get3DRegionConfidenceFlag():
                            self._draw.regionGrowingConfidence(self._lastp[0],
                                                               self._lastp[1],
                                                               self._lastp[2])
                        else:
                            self._draw.regionGrowingConfidenceBlob(self._lastp[0],
                                                                   self._lastp[1],
                                                                   self._lastp[2])
                        wait.close()
                        self._roimapper.GetInput().Modified()
                        self._renderwindow.Render()
                    return
            # Revision 19/11/2026 >
        super()._onWheelForwardEvent(obj, evt_name)
        self._renderwindow.Render()

    def _onWheelBackwardEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles the mouse wheel backward VTK event to increase brush size when Alt is pressed.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event.
        """
        # Brush radius Shift + Wheel
        if self.hasROI() and self.getROIVisibility():

            if self.getBrushFlag() > 0 and self._interactor.GetShiftKey():
                # < Revision 17/11/2026
                # change brush radius
                if self._connectradius is not None:
                    self._connectradius(-1)
                    self._brush.SetVisibility(True)
                return
                # Revision 17/11/2026 >

            # < Revision 19/11/2026
            elif (self.getActiveContourFlag() and
                  self._interactor.GetShiftKey()):

                if self._lastp is not None:
                    v = self._draw.getActiveContourNumberOfIterations() - 500
                    if v > 0:
                        self._draw.setActiveContourNumberOfIterations(v)
                        wait = DialogWait()
                        wait.setInformationText('Active contour segmentation...')
                        wait.addInformationText('{} iterations'.format(self._draw.getActiveContourNumberOfIterations()))
                        wait.open()
                        QApplication.processEvents()
                        self._draw.popUndoLIFO()
                        self._draw.activeContourSegmentation(self._lastp[0],
                                                             self._lastp[1],
                                                             self._lastp[2], wait)
                        wait.close()
                        self._roimapper.GetInput().Modified()
                        self._renderwindow.Render()
                    return

            elif ((self.get2DRegionConfidenceFlag() or self.get2DBlobRegionConfidenceFlag())
                  and self._interactor.GetShiftKey()):

                if self._lastp is not None:
                    v = self._draw.getConfidenceConnectedSigma() - 0.5
                    if v > 0.0:
                        self._draw.setConfidenceConnectedSigma(v)
                        self._draw.popUndoLIFO()
                        index = self.getSliceIndex()
                        if self.get2DRegionConfidenceFlag():
                            self._draw.regionGrowingConfidenceSlice(index,
                                                                    self._orient,
                                                                    self._lastp[0],
                                                                    self._lastp[1],
                                                                    self._lastp[2])
                        else:
                            self._draw.regionGrowingConfidenceBlobSlice(index,
                                                                        self._orient,
                                                                        self._lastp[0],
                                                                        self._lastp[1],
                                                                        self._lastp[2])
                        self._roimapper.GetInput().Modified()
                        self._renderwindow.Render()
                    return

            elif ((self.get3DRegionConfidenceFlag() or self.get3DBlobRegionConfidenceFlag())
                  and self._interactor.GetShiftKey()):

                if self._lastp is not None:
                    v = self._draw.getConfidenceConnectedSigma() - 0.5
                    if v > 0.0:
                        self._draw.setConfidenceConnectedSigma(v)
                        wait = DialogWait()
                        wait.setInformationText('Region confidence connected segmentation...')
                        wait.addInformationText('Sigma {}'.format(v))
                        wait.open()
                        QApplication.processEvents()
                        self._draw.popUndoLIFO()
                        if self.get3DRegionConfidenceFlag():
                            self._draw.regionGrowingConfidence(self._lastp[0],
                                                               self._lastp[1],
                                                               self._lastp[2])
                        else:
                            self._draw.regionGrowingConfidenceBlob(self._lastp[0],
                                                                   self._lastp[1],
                                                                   self._lastp[2])
                        wait.close()
                        self._roimapper.GetInput().Modified()
                        self._renderwindow.Render()
                    return
            # Revision 19/11/2026 >
        super()._onWheelBackwardEvent(obj, evt_name)
        self._renderwindow.Render()

    # noinspection unresolved-references
    def _onMouseMoveEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles mouse move VTK events for ROI drawing.
        Updates brush position and performs drawing/erasing if a mouse button is pressed.
        Updates selection rectangle if a mouse button is pressed.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event.
        """
        if self.hasROI() and self.getROIVisibility():
            interactorstyle = self._window.GetInteractorStyle()

            if (self._interactor.GetControlKey() or
                self._interactor.GetShiftKey() or
                self._interactor.GetKeySym() == 'Alt_L' or
                self.getZoomFlag() or
                self.getMoveFlag() or
                self.getLevelFlag()):

                # < Revision 10/07/2026
                if self._brushFlag0 is None:
                    self._brushFlag0 = self.getBrushFlag()
                    self._brush.SetVisibility(False)
                super()._onMouseMoveEvent(obj, evt_name)
                # Revision 10/07/2026 >

            # < Revision 26/02/2026
            elif (self.getDrawRectangleFlag() or
                  self.getDrawThresholdRectangleFlag() or
                  self.getSamFlag()):

                # < Revision 05/03/2026
                # if interactorstyle.GetButton() == 1:
                if interactorstyle.GetButton() in (1, 3):
                    pts = self._bbox.GetPoints()
                    first = pts.GetPoint(0)[:2]
                    last = interactorstyle.GetLastPos()
                    w = last[0] - first[0]
                    h = last[1] - first[1]
                    pts.SetPoint(0, first[0], first[1], 0)
                    pts.SetPoint(1, first[0], first[1]+h, 0)
                    pts.SetPoint(2, first[0]+w, first[1]+h, 0)
                    pts.SetPoint(3, first[0]+w, first[1], 0)
                    pts.SetPoint(4, first[0], first[1], 0)
                    pts.Modified()
                    self._bbox.Modified()
                    self._selectbox.SetVisibility(True)
                    self._renderwindow.Render()
                return
                # Revision 05/03/2026 >
            # Revision 26/02/2026 >

            elif self.getBrushFlag() > 0:

                if not self._focus:
                    self._focus = True
                    self.FocusChanged.emit(self)
                self._brush.SetVisibility(True)
                last = interactorstyle.GetLastPos()
                p = list(self._getWorldFromDisplay(last[0], last[1]))
                f = self._renderer.GetActiveCamera().GetFocalPoint()
                d = 2 - self._orient
                if self._orient == 1: p[d] = f[d] + 1.0
                else: p[d] = f[d] - 1.0
                self._brush.SetPosition(p)
                if interactorstyle.GetButton() != 0:
                    p[d] = f[d]
                    p = self._getWorldToMatrixCoordinate(p)
                    if self._window.GetInteractorStyle().GetButton() == 1:
                        self._draw.brush(p[0], p[1], p[2], self._orient)
                    elif self._window.GetInteractorStyle().GetButton() == 3:
                        self._draw.erase(p[0], p[1], p[2], self._orient)
                    self._roimapper.GetInput().Modified()
                    # < Revision 14/11/2025
                    # self.ROIModified.emit(self)
                    # no synchronization to speed up 2D brush control
                    if self.getBrushFlag() not in (1, 2):
                        self.ROIModified.emit(self)
                    # Revision 14/11/2025 >
                self._renderwindow.Render()

        else: super()._onMouseMoveEvent(obj, evt_name)

    # noinspection unresolved-references
    def _onLeftPressEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles left mouse press VTK events to trigger the active ROI tool.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event.
        """
        if self.hasROI() and self.getROIVisibility():

            # add getCenteredCursorFlag in conditions
            if (self._interactor.GetControlKey() or
                self._interactor.GetShiftKey() or
                self._interactor.GetKeySym() == 'Alt_L' or
                self.getZoomFlag() or
                self.getMoveFlag() or
                self.getLevelFlag()):

                # < Revision 20/03/2025
                if self._brushFlag0 is None:
                    self._brushFlag0 = self.getBrushFlag()
                    self._brush.SetVisibility(False)
                super()._onLeftPressEvent(obj, evt_name)
                # Revision 20/03/2025 >

            elif (self.getDrawRectangleFlag() or
                  self.getDrawThresholdRectangleFlag() or
                  self.getSamFlag()):

                # < Revision 26/02/2026
                last = self._window.GetInteractorStyle().GetLastPos()
                pts = self._bbox.GetPoints()
                pts.SetPoint(0, last[0], last[1], 0)
                pts.SetPoint(1, last[0], last[1]-1, 0)
                pts.SetPoint(2, last[0]+1, last[1]-1, 0)
                pts.SetPoint(3, last[0]+1, last[1], 0)
                pts.SetPoint(4, last[0], last[1], 0)
                pts.Modified()
                self._bbox.Modified()
                if self._activeroi is not None:
                    self._selectbox.GetProperty().SetColor(self._rois[self._activeroi].getColor())
                self._selectbox.SetVisibility(True)
                self._renderwindow.Render()
                return
                # Revision 26/02/2026 >

            else:
                if not self.isSelected(): self.select()
                p = self._getClickedMatrixCoordinate()
                # < Revision 16/11/2026
                self._lastp = p
                # Revision 16/11/2026 >
                # Brush draw
                if self.getBrushFlag() > 0:
                    # < Revision 17/11/2026
                    # add the current ROI to the "undo" LIFO stack before drawing
                    # this statement is removed from the _onLeftReleaseEvent() method
                    if self.get2DBrushFlag():
                        index = self.getSliceIndex()
                        self._draw.appendSliceToLIFO(index, self._orient)
                    else: self._draw.appendVolumeToLIFO()
                    # Revision 17/11/2026 >
                    self._draw.brush(p[0], p[1], p[2], self._orient)
                # 2D Dilate selected blob
                elif self._action['2dblobdilate'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.morphoSliceBlobDilate(index, self._orient, p[0], p[1], p[2])
                # 2D Erode selected blob
                elif self._action['2dbloberode'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.morphoSliceBlobErode(index, self._orient, p[0], p[1], p[2])
                # 2D Close selected blob
                elif self._action['2dblobclose'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.morphoSliceBlobClosing(index, self._orient, p[0], p[1], p[2])
                # 2D Open selected blob
                elif self._action['2dblobopen'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.morphoSliceBlobOpening(index, self._orient, p[0], p[1], p[2])
                # 2D Copy selected blob
                elif self._action['2dblobcopy'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.copyBlobSlice(index, self._orient, p[0], p[1], p[2])
                # 2D Cut selected blob
                elif self._action['2dblobcut'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.cutBlobSlice(index, self._orient, p[0], p[1], p[2])
                # 2D Paste blob
                elif self._action['2dblobpaste'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.pasteBlobSlice(index, self._orient, p[0], p[1], p[2])
                # 2D Remove selected blob
                elif self._action['2dblobremove'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.blobRemoveSlice(index, self._orient, p[0], p[1], p[2])
                # 2D Keep selected blob
                elif self._action['2dblobkeep'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.blobSelectSlice(index, self._orient, p[0], p[1], p[2])
                # 2D Thresholding in selected blob
                elif self._action['2dblobthreshold'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.thresholdingBlobSlice(index, self._orient, p[0], p[1], p[2])
                # 2D fill
                elif self._action['2dfill'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.seedFillSlice(index, self._orient, p[0], p[1], p[2])
                # 2D Region growing
                elif self._action['2drgrowing'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.regionGrowingSlice(index, self._orient, p[0], p[1], p[2])
                # 2D Region growing in selected blob
                elif self._action['2dblobrgrowing'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.regionGrowingBlobSlice(index, self._orient, p[0], p[1], p[2])
                # 2D Region confidence
                elif self._action['2drconfidence'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.regionGrowingConfidenceSlice(index, self._orient, p[0], p[1], p[2])
                # 2D Region confidence in selected blob
                elif self._action['2dblobrconfidence'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.regionGrowingConfidenceBlobSlice(index, self._orient, p[0], p[1], p[2])
                # 3D Dilate selected blob
                elif self._action['3dblobdilate'].isChecked():
                    wait = DialogWait()
                    wait.open()
                    wait.setInformationText('Morphology dilate of selected blob...')
                    QApplication.processEvents()
                    self._draw.morphoBlobDilate(p[0], p[1], p[2])
                    wait.close()
                # 3D Erode selected blob
                elif self._action['3dbloberode'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Morphology erode of selected blob...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.morphoBlobErode(p[0], p[1], p[2])
                    wait.close()
                # 3D Close selected blob
                elif self._action['3dblobclose'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Morphology closing of selected blob...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.morphoBlobClosing(p[0], p[1], p[2])
                    wait.close()
                # 3D Open selected blob
                elif self._action['3dblobopen'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Morphology opening of selected blob...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.morphoBlobOpening(p[0], p[1], p[2])
                    wait.close()
                # 3D Copy selected blob
                elif self._action['3dblobcopy'].isChecked():
                    self._draw.copyBlob(p[0], p[1], p[2])
                # 3D Cut selected blob
                elif self._action['3dblobcut'].isChecked():
                    self._draw.cutBlob(p[0], p[1], p[2])
                # 3D Paste blob
                elif self._action['3dblobpaste'].isChecked():
                    self._draw.pasteBlob(p[0], p[1], p[2])
                # 3D Remove selected blob
                elif self._action['3dblobremove'].isChecked():
                    self._draw.blobRemove(p[0], p[1], p[2])
                # 3D Keep selected blob
                elif self._action['3dblobkeep'].isChecked():
                    self._draw.blobSelect(p[0], p[1], p[2])
                # 3D expand selected blob
                elif self._action['3dblobexpand'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Euclidean expand of selected blob...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.euclideanBlobDilate(p[0], p[1], p[2])
                    wait.close()
                # 3D shrink selected blob
                elif self._action['3dblobshrink'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Euclidean shrink of selected blob...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.euclideanBlobErode(p[0], p[1], p[2])
                    wait.close()
                # 3D Thresholding in selected blob
                elif self._action['3dblobthreshold'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Thresholding...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.thresholdingBlob(p[0], p[1], p[2])
                    wait.close()
                # 3D fill from seed
                elif self._action['3dfill'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Fill from seed voxel...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.seedFill(p[0], p[1], p[2])
                    wait.close()
                # 3D Region growing
                elif self._action['3drgrowing'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Region growing segmentation...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.regionGrowing(p[0], p[1], p[2])
                    wait.close()
                # 3D Region growing in selected blob
                elif self._action['3dblobrgrowing'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Region growing segmentation in selected blob...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.regionGrowingBlob(p[0], p[1], p[2])
                    wait.close()
                # 3D Region confidence
                elif self._action['3drconfidence'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Region confidence connected segmentation...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.regionGrowingConfidence(p[0], p[1], p[2])
                    wait.close()
                # 3D Region confidence in selected blob
                elif self._action['3dblobrconfidence'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Region confidence connected segmentation in selected blob...')
                    wait.open()
                    QApplication.processEvents()
                    self._draw.regionGrowingConfidenceBlob(p[0], p[1], p[2])
                    wait.close()
                # Active contour
                elif self._action['activecontour'].isChecked():
                    wait = DialogWait()
                    wait.setInformationText('Active contour segmentation...')
                    wait.open()
                    QApplication.processEvents()
                    # < Revision 25/03/2025
                    # self._draw.activeContour(p[0], p[1], p[2])
                    # < Revision 16/11/2026
                    # self._draw.activeContourSegmentation(p[0], p[1], p[2])
                    self._draw.activeContourSegmentation(p[0], p[1], p[2], wait)
                    # Revision 16/11/2026 >
                    # Revision 25/03/2025 >
                    wait.close()
                self._roimapper.GetInput().Modified()
                self._renderwindow.Render()
                # < Revision 14/11/2025
                # self.ROIModified.emit(self)
                # no synchronization to speed up 2D brush control
                if self.getBrushFlag() not in (1, 2):
                    self.ROIModified.emit(self)
                # Revision 14/11/2025 >
        else: super()._onLeftPressEvent(obj, evt_name)

    def _onLeftReleaseEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles left mouse release VTK events, finalizing brush strokes.
        Triggers hole filling and adds the operation to the undo stack if enabled.
        Triggers drawing filled rectangle in selection.
        Triggers segment anything in selection.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event.
        """
        if self._brushFlag0 is not None:
            self._brush.SetVisibility(self._brushFlag0 > 0)
            self._brushFlag0 = None
        elif self.hasROI() and self.getROIVisibility():
            # < Revision 26/02/2026
            if self.getDrawRectangleFlag() or self.getDrawThresholdRectangleFlag():
                self.sliceDrawSelection()
                self._selectbox.SetVisibility(False)
                self._renderwindow.Render()
                return
            elif self.getSamFlag():
                self.sliceSam()
                self._selectbox.SetVisibility(False)
                self._renderwindow.Render()
                return
            # Revision 26/02/2026 >
            elif self.getBrushFlag() > 0:
                if self._action['fillholesflag'].isChecked():
                    index = self.getSliceIndex()
                    self._draw.fillHolesSlice(index, self._orient, False)
                    # < Revision 17/11/2026
                    # remove "undo" LIFO stack update after drawing
                    # if self.getUndo(): self._draw.appendSliceToLIFO(index, self._orient)
                    # Revision 17/11/2026 >
                    self._roimapper.GetInput().Modified()
                    self._renderwindow.Render()
                    # noinspection PyUnresolvedReferences
                    self.ROIModified.emit(self)
                # < Revision 17/11/2026
                # remove "undo" LIFO stack update after drawing
                # elif self.getUndo():
                #     if self.get2DBrushFlag():
                #         index = self.getSliceIndex()
                #         self._draw.appendSliceToLIFO(index, self._orient)
                #     else: self._draw.appendVolumeToLIFO()
                # Revision 17/11/2026 >
        super()._onLeftReleaseEvent(obj, evt_name)

    def _onMiddlePressEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles middle mouse press VTK events to temporarily hide the brush.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event.
        """
        if self.getBrushFlag() > 0:
            self._brush.SetVisibility(False)
            self._renderwindow.Render()
        super()._onMiddlePressEvent(obj, evt_name)

    # noinspection unresolved-references
    def _onRightPressEvent(self, obj: vtkObject, evt_name: str) -> None:
        """
        Handles right mouse press VTK events for erasing or showing the context menu.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event.
        """
        interactorstyle = self._window.GetInteractorStyle()
        if self.hasROI() and self.getROIVisibility():
            last = interactorstyle.GetLastPos()
            if self.getBrushFlag() > 0:
                # < Revision 17/11/2026
                # add the current ROI to the "undo" LIFO stack before drawing
                # this statement is removed from the _onLeftReleaseEvent() method
                if self.get2DBrushFlag():
                    index = self.getSliceIndex()
                    self._draw.appendSliceToLIFO(index, self._orient)
                else: self._draw.appendVolumeToLIFO()
                # Revision 17/11/2026 >
                p = list(self._getWorldFromDisplay(last[0], last[1]))
                f = self._renderer.GetActiveCamera().GetFocalPoint()
                d = 2 - self._orient
                p[d] = f[d]
                p = self._getWorldToMatrixCoordinate(p)
                self._draw.erase(p[0], p[1], p[2], self._orient)
                self._roimapper.GetInput().Modified()
                self._renderwindow.Render()
                self.ROIModified.emit(self)
            # < Revision 06/03/2026
            elif self.getDrawRectangleFlag() or self.getDrawThresholdRectangleFlag() or self.getSamFlag():
                pts = self._bbox.GetPoints()
                pts.SetPoint(0, last[0], last[1], 0)
                pts.SetPoint(1, last[0], last[1]-1, 0)
                pts.SetPoint(2, last[0]+1, last[1]-1, 0)
                pts.SetPoint(3, last[0]+1, last[1], 0)
                pts.SetPoint(4, last[0], last[1], 0)
                pts.Modified()
                self._bbox.Modified()
                if self._activeroi is not None:
                    self._selectbox.GetProperty().SetColor(self._rois[self._activeroi].getColor())
                self._selectbox.SetVisibility(True)
                self._renderwindow.Render()
            # Revision 06/03/2026 >
        else:
            self._brush.SetVisibility(False)
            self._renderwindow.Render()
            super()._onRightPressEvent(obj, evt_name)
            self._interactor.RightButtonReleaseEvent()
            self._interactor.KeyReleaseEvent()

    # < Revision 05/03/2026
    # add _onRightReleaseEvent method
    def _onRightReleaseEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles right mouse release VTK events, finalizing brush strokes.
        Triggers erasing in selection.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event.
        """
        if self.hasROI() and self.getROIVisibility():
            if self.getDrawRectangleFlag() or self.getDrawThresholdRectangleFlag():
                self.sliceEraseSelection()
                self._selectbox.SetVisibility(False)
                self._renderwindow.Render()
    # Revision 05/03/2026 >

    def _onKeyReleaseEvent(self, obj: vtkObject, evt_name: str) -> None:
        pass

    def _onKeyPressEvent(self,  obj: vtkObject, evt_name: str) -> None:
        """
        Handles key press VTK events for undo/redo shortcuts.
        Currently, this method calls the superclass's implementation.

        Parameters
        ----------
        obj : vtkObject
            VTK object that triggered the event.
        evt_name : str
            name of the event.
        """
        if self.hasROI():
            k = self._interactor.GetKeySym()
            if self._interactor.GetControlKey():
                if k == 'z': self.undo()
                elif k == 'y': self.redo()
                return
            # < Revision 16/11/2026
            elif self.getActiveContourFlag():
                if self._lastp is not None:
                    if k == 'Home': v = 500
                    elif k == 'End': v = 10000
                    else: v = 0
                    if v != 0:
                        self._draw.setActiveContourNumberOfIterations(v)
                        wait = DialogWait()
                        wait.setInformationText('Active contour segmentation...')
                        wait.addInformationText('{} iterations'.format(self._draw.getActiveContourNumberOfIterations()))
                        wait.open()
                        QApplication.processEvents()
                        self._draw.popUndoLIFO()
                        self._draw.activeContourSegmentation(self._lastp[0],
                                                             self._lastp[1],
                                                             self._lastp[2], wait)
                        wait.close()
                        self._roimapper.GetInput().Modified()
                        self._renderwindow.Render()
                        return
                    self._interactor.SetKeySym('')
            elif self.get2DRegionConfidenceFlag() or self.get2DBlobRegionConfidenceFlag():
                if self._lastp is not None:
                    if k == 'Home': v = 0.5
                    elif k == 'End': v = 5.0
                    else: v = 0.0
                    if v != 0.0:
                        self._draw.setConfidenceConnectedSigma(v)
                        self._draw.popUndoLIFO()
                        index = self.getSliceIndex()
                        if self.get2DRegionConfidenceFlag():
                            self._draw.regionGrowingConfidenceSlice(index,
                                                                    self._orient,
                                                                    self._lastp[0],
                                                                    self._lastp[1],
                                                                    self._lastp[2])
                        else:
                            self._draw.regionGrowingConfidenceBlobSlice(index,
                                                                        self._orient,
                                                                        self._lastp[0],
                                                                        self._lastp[1],
                                                                        self._lastp[2])
                        self._roimapper.GetInput().Modified()
                        self._renderwindow.Render()
                        return
                    self._interactor.SetKeySym('')
            elif self.get3DRegionConfidenceFlag() or self.get3DBlobRegionConfidenceFlag():
                if self._lastp is not None:
                    if k == 'Home': v = 0.5
                    elif k == 'End': v = 5.0
                    else: v = 0.0
                    if v != 0.0:
                        self._draw.setConfidenceConnectedSigma(v)
                        self._draw.popUndoLIFO()
                        if self.get3DRegionConfidenceFlag():
                            self._draw.regionGrowingConfidence(self._lastp[0],
                                                               self._lastp[1],
                                                               self._lastp[2])
                        else:
                            self._draw.regionGrowingConfidenceBlob(self._lastp[0],
                                                                   self._lastp[1],
                                                                   self._lastp[2])
                        self._roimapper.GetInput().Modified()
                        self._renderwindow.Render()
                        return
                    self._interactor.SetKeySym('')
            # Revision 16/11/2026 >
        super()._onKeyPressEvent(obj, evt_name)

    # < Revision 18/11/2026
    # def _onTimer(self) -> None:
    #    """
    #    Timer callback to hide the brush cursor if the mouse leaves the widget area.
    #    To fix a Qt bug, a leaveEvent is not always sent to the widget when the mouse cursor leaves the viewport.
    #    """
    #    p = self.mapFromGlobal(QCursor.pos())
    #    if not self.rect().contains(p):
    #        self._brush.SetVisibility(False)
    #        self._renderwindow.Render()
    #        self._timer.stop()
    # Revision 18/11/2026 >
