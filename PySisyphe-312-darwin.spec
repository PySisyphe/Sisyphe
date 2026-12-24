# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_dynamic_libs
from PyInstaller.utils.hooks import copy_metadata

exclude = ['PyQt6']

certifi_datas, certifi_binaries, certifi_hiddenimports = collect_all('certifi')
truststore_datas, truststore_binaries, truststore_hiddenimports = collect_all('truststore')

datas = [('Sisyphe/doc/*.*', 'Sisyphe/doc'),
         ('Sisyphe/doc/_images/*.*', 'Sisyphe/doc/_images'),
         ('Sisyphe/doc/_sources/*.*', 'Sisyphe/doc/_sources'),
         ('Sisyphe/doc/_sources/API/*.*', 'Sisyphe/doc/_sources/API'),
         ('Sisyphe/doc/_sources/API2/*.*', 'Sisyphe/doc/_sources/API2'),
         ('Sisyphe/doc/_static/*.*', 'Sisyphe/doc/_static'),
         ('Sisyphe/doc/_static/css/*.*', 'Sisyphe/doc/_static/css'),
         ('Sisyphe/doc/_static/css/fonts/*.*', 'Sisyphe/doc/_static/css/fonts'),
         ('Sisyphe/doc/_static/fonts/Lato/*.*', 'Sisyphe/doc/_static/fonts/Lato'),
         ('Sisyphe/doc/_static/fonts/RobotoSlab/*.*', 'Sisyphe/doc/_static/fonts/RobotoSlab'),
         ('Sisyphe/doc/_static/js/*.*', 'Sisyphe/doc/_static/js'),
         ('Sisyphe/doc/API/*.*', 'Sisyphe/doc/API'),
         ('Sisyphe/doc/API2/*.*', 'Sisyphe/doc/API2'),
         ('Sisyphe/gui/baricons/*.*', 'Sisyphe/gui/baricons'),
         ('Sisyphe/gui/darkicons/*.*', 'Sisyphe/gui/darkicons'),
         ('Sisyphe/gui/darkroi/*.*', 'Sisyphe/gui/darkroi'),
         ('Sisyphe/gui/doc/*.*', 'Sisyphe/gui/doc'),
         ('Sisyphe/gui/font/*.*', 'Sisyphe/gui/font'),
         ('Sisyphe/gui/lighticons/*.*', 'Sisyphe/gui/lighticons'),
         ('Sisyphe/gui/lightroi/*.*', 'Sisyphe/gui/lightroi'),
         ('Sisyphe/gui/logos/*.*', 'Sisyphe/gui/logos'),
         ('Sisyphe/gui/lut/*.*', 'Sisyphe/gui/lut'),
         ('Sisyphe/gui/mesh/*.*', 'Sisyphe/gui/mesh'),
         ('Sisyphe/Lib/agunet/doc/*.*', 'Sisyphe/lib/agunet/doc'),
         ('Sisyphe/Lib/agunet/weights/AGUNet/*.*', 'Sisyphe/lib/agunet/weights/AGUNet'),
         ('Sisyphe/Lib/agunet/weights/UNet-FV/*.*', 'Sisyphe/lib/agunet/weights/UNet-FV'),
         ('Sisyphe/lib/db/models/*.*', 'Sisyphe/lib/db/models'),
         ('Sisyphe/Lib/deepfcd/doc/*.*', 'Sisyphe/lib/deepfcd/doc'),
         ('Sisyphe/Lib/deepfcd/weights/*.*', 'Sisyphe/lib/deepfcd/weights'),
         ('Sisyphe/lib/openmap/model/CNet/*.*', 'Sisyphe/lib/openmap/model/CNet'),
         ('Sisyphe/lib/openmap/model/HNet/*.*', 'Sisyphe/lib/openmap/model/HNet'),
         ('Sisyphe/lib/openmap/model/PNet/*.*', 'Sisyphe/lib/openmap/model/PNet'),
         ('Sisyphe/lib/openmap/model/SSNet/*.*', 'Sisyphe/lib/openmap/model/SSNet'),
         ('Sisyphe/lib/openmap/utils/*.pkl', 'Sisyphe/lib/openmap/utils'),
         ('Sisyphe/lib/openmap/level/*.*', 'Sisyphe/lib/openmap/level'),
         ('Sisyphe/lib/openmap/doc/*.*', 'Sisyphe/lib/openmap/doc'),
         ('Sisyphe/Lib/rlk/doc/*.*', 'Sisyphe/lib/rlk/doc'),
         ('Sisyphe/Lib/rlk/weights/*.*', 'Sisyphe/lib/rlk/weights'),
         ('Sisyphe/lib/sam/model/*.*', 'Sisyphe/lib/sam/model'),
         ('Sisyphe/lib/sam/doc/*.*', 'Sisyphe/lib/sam/doc'),
         ('Sisyphe/Lib/shiva/doc/*.*', 'Sisyphe/lib/shiva/doc'),
         ('Sisyphe/Lib/shiva/doc/*.*', 'Sisyphe/lib/shiva/weights'),
         ('Sisyphe/lib/tgvqsm/doc/*.*', 'Sisyphe/lib/tgvqsm/doc'),
         ('Sisyphe/plugins/*.*', 'Sisyphe/plugins'),
         ('Sisyphe/plugins/test/*.*', 'Sisyphe/plugins/test'),
         ('Sisyphe/processing/doc/*.*', 'Sisyphe/processing/doc'),
         ('Sisyphe/settings/*.*', 'Sisyphe/settings'),
         ('Sisyphe/templates/ANTSPYNET/*.*', 'Sisyphe/templates/ANTSPYNET'),
         ('Sisyphe/templates/ATROPOS/*.*', 'Sisyphe/templates/ATROPOS'),
         ('Sisyphe/templates/ICBM152/*.*', 'Sisyphe/templates/ICBM152'),
         ('Sisyphe/templates/ICBM152/BUNDLES HCP/*.*', 'Sisyphe/templates/ICBM152/BUNDLES HCP'),
         ('Sisyphe/templates/ICBM152/BUNDLES HCP/TRACTS/*.*', 'Sisyphe/templates/ICBM152/BUNDLES HCP/TRACTS'),
         ('Sisyphe/templates/ICBM152/DESIKAN/*.*', 'Sisyphe/templates/ICBM152/DESIKAN'),
         ('Sisyphe/templates/ICBM152/DESIKAN/ATLAS/*.*', 'Sisyphe/templates/ICBM152/DESIKAN/ATLAS'),
         ('Sisyphe/templates/ICBM152/DESTRIEUX/*.*', 'Sisyphe/templates/ICBM152/DESTRIEUX'),
         ('Sisyphe/templates/ICBM152//DESTRIEUX/ATLAS/*.*', 'Sisyphe/templates/ICBM152/DESTRIEUX/ATLAS'),
         ('Sisyphe/templates/ICBM152/LABELLING/*.*', 'Sisyphe/templates/ICBM152/LABELLING'),
         ('Sisyphe/templates/ICBM152/PROJECTIONS/*.*', 'Sisyphe/templates/ICBM152/PROJECTIONS'),
         ('Sisyphe/widgets/icons/*.*', 'Sisyphe/widgets/icons'),
         ('.venv/lib/python3.12/site-packages/dipy/data/files/*.*', 'dipy/data/files'),
         ('.venv/lib/python3.12/site-packages/itk/ITKBridgeNumPyPython.py','itk'),
         ('.venv/lib/python3.12/site-packages/itk/ITKCommonPython.py','itk'),
         ('.venv/lib/python3.12/site-packages/itk/ITKPyBasePython.py','itk'),
         ('.venv/lib/python3.12/site-packages/itk/support/__pycache__/build_options.pyc','itk/support'),
         ('.venv/lib/python3.12/site-packages/vtkmodules/.dylibs/*.*','vtkmodules/.dylibs'),
         ('.venv/lib/python3.12/site-packages/matplotlib/backends/web_backend/*.*','matplotlib/backends/web_backend'),
         ('.venv/lib/python3.12/site-packages/matplotlib/backends/web_backend/css/*.*','matplotlib/backends/web_backend/css'),
         ('.venv/lib/python3.12/site-packages/matplotlib/backends/web_backend/js/*.*','matplotlib/backends/web_backend/js')]
datas += certifi_datas
datas += truststore_datas
datas += copy_metadata('antspyx')
datas += copy_metadata('dipy')
datas += copy_metadata('easyocr')
datas += copy_metadata('fpdf2')
datas += copy_metadata('google.genai')
datas += copy_metadata('itk')
datas += copy_metadata('keras')
datas += copy_metadata('matplotlib')
datas += copy_metadata('nibabel')
datas += copy_metadata('nilearn')
datas += copy_metadata('numpy')
datas += copy_metadata('pandas')
datas += copy_metadata('pillow')
datas += copy_metadata('pydicom')
datas += copy_metadata('pymupdf')
datas += copy_metadata('pynetdicom')
datas += copy_metadata('pyqt5')
datas += copy_metadata('pyradiomics-bhklab')
datas += copy_metadata('python-docx')
datas += copy_metadata('QScintilla')
datas += copy_metadata('qtconsole')
datas += copy_metadata('scikit-image')
datas += copy_metadata('scikit-learn')
datas += copy_metadata('scipy')
datas += copy_metadata('SimpleITK')
datas += copy_metadata('tensorflow')
datas += copy_metadata('torch')
datas += copy_metadata('vtk')

binaries = collect_dynamic_libs('itk')
binaries += collect_dynamic_libs('dipy')
binaries += collect_dynamic_libs('vtkmodules')
binaries += collect_dynamic_libs('numpy')
binaries += collect_dynamic_libs('pandas')
binaries += collect_dynamic_libs('torch')
binaries += collect_dynamic_libs('sklearn')
binaries += collect_dynamic_libs('scipy')
binaries += collect_dynamic_libs('PyQt5')
binaries += collect_dynamic_libs('tensorflow')
binaries += certifi_binaries
binaries += truststore_binaries

hidden = collect_submodules('Sisyphe')
hidden += collect_submodules('ants')
hidden += collect_submodules('antspynet')
hidden += collect_submodules('dipy')
hidden += collect_submodules('itk')
hidden += collect_submodules('openpyxl')
hidden += collect_submodules('matplotlib')
hidden += collect_submodules('matplotlib_inline')
hidden += collect_submodules('ipkernel')
hidden += collect_submodules('IPython')
hidden += collect_submodules('jupyter_client')
hidden += collect_submodules('jupyter_core')
hidden += collect_submodules('nibabel')
hidden += collect_submodules('nilearn')
hidden += collect_submodules('PyQt5')
hidden += collect_submodules('PyQtWebEngine')
hidden += collect_submodules('qtconsole')
hidden += collect_submodules('numpy')
hidden += collect_submodules('pandas')
hidden += collect_submodules('pydicom')
hidden += collect_submodules('pynetdicom')
hidden += collect_submodules('radiomics')
hidden += collect_submodules('SimpleITK')
hidden += collect_submodules('scipy')
hidden += collect_submodules('skimage')
hidden += collect_submodules('sklearn')
hidden += collect_submodules('darkdetect')
hidden += collect_submodules('qdarktheme')
hidden += collect_submodules('pywinstyles')
hidden += collect_submodules('docx')
hidden += collect_submodules('fpdf')
hidden += collect_submodules('Crypto')
hidden += collect_submodules('GPUtil')
hidden += collect_submodules('vtkmodules')
hidden += collect_submodules('easyocr')
hidden += collect_submodules('pymupdf')
hidden += collect_submodules('google')
hidden += collect_submodules('torch')
hidden += collect_submodules('torchgen')
hidden += collect_submodules('torchvision')
hidden += certifi_hiddenimports
hidden += truststore_hiddenimports

a = Analysis(
    ['Sisyphe/PySisyphe.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={'matplotlib': {'backends': 'all'},},
    runtime_hooks=[],
    excludes=exclude,
    noarchive=True,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PySisyphe',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=True,
    target_arch='x86_64',
    codesign_identity=None,
    entitlements_file=None,
    icon=['pysisyphe.icns'],
    # hide_console='hide-early',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='PySisyphe',
)


