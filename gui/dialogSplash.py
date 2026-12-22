"""
External packages/modules
-------------------------

    - darkdetect, OS dark Mode detection, https://github.com/albertosottile/darkdetect
    - psutil, Process and system utilities, https://github.com/giampaolo/psutil
    - PyQt5, Qt GUI, https://www.riverbankcomputing.com/software/pyqt/
"""

from __future__ import annotations
from typing import TYPE_CHECKING

import sys

from os import environ
from os.path import join
from os.path import dirname
from os.path import abspath

import platform

from psutil import cpu_freq
from psutil import cpu_count
from psutil import virtual_memory
from psutil import disk_partitions
from psutil import disk_usage

from importlib.metadata import version as pkg_version

# < Revision 19/12/2026
# import itk
# import vtk
# from numpy.version import version as vnumpy
# from matplotlib import __version__ as vmplt
# from pydicom import __version__ as vpdcm
# from pynetdicom import __version__ as vpndcm
# from SimpleITK import __version__ as vsitk
# from ants import __version__ as vants
# from dipy import __version__ as vdipy
# from radiomics import __version__ as vradiomics
# from pandas import __version__ as vpandas
# from skimage import __version__ as vski
# from scipy import __version__ as vscipy
# from nibabel._version import __version__ as vnb
# from nilearn import __version__ as vnl
# from docx import __version__ as vdocx
# from fpdf import __version__ as vpdf
# from qtconsole import __version__ as vcons
# Revision 19/12/2026

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QDialog
from PyQt5.QtWidgets import QLabel
from PyQt5.QtWidgets import QPushButton
from PyQt5.QtWidgets import QProgressBar
from PyQt5.QtWidgets import QVBoxLayout
from PyQt5.QtWidgets import QHBoxLayout
from PyQt5.QtWidgets import QApplication

from Sisyphe.version import getBuildDateAsStr
from Sisyphe.version import __version__ as versionSisyphe

if TYPE_CHECKING:
    from PyQt5.QtWidgets import QWidget

__all__ = ['DialogSplash']

"""
Function
~~~~~~~~

- detectPythonRuntimeEnvironment

Class hierarchy
~~~~~~~~~~~~~~~
    
- QDialog -> DialogSplash
"""

# < Revision 24/11/2026
# add detectPythonRuntimeEnvironment function
def detectPythonRuntimeEnvironment() -> str:
    """
    Detect the Python runtime environment.

    Returns
    -------
    str
    """
    import sysconfig
    from pathlib import Path
    path = sysconfig.get_config_var('prefix') or ''
    if path == '': path = sysconfig.get_config_var('BINDIR')
    p = Path(path).parts
    if len(p) > 1: path = p[-2]
    if hasattr(sys, '_MEIPASS'): r = 'frozen standalone execution'
    elif path == 'PySisyphe': r = 'portable standalone execution'
    elif 'PYCHARM_HOSTED' in environ or 'JETBRAINS_IDE' in environ: r = 'PyCharm IDE execution'
    elif 'SPYDER_ARGS' in environ or 'JPY_PARENT_PID' in environ: r = 'Spyder IDE execution'
    elif 'VSCODE_PID' in environ or environ.get('TERM_PROGRAM'): r = 'Visual Studio Code IDE execution'
    elif sys.prefix != sys.base_prefix or hasattr(sys, 'real_prefix'): r = 'Virtual environment execution'
    else: r = 'Standard system execution'
    return r
# Revision 24/11/2026 >


class DialogSplash(QDialog):
    """
    DialogSplash

    Description
    ~~~~~~~~~~~

    Splash screen displayed before main window.

    Inheritance
    ~~~~~~~~~~~

    QDialog -> DialogSplash

    Last revision: 21/12/2026
    """

    # < Revision 21/12/2026
    _versions = {'antspyx': '0.5.4',
                 'antspynet': '0.2.9',
                 'dipy': '1.12.0',
                 'easyocr': '1.7.2',
                 'fpdf2': '2.8.2',
                 'google.genai': '1.55.0',
                 'itk': '5.4.5',
                 'keras': '3.13.1',
                 'matplotlib': '3.10.8',
                 'nibabel': '5.3.2',
                 'nilearn': '0.11.1',
                 'numpy': '1.26.4',
                 'pandas': '2.2.3',
                 'pillow': '12.1.0',
                 'pydicom': '3.0.1',
                 'pymupdf': '1.26.7',
                 'pynetdicom': '3.0.3',
                 'pyqt5': '5.15.11',
                 'pyradiomics-bhklab': '3.1.4',
                 'python-docx': '1.1.2',
                 'QScintilla': '2.14.1',
                 'qtconsole': '5.6.1',
                 'scikit-image': '0.26.0',
                 'scikit-learn': '1.8.0',
                 'scipy': '1.15.2',
                 'SimpleITK': '2.4.1',
                 'tensorflow': '2.17.0',
                 'torch': '2.10.0',
                 'vtk': '9.5.2'}
    # Revision 21/12/2026 >

    # Class method

    @classmethod
    def getModuleClassDirectory(cls) -> str:
        import Sisyphe.gui
        return dirname(abspath(Sisyphe.gui.__file__))

    # < Revision 19/12/2026
    # add _getPackageVersion method
    @classmethod
    def _getPackageVersion(cls, pkgname: str) -> str:
        """
        Get the version of a package without importing them.

        Parameters
        ----------
        pkgname
            package name

        Returns
        -------
        str
            package version
        """
        try: return pkg_version(pkgname)
        except:
            # < Revision 21/12/2026
            #  return 'NA'
            if pkgname in cls._versions: return cls._versions[pkgname]
            else: return 'NA'
            # Revision 21/12/2026 >
    # Revision 19/12/2026 >

    # Special method

    # noinspection unresolved-references
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._first = True

        # Init QLayout

        self._layout = QVBoxLayout()
        self._layout.setContentsMargins(20, 20, 20, 20)
        self._layout.setSpacing(10)

        # Window

        if sys.platform == 'win32':
            self.setWindowFlags(Qt.CustomizeWindowHint | Qt.WindowStaysOnTopHint)
            self.setLayout(self._layout)
        elif sys.platform == 'darwin':
            # < Revision 16/10/2026
            # self.setWindowFlags(Qt.CustomizeWindowHint | Qt.WindowStaysOnTopHint)
            # self.setLayout(self._layout)
            self.setWindowFlags(Qt.CustomizeWindowHint | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
            self.setAttribute(Qt.WA_TranslucentBackground)
            from PyQt5.QtWidgets import QFrame
            self._frame = QFrame()
            self._frame.setObjectName('WaitFrame')
            self._slayout = QVBoxLayout()
            self._slayout.setContentsMargins(0, 0, 0, 0)
            self._slayout.addWidget(self._frame)
            bacolor = self.palette().window().color()
            bocolor = self.palette().button().color()
            self.setStyleSheet(
                f"QFrame#WaitFrame {{"
                f"  background-color: {bacolor.name()};"
                f"  border: 1px solid {bocolor.name()};"
                f"  border-radius: 10px;"
                f"}}")
            self._layout = QVBoxLayout()
            self._frame.setLayout(self._layout)
            self.setLayout(self._slayout)
            # Revision 16/10/2026 >
        elif sys.platform == 'linux':
            self.setWindowFlags(Qt.CustomizeWindowHint | Qt.WindowStaysOnTopHint | Qt.X11BypassWindowManagerHint)
            self.setAttribute(Qt.WA_TranslucentBackground)
            from PyQt5.QtWidgets import QFrame
            self._frame = QFrame()
            self._frame.setObjectName('WaitFrame')
            self._slayout = QVBoxLayout()
            self._slayout.setContentsMargins(0, 0, 0, 0)
            self._slayout.addWidget(self._frame)
            import qdarktheme
            palette = qdarktheme.load_palette('auto')
            bacolor = palette.base().color()
            bocolor = palette.mid().color()
            self.setStyleSheet(
                f"QFrame#WaitFrame {{"
                f"  background-color: {bacolor.name()};"
                f"  border: 1px solid {bocolor.name()};"
                f"  border-radius: 10px;"
                f"}}")
            self._layout = QVBoxLayout()
            self._frame.setLayout(self._layout)
            self.setLayout(self._slayout)

        # Init QWidgets
        """
        How to get version ?
        
        OS              platform.uname().system
        OS version      platform.uname().release
        CPU type        platform.uname().machine
        CPU core        os.cpu_count()
        Mac OS
            Username    os.environ['USER'] or os.environ['LOGNAME']
            Home        os.environ['HOME']
        Windows
            Username    os.environ['USERNAME']    
            Home        os.environ['USERPROFILE']
        Physical cores  psutil.cpu_count(False)
        Logical cores   psutil.cpu_count(True)
        Frequency       psutil.cpu_freq().max, psutil.cpu_freq().min, psutil.cpu_freq().current
        Memory          psutil.virtual_memory().total, 
                        psutil.virtual_memory().available,
                        psutil.virtual_memory().used,
                        psutil.virtual_memory().percent
        """
        vpython = '{}.{}.{}'.format(sys.version_info.major, sys.version_info.minor, sys.version_info.micro)
        # < Revision 19/12/2026
        # get the versions of packages without importing them
        vants = self._getPackageVersion('antspyx')
        vants2 = self._getPackageVersion('antspynet')
        vdipy = self._getPackageVersion('dipy')
        veasyocr = self._getPackageVersion('easyocr')
        vpdf = self._getPackageVersion('fpdf2')
        vgenai = self._getPackageVersion('google.genai')
        vitk = self._getPackageVersion('itk')
        vkeras = self._getPackageVersion('keras')
        vmplt = self._getPackageVersion('matplotlib')
        vnb = self._getPackageVersion('nibabel')
        vnl = self._getPackageVersion('nilearn')
        vnumpy = self._getPackageVersion('numpy')
        vpandas = self._getPackageVersion('pandas')
        vpillow = self._getPackageVersion('pillow')
        vpdcm = self._getPackageVersion('pydicom')
        vpymupdf = self._getPackageVersion('pymupdf')
        vpndcm = self._getPackageVersion('pynetdicom')
        vqt = self._getPackageVersion('pyqt5')
        vradiomics = self._getPackageVersion('pyradiomics-bhklab')
        vdocx = self._getPackageVersion('python-docx')
        vsci = self._getPackageVersion('QScintilla')
        vcons = self._getPackageVersion('qtconsole')
        vski = self._getPackageVersion('scikit-image')
        vskl = self._getPackageVersion('scikit-learn')
        vscipy = self._getPackageVersion('scipy')
        vsitk = self._getPackageVersion('SimpleITK')
        vtensor = self._getPackageVersion('tensorflow')
        vtorch = self._getPackageVersion('torch')
        vvtk = self._getPackageVersion('vtk')
        # vitk = itk.Version.GetITKVersion()
        # vvtk = vtk.vtkVersion.GetVTKVersion()
        # Revision 19/12/2026 >

        icndir = 'logos'

        self._pixmap = QLabel(parent=self)
        self._pixmap.setPixmap(QPixmap(join(self.getModuleClassDirectory(), icndir, 'Logo Original.png')))
        self._pixmap.setScaledContents(True)
        self._pixmap.setFixedSize(1000, 320)
        self._info = QLabel()
        self._info.setFixedWidth(1000)
        self._info.setWordWrap(True)
        self._info.setText('PySisyphe {} ({}), developed by J.-A. Lotterie, contact: pysisyphe@gmail.com\n\n'
                           'Python {}, ANTs {}, ANTspynet {} ,DIPY {}, easyOCR {}, fpdf {}, ITK {}, Keras {}, Matplotlib {}, '
                           'NiBabel {}, Nilearn {}, NumPy {}, pandas {}, Pillow {}, pydicom {}, PyMuPDF {}, '
                           'pynetdicom {}, PyQt5 {}, pyradiomics {}, PyTorch {}, python-docx {}, python-genai {}, '
                           'QScinitlla {}, qtconsole {}, scikit-image {}, scikit-learn {}, SciPy {}, SimpleITK {}, '
                           'TensorFlow {}, VTK {}'.format(versionSisyphe, getBuildDateAsStr(),
                                                          vpython, vants, vants2, vdipy, veasyocr, vpdf, vitk, vkeras,
                                                          vmplt, vnb, vnl, vnumpy, vpandas, vpillow, vpdcm,
                                                          vpymupdf, vpndcm, vqt, vradiomics, vtorch, vdocx, vgenai,
                                                          vsci, vcons, vski, vskl, vscipy, vsitk, vtensor, vvtk))
        self._message = QLabel(parent=self)
        self._message.setAlignment(Qt.AlignCenter)
        self._message.setFixedWidth(1000)
        self._message.setText('Starting PySisyphe...')
        self._progress = QProgressBar(parent=self)
        self._progress.setMinimum(0)
        self._progress.setMaximum(10)
        self._progress.setValue(0)
        self._progress.setAlignment(Qt.AlignCenter)
        self._exit = QPushButton('Close', parent=self)
        self._exit.setFixedWidth(100)
        self._exit.setAutoDefault(True)
        self._exit.setDefault(True)
        self._exit.clicked.connect(self._close)

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._pixmap)
        self._layout.addLayout(layout)

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignCenter)

        dpi = QApplication.primaryScreen().logicalDotsPerInch()
        if dpi > 100: size = int(32 * dpi / 800) * 8
        else: size = 32

        # ANTs
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoANTs.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r), size)
        label.setToolTip('ANTs {}'.format(vants))
        layout.addWidget(label)
        # DIPY
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoDipy.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r * 0.6), int(size * 0.6))
        label.setToolTip('Dipy {}'.format(vdipy))
        layout.addWidget(label)
        # ITK
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoITK.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r), size)
        label.setToolTip('ITK {}'.format(vitk))
        layout.addWidget(label)
        # Matplotlib
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoMatplotlib.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r), size)
        label.setToolTip('Matplotlib {}'.format(vmplt))
        layout.addWidget(label)
        # NumPy
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoNumpy.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r * 1.5), int(size * 1.5))
        label.setToolTip('Numpy {}'.format(vnumpy))
        layout.addWidget(label)
        # pandas
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoPandas.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r * 1.5), int(size * 1.5))
        label.setToolTip('Pandas {}'.format(vpandas))
        layout.addWidget(label)
        # Pillow
        label = QLabel(parent=self)
        try:
            pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoPillow.png'))
            r = pixmap.width() / pixmap.height()
            label.setPixmap(pixmap)
            label.setScaledContents(True)
            label.setFixedSize(int(size * r * 1.5), int(size * 1.5))
            label.setToolTip('Pillow {}'.format(vpandas))
            layout.addWidget(label)
        except: pass
        # Pydicom
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoPydicom.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r), size)
        label.setToolTip('Pydicom {}'.format(vpdcm))
        layout.addWidget(label)
        # Qt
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoQt.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r * 1.5), int(size * 1.5))
        label.setToolTip('Qt {}'.format(vqt))
        layout.addWidget(label)
        # SciPy
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'Logoscipy.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r), size)
        label.setToolTip('SciPy {}'.format(vski))
        layout.addWidget(label)
        # SimpleITK
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoSimpleITK.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r), size)
        label.setToolTip('SimpleITK {}'.format(vsitk))
        layout.addWidget(label)
        # scikit-image
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'Logoskimage.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r), size)
        label.setToolTip('Scikit-image {}'.format(vscipy))
        layout.addWidget(label)
        # VTK
        label = QLabel(parent=self)
        pixmap = QPixmap(join(self.getModuleClassDirectory(), icndir, 'LogoVTK.png'))
        r = pixmap.width() / pixmap.height()
        label.setPixmap(pixmap)
        label.setScaledContents(True)
        label.setFixedSize(int(size * r), size)
        label.setToolTip('VTK {}'.format(vvtk))
        layout.addWidget(label)

        self._layout.addLayout(layout)

        layout = QHBoxLayout()
        layout.setContentsMargins(40, 0, 40, 0)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignLeft)
        layout.addWidget(self._info)
        self._layout.addLayout(layout)

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._message)
        self._layout.addLayout(layout)

        layout = QHBoxLayout()
        layout.setContentsMargins(60, 0, 60, 10)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._progress)
        self._layout.addLayout(layout)

        layout = QHBoxLayout()
        if sys.platform == 'darwin':
            layout.setContentsMargins(0, 0, 0, 0)
        else:
            layout.setContentsMargins(10, 10, 10, 10)
        layout.addStretch()
        layout.addWidget(self._exit)
        self._layout.addLayout(layout)

        self.setWindowModality(Qt.WindowModal)

    # Private method

    def _close(self) -> None:
        self.accept()

    # Public methods

    # < Revision 21/12/2026
    # add updateGeometry method
    # noinspection unresolved-references
    def updateGeometry(self) -> None:
        self._info.updateGeometry()
        if hasattr(self, '_frame'):
            self._frame.layout().invalidate()
            self._frame.layout().activate()
            self._frame.adjustSize()
        self.layout().invalidate()
        self.layout().activate()
        self.ensurePolished()
        self.adjustSize()
        self.resize(self.sizeHint())
        geometry = self.screen().availableGeometry()
        x = geometry.x() + (geometry.width() - self.width()) // 2
        y = geometry.y() + (geometry.height() - self.height()) // 2
        self.move(x, y)
        QApplication.processEvents()
    # Revision 21/12/2026 >

    # < Revision 20/12/2026
    # noinspection unresolved-references
    def showHardwareInfo(self) -> None:
        # noinspection pep8-naming
        import GPUtil as gpu
        system = sys.platform[:3]
        if system == 'dar':
            vuser = environ['USER']
            vhome = environ['HOME']
            vsysname = 'Mac OS'
            vrelease = platform.mac_ver()[0]
            vmachine = platform.uname().machine
        elif system == 'win':
            vuser = environ['USERNAME']
            vhome = environ['USERPROFILE']
            vsysname = 'Windows'
            vrelease = platform.uname().version
            vmachine = platform.uname().machine
        # < Revision 21/12/2026
        elif system == 'lin':
            vuser = environ['USER']
            vhome = environ['HOME']
            vsysname = platform.uname().system
            vrelease = platform.uname().release
            vmachine = platform.uname().machine
        # Revision 21/12/2026 >
        else:
            vuser = ''
            vhome = ''
            vsysname = ''
            vrelease = ''
            vmachine = ''
        screen = QApplication.primaryScreen()
        diskpart = disk_partitions()
        diskusage = disk_usage('/')
        if sys.platform == 'darwin': diskfree = diskusage[3]
        else: diskfree = 100 - diskusage[3]
        if sys.platform == 'darwin' and sys.version_info.minor > 10:
            from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
        else: from Sisyphe.widgets.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
        inter = QVTKRenderWindowInteractor(self)
        inter.Initialize()
        renderer = inter.GetRenderWindow()
        renderer.SetOffScreenRendering(1)
        backend = renderer.GetRenderingBackend()
        context = renderer.ReportCapabilities()
        context = context.split('\n')
        glrenderer = context[1].replace(' string', '')
        glversion = context[2].replace(' string', '')
        if context[0] == 'no device context':
            backend += ', no hardware acceleration'
        else:
            try: backend += ', hardware acceleration\n{}\n{}'.format(glversion, glrenderer)
            except: pass
        eenv = detectPythonRuntimeEnvironment()
        inter.hide()
        gpus = gpu.getGPUs()
        if len(gpus) > 0:
            gpus = gpus[0]
            backend += '\nGPU: {} {} GBytes'.format(gpus.name, int(gpus.memoryTotal // 1024))
        info = self._info.text()
        info += ('\n\nUser: {}, Home path: {}\n'
                 'Platform: {}, version {}, {}\n'
                 'VTK Renderer backend {}\n'
                 'CPU {} {:.1f} GHz, {} cores {} threads\n'
                 'Memory {:.1f} GB\n'
                 'Screen size {}x{}, scaling factor {:.1f}, {:.1f} DPI\n'
                 'Primary disk {}, {} file system, {:.1f} '
                 'GBytes, {:.1f}% free'.format(vuser, vhome, vsysname,
                                               vrelease, eenv, backend, vmachine,
                                               cpu_freq().max / 1000, cpu_count(False),
                                               cpu_count(True),
                                               virtual_memory().total / (1024*1024),
                                               screen.size().width(),
                                               screen.size().height(),
                                               screen.devicePixelRatio(),
                                               screen.logicalDotsPerInch(),
                                               diskpart[0][0], diskpart[0][2],
                                               diskusage[0] / (1024 ** 3),
                                               diskfree))
        self._info.setText(info)
        self.updateGeometry()
    # Revision 20/12/2026 >

    def setButtonVisibility(self, v: bool) -> None:
        if isinstance(v, bool):
            self._exit.setVisible(v)
            QApplication.processEvents()
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def buttonVisibilityOn(self) -> None:
        self.setButtonVisibility(True)

    def buttonVisibilityOff(self) -> None:
        self.setButtonVisibility(False)

    def getButtonVisibility(self) -> None:
        return self._exit.isVisible()

    def setProgressBarVisibility(self, v: bool) -> None:
        if isinstance(v, bool):
            self._message.setVisible(v)
            self._progress.setVisible(v)
            QApplication.processEvents()
        else: raise TypeError('parameter type {} is not bool.'.format(type(v)))

    def progressBarVisibilityOn(self) -> None:
        self._message.setVisible(True)
        self.setProgressBarVisibility(True)

    def progressBarVisibilityOff(self) -> None:
        self._message.setVisible(False)
        self.setProgressBarVisibility(False)

    def getProgressBarVisibility(self) -> None:
        return self._progress.isVisible()

    def setMessage(self, msg: str) -> None:
        self.activateWindow()
        self._message.setText(msg)
        QApplication.processEvents()

    def getProgressBar(self) -> QProgressBar:
        return self._progress
