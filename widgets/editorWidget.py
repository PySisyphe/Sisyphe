"""
External packages/modules
-------------------------

    - Jedi, static analysis tool, https://github.com/davidhalter/jedi
    - PyQt5, Qt GUI, https://www.riverbankcomputing.com/software/pyqt/
"""

from __future__ import annotations
from typing import TYPE_CHECKING
import os
from os import mkdir
from os.path import join
from os.path import exists
from os.path import abspath
from os.path import basename
from os.path import dirname

import sys
import bdb
import time
import ctypes

import darkdetect

import jedi

from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch
from IPython.core.interactiveshell import InteractiveShell

from PyQt5.QtCore import Qt
from PyQt5.QtCore import QPoint
from PyQt5.QtCore import QTimer
from PyQt5.QtCore import QEventLoop
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtGui import QFont
from PyQt5.QtGui import QPainter
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QWidget
from PyQt5.QtWidgets import QToolTip
from PyQt5.QtWidgets import QFileDialog
from PyQt5.QtWidgets import QMessageBox
from PyQt5.QtWidgets import QHBoxLayout
from PyQt5.QtWidgets import QVBoxLayout
from PyQt5.QtWidgets import QAction
from PyQt5.QtWidgets import QLabel
from PyQt5.QtWidgets import QMenu
from PyQt5.QtWidgets import QPushButton
from PyQt5.QtWidgets import QApplication
from PyQt5.Qsci import QsciScintilla
from PyQt5.Qsci import QsciLexerPython

from Sisyphe.core.sisypheSettings import getUserPath
from Sisyphe.widgets.basicWidgets import messageBox
from Sisyphe.widgets.consoleWidget import ConsoleWidget

if TYPE_CHECKING:
    from PyQt5.QtGui import QKeyEvent
    from PyQt5.QtGui import QContextMenuEvent
    from Sisyphe.gui.windowSisyphe import WindowSisyphe

__all__ = ['JediPythonEditor',
           'PythonEditorWidget']

"""
Class hierarchy
~~~~~~~~~~~~~~~

    - ExecutionMonitor
    - Bdb -> ConsoleDebugger
    - QsciScintilla -> JediPythonEditor
    - QWidget -> PythonEditorWidget
"""

class ConsoleStream:
    """
    Description
    ~~~~~~~~~~~

    Redirects stdout/stderr to the embedded QtConsole.

    Creation: 14/12/2026
    """

    def __init__(self, console):
        self._console = console

    # noinspection protected-member
    def write(self, text):
        if text:
            self._console._append_plain_text(text, before_prompt=True)
        return len(text)

    def flush(self):
        pass

    # noinspection method-may-be-static
    def isatty(self):
        return False

    @property
    def encoding(self):
        return 'utf-8'


class ExecutionMonitor:
    """
    Description
    ~~~~~~~~~~~

    Monitors Python execution to allow for interruptions (KeyboardInterrupt) and keep the PyQt5 interface responsive
    during long loops.

    Creation: 14/12/2026
    """

    def __init__(self) -> None:
        self._abortrequested = False
        self._lastui = time.monotonic()

    def requestAbort(self) -> None:
        self._abortrequested = True

    # noinspection unused-parameter
    def traceCallback(self, frame, event, arg):
        if self._abortrequested:
            raise KeyboardInterrupt('Execution interrupted by the user.')
        now = time.monotonic()
        if now - self._lastui > 0.05:
            self._lastui = now
        QApplication.processEvents()
        return self.traceCallback


class ConsoleDebugger(bdb.Bdb):
    """
    Description
    ~~~~~~~~~~~

    A non-blocking step-by-step debugger built into PyQt5 and ConsoleWidget.

    Inheritance
    ~~~~~~~~~~~

    Bdb -> ConsoleDebugger

    Creation: 13/12/2026
    Last revision: 14/12/2026
    """

    def __init__(self,
               editor: JediPythonEditor,
               console: ConsoleWidget) -> None:
        super().__init__()
        self.editor = editor
        self.console = console
        self._loop = None
        self._stopped: bool = False
        # < Revision 14/12/2026
        self._paused: bool = False
        # Revision 14/12/2026 >
        self.current_frame = None
        self._lastui = time.monotonic()

    # Private methods

    # noinspection protected-member
    def _syncFrameLocalsToShell(self, frame) -> None:
        ns = self.console._console.kernel_manager.kernel.shell.user_ns
        ns.update(frame.f_locals)

    # noinspection protected-member
    def _syncShellToFrameLocals(self, frame) -> None:
        ns = self.console._console.kernel_manager.kernel.shell.user_ns
        local_names = (set(frame.f_code.co_varnames) |
                       set(frame.f_code.co_cellvars) |
                       set(frame.f_code.co_freevars))
        frame_locals = frame.f_locals
        for name in local_names:
            if name in ns:
                frame_locals[name] = ns[name]
        ctypes.pythonapi.PyFrame_LocalsToFast(ctypes.py_object(frame),
                                              ctypes.c_int(0))

    # Public methods

    def isPaused(self) -> bool:
        return self._paused

    # noinspection protected-member,unresolved-references
    def user_line(self, frame) -> None:
        if self._stopped:
            raise KeyboardInterrupt('Debugging interrupted by the user.')
        now = time.monotonic()
        if now - self._lastui > 0.05:
            self._lastui = now
            QApplication.processEvents()
        if self.canonic(frame.f_code.co_filename) != self.canonic(self.editor._virtual_file_path):
            return
        line_no = frame.f_lineno
        if self.break_here(frame) or self.stop_here(frame):
            self.current_frame = frame
            self.editor._setCurrentDebugLine(line_no - 1)
            self._syncFrameLocalsToShell(frame)
            self.console.update()
            self.console._console._append_plain_text( f'[Debug] Pause at line {line_no}\n', before_prompt=True)
            self._paused = True
            self.editor.debugStateChanged.emit(True)
            self.editor.statusChanged.emit(f'Pause at line {line_no}', "#e67e22")
            self._loop = QEventLoop()
            self._loop.exec_()
            self._syncShellToFrameLocals(frame)
            # < Revision 15/12/2026
            # self._paused = True
            self._paused = False
            # Revision 15/12/2026 >
            self.current_frame = None
            self.editor.debugStateChanged.emit(False)
            self.editor._clearCurrentDebugLine()
        if self._stopped:
            raise KeyboardInterrupt('Debugging interrupted by the user.')

    # noinspection protected-member, unresolved-references
    def resumeContinue(self) -> None:
        self.editor.statusChanged.emit('Running...', "#2980b9")
        self.set_continue()
        if self._loop and self._loop.isRunning():
            self._loop.quit()

    # noinspection protected-member, unresolved-references
    def resumeStep(self) -> None:
        self.editor.statusChanged.emit('Step by step...', "#2980b9")
        # < Revision 15/12/2026
        # self.set_next(sys._getframe())
        if self.current_frame is not None:
            self.set_next(self.current_frame)
        else: self.set_step()
        # Revision 15/12/2026 >
        if self._loop and self._loop.isRunning():
          self._loop.quit()

    def stopDebugging(self) -> None:
        self._stopped = True
        self.set_quit()
        if self._loop and self._loop.isRunning():
            self._loop.quit()


class JediPythonEditor(QsciScintilla):
    """
    Description
    ~~~~~~~~~~~

    Python editor widget.

    Available features:

    - autocompletion context menu
    - function definition tooltip
    - docstring toolpip
    - step-by-step debugger
    - running Python scripts in ConsoleWidget

    Inheritance
    ~~~~~~~~~~~

    QWidget -> ... -> QsciScintilla -> JediPythonEditor

    Creation: 13/12/2026
    Last revision: 14/12/2026
    """

    # Custom Qt signals

    fileChanged = pyqtSignal(str)
    debugStateChanged = pyqtSignal(bool)
    runningStateChanged = pyqtSignal(bool)
    statusChanged = pyqtSignal(str, str)

    # Class methods

    @classmethod
    def isDarkMode(cls) -> bool:
        return darkdetect.isDark()

    @classmethod
    def isLightMode(cls) -> bool:
        return darkdetect.isLight()

    @classmethod
    def getDefaultPath(cls) -> str:
        path = abspath(join(getUserPath(), '.PySisyphe', 'scripts'))
        if not exists(path): mkdir(path)
        return path

    # Special method

    # noinspection unresolved-references
    def __init__(self,
                 project_path: str = '.',
                 file_path: str = 'untitled.py',
                 console: ConsoleWidget | None = None) -> None:
        """
        PythonEditorWidget instance constructor.

        Parameters
        ----------
        project_path : str
            path of the current script
        file_path : str
            file name of the current script
        console : ConsoleWidget | None (optional)
            console in which to run the current script
        """
        super().__init__()

        self.setUtf8(True)
        self.setEolMode(QsciScintilla.EolMode.EolUnix)

        default_font = QFont('Consolas', 11)
        self.setFont(default_font)

        lexer = QsciLexerPython(self)
        lexer.setDefaultFont(default_font)
        self.setLexer(lexer)
        self.setAutoCompletionSource(QsciScintilla.AcsNone)
        self.userListActivated.connect(self._insertCompletion)
        # < Revision 16/12/2026
        self.setTabWidth(4)
        # Revision 16/12/2026 >
        self._initStyle()

        if project_path == '.': project_path = self.getDefaultPath()
        self._project = jedi.Project(path=os.path.abspath(project_path))
        self._virtual_file_path = abspath(join(project_path, file_path))
        self._current_file = self._virtual_file_path
        QTimer.singleShot(100, self._warmupJediCache)

        self._icon_map = self._initTypeIcons()

        self.setMouseTracking(True)
        self.SendScintilla(self.SCI_SETMOUSEDWELLTIME, 400)
        self.SCN_DWELLSTART.connect(self._showDocstringToolTip)
        self.SCN_DWELLEND.connect(self._hideDocstringToolTip)

        self._completion_timer = QTimer()
        self._completion_timer.setSingleShot(True)
        self._completion_timer.timeout.connect(self._triggerCompletion)

        self._calltip_timer = QTimer()
        self._calltip_timer.setSingleShot(True)
        self._calltip_timer.timeout.connect(self._triggerCalltip)

        self._action = dict()
        self._action['open'] = QAction('Open...', self)
        self._action['save'] = QAction('Save...', self)
        self._action['close'] = QAction('Close', self)
        self._action['run'] = QAction('Run', self)
        self._action['debug'] = QAction('Debug', self)
        self._action['line'] = QAction('Line-by-line', self)
        self._action['resume'] = QAction('Step-by-step', self)
        self._action['stop'] = QAction('Stop', self)
        self._action['console'] = QAction('Show/Hide console', self)
        self._action['console'].setCheckable(True)
        self._action['console'].setChecked(True)
        self._action['open'].triggered.connect(self.openFile)
        self._action['save'].triggered.connect(self.saveFile)
        self._action['close'].triggered.connect(self.closeFile)
        self._action['run'].triggered.connect(self.run)
        self._action['debug'].triggered.connect(self.debug)
        self._action['line'].triggered.connect(self.line)
        self._action['resume'].triggered.connect(lambda: self._debugger and self._debugger.resumeContinue())
        self._action['stop'].triggered.connect(lambda: self._debugger and self._debugger.stopDebugging())
        self._action['console'].triggered.connect(self.setConsoleVisibility)

        self._popup = self.createStandardContextMenu()
        self._popup.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        self._popup.setWindowFlag(Qt.FramelessWindowHint, True)
        self._popup.setAttribute(Qt.WA_TranslucentBackground, True)
        self._popup.addSeparator()
        self._popup.addAction(self._action['open'])
        self._popup.addAction(self._action['save'])
        self._popup.addAction(self._action['close'])
        self._popup.addSeparator()
        self._popup.addAction(self._action['run'])
        self._popup.addAction(self._action['debug'])
        self._popup.addAction(self._action['line'])
        self._popup.addAction(self._action['resume'])
        self._popup.addAction(self._action['stop'])
        self._popup.addSeparator()
        self._popup.addAction(self._action['console'])

        self._user_list_id = 1
        self._breakpoint_marker = 8
        self._debug_arrow_marker = 9
        self._debug_line_marker = 10
        self._initMargins()
        self._console_widget = console
        self._debugger = None
        self._exec_monitor = None

    # Private methods

    # noinspection unresolved-references
    def _emitFileStatus(self) -> None:
        name = basename(self._current_file) if self._current_file else 'untitled.py'
        # < Revision 16/12/2026
        # if self.isModified(): name += " *"
        # Revision 16/12/2026 >
        self.fileChanged.emit(name)

    def _initStyle(self) -> None:
        if self.isDarkMode():
            bgcolor = QColor("#1E1F22")         # Text background
            fgcolor = QColor("#BCBEC4")         # Text foreground
            caretcolor = QColor("#CED0D6")      # Caret color
            caretrowcolor = QColor("#26282E")   # Caret row color
            marginbg = QColor("#2B2D30")        # Margin background
            marginfg = QColor("#868A91")        # Magin foreground
            indentguide = QColor("#313438")     # Indent guide
            bracebg = QColor("#43454A")         # Matched brace attributes
            unmatchedfg = QColor("#F75464")     # Unamtched brace attributes
            self.SendScintilla(self.SCI_CALLTIPSETBACK, QColor("#2B2D30"))
            self.SendScintilla(self.SCI_CALLTIPSETFORE, QColor("#BCBEC4"))
            self.SendScintilla(self.SCI_CALLTIPSETFOREHLT, QColor("#83ACFC"))
        else:
            bgcolor = QColor("#FFFFFF")         # Text background
            fgcolor = QColor("#080808")         # Text foreground
            caretcolor = QColor("#000000")      # Caret color
            caretrowcolor = QColor("#F5F8FE")   # Caret row color
            marginbg = QColor("#F2F2F2")        # Margin background
            marginfg = QColor("#AEB3C2")        # Magin foreground
            indentguide = QColor("#EBECF0")     # Indent guide
            bracebg = QColor("#93D9D9")         # Matched brace attributes
            unmatchedfg = QColor("#E53935")     # Unamtched brace attributes
            self.SendScintilla(self.SCI_CALLTIPSETBACK, QColor("#F7F8FA"))
            self.SendScintilla(self.SCI_CALLTIPSETFORE, QColor("#080808"))
            self.SendScintilla(self.SCI_CALLTIPSETFOREHLT, QColor("#1750EB"))
        self.setPaper(bgcolor)
        self.setColor(fgcolor)
        self.setMarginsBackgroundColor(marginbg)
        self.setMarginsForegroundColor(marginfg)
        self.setFoldMarginColors(marginfg, marginbg)
        self.setCaretForegroundColor(caretcolor)
        self.setCaretLineVisible(True)
        self.setCaretLineBackgroundColor(caretrowcolor)
        self.setIndentationGuidesBackgroundColor(bgcolor)
        self.setIndentationGuidesForegroundColor(indentguide)
        self.setMatchedBraceBackgroundColor(bracebg)
        self.setMatchedBraceForegroundColor(fgcolor)
        self.setUnmatchedBraceBackgroundColor(bgcolor)
        self.setUnmatchedBraceForegroundColor(unmatchedfg)
        if self.isDarkMode():
            style = {QsciLexerPython.Default: QColor("#BCBEC4"),                    # Text
                     QsciLexerPython.Comment: QColor("#7A7E85"),                    # Default line comment
                     QsciLexerPython.CommentBlock: QColor("#7A7E85"),               # Default block comment
                     QsciLexerPython.Number: QColor("#2AACB8"),                     # Default number
                     QsciLexerPython.DoubleQuotedString: QColor("#6AAB73"),         # Default string
                     QsciLexerPython.SingleQuotedString: QColor("#6AAB73"),         # Default string
                     QsciLexerPython.TripleSingleQuotedString: QColor("#5F826B"),   # Default doc comment
                     QsciLexerPython.TripleDoubleQuotedString: QColor("#5F826B"),   # Default doc comment
                     QsciLexerPython.Keyword: QColor("#CF8E6D"),                    # Default keyword
                     QsciLexerPython.ClassName: QColor("#BCBEC4"),                  # Class definition
                     QsciLexerPython.FunctionMethodName: QColor("#FCB756"),         # Function definition
                     QsciLexerPython.Operator: QColor("#BCBEC4"),                   # Operation sign
                     QsciLexerPython.Identifier: QColor("#BCBEC4"),                 # Default identifier
                     QsciLexerPython.UnclosedString: QColor("#F75464"),             # Bad character
                     QsciLexerPython.HighlightedIdentifier: QColor("#B200B2"),      # Predefined definition
                     QsciLexerPython.Decorator: QColor("#B3AE60")}                  # Default metadata
        else:
            style = {QsciLexerPython.Default: QColor("#080808"),                    # Text
                     QsciLexerPython.Comment: QColor("#8C8C8C"),                    # Default line comment
                     QsciLexerPython.CommentBlock: QColor("#8C8C8C"),               # Default block comment
                     QsciLexerPython.Number: QColor("#1750EB"),                     # Default number
                     QsciLexerPython.DoubleQuotedString: QColor("#067D17"),         # Default string
                     QsciLexerPython.SingleQuotedString: QColor("#067D17"),         # Default string
                     QsciLexerPython.TripleSingleQuotedString: QColor("#5A7A5E"),   # Default doc comment
                     QsciLexerPython.TripleDoubleQuotedString: QColor("#5A7A5E"),   # Default doc comment
                     QsciLexerPython.Keyword: QColor("#0033B3"),                    # Keyword
                     QsciLexerPython.ClassName: QColor("#080808"),                  # Class
                     QsciLexerPython.FunctionMethodName: QColor("#B26B00"),         # Function/method
                     QsciLexerPython.Operator: QColor("#080808"),                   # Operator
                     QsciLexerPython.Identifier: QColor("#080808"),                 # Identifier
                     QsciLexerPython.UnclosedString: QColor("#E53935"),             # Bad character
                     QsciLexerPython.HighlightedIdentifier: QColor("#871094"),      # Predefined definition
                     QsciLexerPython.Decorator: QColor("#9E880D")}                  # Default metadata
        lexer = self.lexer()
        lexer.setDefaultPaper(bgcolor)
        lexer.setDefaultColor(fgcolor)
        lexer.setPaper(bgcolor, -1)
        lexer.setColor(fgcolor, -1)
        for style_id, color in style.items():
            lexer.setColor(color, style_id)
        # Class definition, function definition, predefined definition
        bold = QFont('Consolas', 11)
        bold.setBold(True)
        lexer.setFont(bold, QsciLexerPython.ClassName)
        lexer.setFont(bold, QsciLexerPython.FunctionMethodName)
        lexer.setFont(bold, QsciLexerPython.HighlightedIdentifier)
        # Default doc comment
        italic = QFont('Consolas', 11)
        italic.setItalic(True)
        lexer.setFont(italic, QsciLexerPython.TripleSingleQuotedString)
        lexer.setFont(italic, QsciLexerPython.TripleDoubleQuotedString)

    # noinspection unresolved-references
    def _initMargins(self) -> None:
        """
        Initialization of margins:
        - 0: line number
        - 1: beakpoint marker
        - 2: code folding
        """

        # first margin, line number

        self.setMarginType(0, QsciScintilla.NumberMargin)
        self.setMarginLineNumbers(0, True)
        self.linesChanged.connect(self._updateLineNumberMarginWidth)
        self._updateLineNumberMarginWidth()

        # second margin, breakpoint marker

        self.setMarginType(1, QsciScintilla.SymbolMargin)
        self.setMarginWidth(1, 18)
        self.setMarginSensitivity(1, True)
        self.markerDefine(QsciScintilla.Circle, self._breakpoint_marker)
        self.setMarkerBackgroundColor(QColor('#e74c3c'), self._breakpoint_marker)
        self.setMarkerForegroundColor(QColor('#c0392b'), self._breakpoint_marker)
        self.markerDefine(QsciScintilla.RightArrow, self._debug_arrow_marker)
        self.setMarkerBackgroundColor(QColor('#f1c40f'), self._debug_arrow_marker)
        self.setMarkerForegroundColor(QColor('#d35400'), self._debug_arrow_marker)
        self.markerDefine(QsciScintilla.Background, self._debug_line_marker)
        self.setMarkerBackgroundColor(QColor('#fff3cd'), self._debug_line_marker)
        mask = (1 << self._breakpoint_marker) | (1 << self._debug_arrow_marker)
        self.setMarginMarkerMask(1, mask)
        self.marginClicked.connect(self._marginClicked)

        # third margin, folding

        self.setFolding(QsciScintilla.BoxedTreeFoldStyle, 2)

    def _updateLineNumberMarginWidth(self) -> None:
        """
        Dynamically adjust the width of the first margin based on the number of digits.
        """
        lines = max(1, self.lines())
        width_str = '0' * (len(str(lines)) + 2)
        self.setMarginWidth(0, width_str)

    def _marginClicked(self, margin: int, line: int) -> None:
        """
        Adds or removes a breakpoint when the right margin is clicked.

        Parameters
        ----------
        margin : int
            index of the clicked margin
        line : init
            line number of the clicked margin
        """
        if margin == 1:
            if self.markersAtLine(line) & (1 << self._breakpoint_marker):
                self.markerDelete(line, self._breakpoint_marker)
            else: self.markerAdd(line, self._breakpoint_marker)

    def _warmupJediCache(self) -> None:
        try:
            script = jedi.Script(code="import sys, os\n",
                                 path=self._virtual_file_path,
                                 project=self._project)
            script.complete(1, 14)
        except Exception: pass

    def _getJediScript(self) -> jedi.Script:
        return jedi.Script(code=self.text(),
                           path=self._virtual_file_path,
                           project=self._project)

    def _initTypeIcons(self) -> dict:
        if self.isDarkMode():
            text_color = "#1E1F22"
            types = {"module":    (1, "M", "#E0BB65"),
                     "class":     (2, "C", "#C77DBB"),
                     "function":  (3, "F", "#FCB756"),
                     "instance":  (4, "V", "#6AAB73"),
                     "statement": (4, "V", "#6AAB73"),
                     "param":     (5, "P", "#56A8F5"),
                     "keyword":   (6, "K", "#CF8E6D")}
        else:
            text_color = "#FFFFFF"
            types = {"module":    (1, "M", "#9E880D"),
                     "class":     (2, "C", "#871094"),
                     "function":  (3, "F", "#B26B00"),
                     "instance":  (4, "V", "#067D17"),
                     "statement": (4, "V", "#067D17"),
                     "param":     (5, "P", "#1750EB"),
                     "keyword":   (6, "K", "#0033B3")}
        mapping = {}
        for jedi_type, (img_id, letter, color) in types.items():
            pixmap = QPixmap(16, 16)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setBrush(QColor(color))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(1, 1, 14, 14, 4, 4)
            painter.setPen(QColor(text_color))
            font = QFont("Sans", 9, QFont.Bold)
            painter.setFont(font)
            painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, letter)
            painter.end()
            self.registerImage(img_id, pixmap)
            mapping[jedi_type] = img_id
        return mapping

    def _showDocstringToolTip(self, position: int, x: int, y: int) -> None:
        if position < 0: return
        line, col = self.lineIndexFromPosition(position)
        try:
            script = self._getJediScript()
            definitions = script.help(line + 1, col)
        except Exception: return
        if not definitions: return
        doc_blocks = [d.docstring() for d in definitions if d.docstring()]
        if not doc_blocks: return
        full_doc = "\n\n---\n\n".join(doc_blocks)
        if len(full_doc) > 800:
            full_doc = full_doc[:800].rstrip() + "\n[...]"
        global_pos = self.mapToGlobal(QPoint(x, y))
        QToolTip.showText(global_pos, full_doc, self)

    # noinspection method-may-be-static,unused-parameter
    def _hideDocstringToolTip(self, position: int, x: int, y: int) -> None:
        QToolTip.hideText()

    def _triggerCompletion(self) -> None:
        line, col = self.getCursorPosition()
        try:
            script = self._getJediScript()
            completions = script.complete(line + 1, col)
        except Exception: return
        if not completions:
            self.cancelList()
            return
        suggestions = []
        seen = set()
        for c in completions:
            if not c.name.startswith('_') and c.name not in seen:
                seen.add(c.name)
                img_id = self._icon_map.get(c.type)
                entry = f'{c.name}?{img_id}' if img_id else c.name
                suggestions.append(entry)
        if suggestions: self.showUserList(self._user_list_id, suggestions)
        else: self.cancelList()

    def _triggerCalltip(self) -> None:
        line, col = self.getCursorPosition()
        try:
            script = self._getJediScript()
            signatures = script.get_signatures(line + 1, col)
        except Exception: return
        if not signatures:
            self.SendScintilla(self.SCI_CALLTIPCANCEL)
            return
        sig = signatures[0]
        params = [p.description.replace('param ', '') for p in sig.params]
        calltip_text = f"{sig.name}({', '.join(params)})"
        pos = self.positionFromLineIndex(line, col)
        self.SendScintilla(self.SCI_CALLTIPSHOW, pos, calltip_text.encode('utf-8'))
        if sig.index is not None and 0 <= sig.index < len(params):
            prefix = f'{sig.name}(' + ', '.join(params[: sig.index])
            if sig.index > 0:
                prefix += ", "
            start_hl = len(prefix.encode('utf-8'))
            end_hl = start_hl + len(params[sig.index].encode('utf-8'))
            self.SendScintilla(self.SCI_CALLTIPSETHLT, start_hl, end_hl)

    def _insertCompletion(self, list_id: int, selected_text: str) -> None:
        if list_id != self._user_list_id: return
        clean_text = selected_text.split('?')[0]
        line, col = self.getCursorPosition()
        line_text = self.text(line)
        start_col = col
        while start_col > 0 and (line_text[start_col - 1].isalnum() or line_text[start_col - 1] == '_'):
            start_col -= 1
        self.setSelection(line, start_col, line, col)
        self.replaceSelectedText(clean_text)

    # noinspection unresolved-references
    def _updateProjectContext(self, file_path: str):
        self._current_file = abspath(file_path)
        self._virtual_file_path = self._current_file
        new_dir = dirname(self._current_file)
        if self._project.path != new_dir:
            self._project = jedi.Project(path=new_dir)
        self._emitFileStatus()

    def _setCurrentDebugLine(self, line_index: int):
        self._clearCurrentDebugLine()
        self.markerAdd(line_index, self._debug_arrow_marker)
        self.markerAdd(line_index, self._debug_line_marker)
        self.ensureLineVisible(line_index)

    def _clearCurrentDebugLine(self):
        self.markerDeleteAll(self._debug_arrow_marker)
        self.markerDeleteAll(self._debug_line_marker)

    # noinspection protected-member,unresolved-references
    def _resetConsoleState(self):
        sys.settrace(None)
        console_ctrl = self._console_widget._console
        console_ctrl._executing = False
        console_ctrl._reading = False
        self._console_widget.update()

    # Public methods

    def setEditorFont(self, family: str = 'Consolas', point_size: int = 11) -> None:
        font = QFont(family, point_size)
        self.setFont(font)
        lexer = self.lexer()
        if lexer is not None:
            lexer.setDefaultFont(font)
            lexer.setFont(font, -1)
            bold = QFont(family, point_size)
            bold.setBold(True)
            lexer.setFont(bold, QsciLexerPython.ClassName)
            lexer.setFont(bold, QsciLexerPython.FunctionMethodName)
            lexer.setFont(bold, QsciLexerPython.HighlightedIdentifier)
            italic = QFont(family, point_size)
            italic.setItalic(True)
            lexer.setFont(italic, QsciLexerPython.TripleSingleQuotedString)
            lexer.setFont(italic, QsciLexerPython.TripleDoubleQuotedString)

    # noinspection unresolved-references
    def setConsoleVisibility(self, v: bool) -> None:
        self._console_widget.setVisible(v)

    def setConsoleWidget(self, console: ConsoleWidget) -> None:
        self._console_widget = console

    def getConsoleWidget(self) -> ConsoleWidget:
        return self._console_widget

    def getBreakpoints(self) -> list[int]:
        """
        Get a list of lines that have a breakpoint.

        Returns
        -------
        list[int]
        """
        breakpoints = []
        line = self.markerFindNext(0, 1 << self._breakpoint_marker)
        while line != -1:
            breakpoints.append(line + 1)
            line = self.markerFindNext(line + 1, 1 << self._breakpoint_marker)
        return breakpoints

    def stopExecution(self) -> None:
        if self._debugger is not None:
            self._debugger.stopDebugging()
        if self._exec_monitor is not None:
            self._exec_monitor.requestAbort()

    # noinspection protected-member,unresolved-references
    def run(self) -> None:
        if self._debugger is not None:
            self._debugger.resumeContinue()
            return
        if self._console_widget is None: return
        code = self.text()
        if code.strip():
            console_ctrl = self._console_widget._console
            shell = console_ctrl.kernel_manager.kernel.shell
            self._exec_monitor = ExecutionMonitor()
            self.runningStateChanged.emit(True)
            self.statusChanged.emit('Running', '#2980b9')
            had_error = False
            interrupted = False
            try:
                sys.settrace(self._exec_monitor.traceCallback)
                if getattr(console_ctrl, '_executing', False):
                    console_ctrl._executing = False
                # console_ctrl.execute(source=code, hidden=True)
                compiled = compile(code, self._virtual_file_path, 'exec')
                stream = ConsoleStream(console_ctrl)
                with (
                    patch.object(
                        InteractiveShell,
                        'instance',
                        classmethod(lambda cls: shell)),
                    patch.object(
                        InteractiveShell,
                        'initialized',
                        classmethod(lambda cls: True))):
                    with redirect_stdout(stream), redirect_stderr(stream):
                        exec(compiled, shell.user_ns, shell.user_ns)
            except KeyboardInterrupt:
                interrupted = True
                sys.settrace(None)
                console_ctrl._append_plain_text('Execution interrupted by the user.\n', before_prompt=True)
            except Exception:
                had_error = True
                sys.settrace(None)
                shell.showtraceback()
            finally:
                sys.settrace(None)
                self._exec_monitor = None
                self.runningStateChanged.emit(False)
                self._resetConsoleState()
            if interrupted:
                self.statusChanged.emit('Interrupted', "#e67e22")
            elif had_error:
                self.statusChanged.emit('Error', "#c0392b")
            else:
                self.statusChanged.emit('Ready', "#27ae60")

    # noinspection protected-member,unresolved-references
    def debug(self, step_into: bool = False):
        if self._debugger is not None:
            self._debugger.resumeContinue()
            return
        if self._console_widget is None: return
        breakpoints = self.getBreakpoints()
        # < Revision 15/12/2026
        # if not breakpoints:
        if not breakpoints and not step_into:
            self.run()
            return
        # Revision 15/12/2026 >
        code = self.text()
        if not code.strip(): return
        console_ctrl = self._console_widget._console
        shell = console_ctrl.kernel_manager.kernel.shell
        self._debugger = ConsoleDebugger(self, self._console_widget)
        console_ctrl._active_debugger = self._debugger
        for bp_line in breakpoints:
            self._debugger.set_break(self._virtual_file_path, bp_line)
        # < Revision 15/12/2026
        if step_into:
            self._debugger.set_step()
        # Revision 15/12/2026 >
        self.runningStateChanged.emit(True)
        self.statusChanged.emit('Debugging...', "#2980b9")
        # < Revision 15/12/2026
        # console_ctrl._append_plain_text(f'[Debug] Start ({len(breakpoints)} breakpoint(s))\n', before_prompt=True)
        if step_into: msg = '[Debug] Line-by-line start\n'
        else: msg = f'[Debug] Start ({len(breakpoints)} breakpoint(s))\n'
        # Revision 15/12/2026 >
        console_ctrl._append_plain_text(msg, before_prompt=True)
        had_error = False
        interrupted = False
        try:
            compiled = compile(code, self._virtual_file_path, 'exec')
            stream = ConsoleStream(console_ctrl)
            with (
                patch.object(
                    InteractiveShell,
                    'instance',
                    classmethod(lambda cls: shell)),
                patch.object(
                    InteractiveShell,
                    'initialized',
                    classmethod(lambda cls: True))):
                with redirect_stdout(stream), redirect_stderr(stream):
                    self._debugger.run(compiled, shell.user_ns, shell.user_ns)
            # Revision 14/12/2026 >
        except bdb.BdbQuit:
            interrupted = True
            console_ctrl._append_plain_text('[Debug] Debugging interrupted by user.\n', before_prompt=True)
        except KeyboardInterrupt:
            interrupted = True
            console_ctrl._append_plain_text('[Debug] Debugging interrupted by user.\n', before_prompt=True)
        except Exception:
            had_error = True
            shell.showtraceback()
        finally:
            sys.settrace(None)
            self._clearCurrentDebugLine()
            self.debugStateChanged.emit(False)
            self.runningStateChanged.emit(False)
            self._debugger = None
            console_ctrl._active_debugger = None
            self._resetConsoleState()
        if interrupted:
            self.statusChanged.emit('Interrupted', "#e67e22")
        elif had_error:
            self.statusChanged.emit('Error', "#c0392b")
        else:
            self.statusChanged.emit('Ready', "#27ae60")

    # < Revision 15/12/2026
    # add line method
    def line(self) -> None:
        if self._debugger is not None:
            self._debugger.resumeStep()
        else: self.debug(step_into=True)
    # Revision 15/12/2026 >

    # noinspection unresolved-references
    def openFile(self, path: str | None = None) -> bool:
        if not path:
            path, _ = QFileDialog.getOpenFileName(self,
                                                  'Open Python script',
                                                  directory=self.getDefaultPath(),
                                                  filter='Python Files (*.py)',)
        if not path or not os.path.exists(path): return False
        try:
            with open(path, 'r', encoding='utf-8') as f:
                self.setText(f.read())
            self._updateProjectContext(path)
            self.setModified(False)
            self.statusChanged.emit('Ready', "#27ae60")
            return True
        except:
            messageBox(self,
                       'Open Python script',
                       'Opening error.',
                       QMessageBox.Icon.Critical)
            return False

    # noinspection unresolved-references
    def saveFile(self, path: str | None = None) -> bool:
        if self.length() > 0:
            if not path:
                path = self._current_file
                path, _ = QFileDialog.getSaveFileName(self,
                                                      'Save Python script',
                                                      path or 'untiltled.py',
                                                      'Python Files (*.py)',)
            if not path: return False
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(self.text())
                self._updateProjectContext(path)
                self.setModified(False)
                self.statusChanged.emit('Saved', "#27ae60")
                return True
            except:
                messageBox(self,
                           'Save Python script',
                           'Saving error.',
                           QMessageBox.Icon.Critical)
                return False
        else: return False

    # noinspection unresolved-references
    def closeFile(self) -> bool:
        if self.isModified() and self.text().strip():
            r = messageBox(self,
                           'Close Python script',
                           'The script has been modified. Do you want to save the changes?',
                           icon = QMessageBox.Icon.Question,
                           buttons=QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
                           default=QMessageBox.Save)
            if r == QMessageBox.Save:
                if not self.saveFile(): return False
            elif r == QMessageBox.Cancel: return False
        if self._debugger is not None:
            self._debugger.stopDebugging()
        self.stopExecution()
        self.cancelList()
        self.SendScintilla(self.SCI_CALLTIPCANCEL)
        self.markerDeleteAll(self._breakpoint_marker)
        self._clearCurrentDebugLine()
        self.clear()
        self.setModified(False)
        path = self.getDefaultPath()
        self._project = jedi.Project(path=path)
        self._virtual_file_path = join(path, 'untitled.py')
        self._current_file = None
        self._emitFileStatus()
        self.statusChanged.emit('Ready', '#27ae60')
        return True

    # Qt event

    # noinspection method-overriding
    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self.isListActive():
            if event.key() in (Qt.Key.Key_Return,
                               Qt.Key.Key_Enter,
                               Qt.Key.Key_Tab,
                               Qt.Key.Key_Up,
                               Qt.Key.Key_Down,
                               Qt.Key.Key_Escape):
                super().keyPressEvent(event)
                return
        super().keyPressEvent(event)
        text = event.text()
        key = event.key()
        if text in ('(', ','):
            self.cancelList()
            self._calltip_timer.start(80)
            return
        elif text == ')' or key == Qt.Key.Key_Escape: self.SendScintilla(self.SCI_CALLTIPCANCEL)
        elif text and (text.isalnum() or text in ('_', '.')): self._completion_timer.start(100)
        elif key == Qt.Key.Key_Backspace:
            if self.isListActive(): self._completion_timer.start(100)
            self._calltip_timer.start(100)
        elif key not in (Qt.Key.Key_Left,
                         Qt.Key.Key_Right,
                         Qt.Key.Key_Shift):
            self.cancelList()
        elif event.key() == Qt.Key.Key_F5:
            if self.getBreakpoints(): self.debug()
            else: self.run()
        elif event.key() == Qt.Key.Key_F10 and self._debugger:
            self._debugger.resumeStep()
        elif event.modifiers() == Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_S:
            self.saveFile()
        elif event.modifiers() == Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_O:
            self.open_file()

    def contextMenuEvent(self, event : QContextMenuEvent) -> None:
        self._popup.exec_(event.globalPos())


class PythonEditorWidget(QWidget):
    """
    Description
    ~~~~~~~~~~~

    Embedded Python editor widget.

    Available features:

    - autocompletion context menu
    - function definition tooltip
    - docstring toolpip
    - step-by-step debugger
    - running Python scripts in ConsoleWidget

    Inheritance
    ~~~~~~~~~~~

    QWidget -> PythonEditorWidget

    Creation: 13/12/2026
    Last revision: 17/12/2026
    """

    # Special method

    # noinspection unresolved-references,protected-member
    def __init__(self,
                 path: str | None = None,
                 console: ConsoleWidget | None = None,
                 parent: QWidget | None = None):
        super().__init__(parent)

        if not path or not exists(path):
            path = abspath(join(getUserPath(), '.PySisyphe', 'scripts'))
            if not exists(path): mkdir(path)

        self._lblFilename = QLabel('untitled.py')
        self._lblStatus = QLabel()

        self._jedieditor = JediPythonEditor(path, console=console)
        self._jedieditor.debugStateChanged.connect(self._debugPaused)
        self._jedieditor.runningStateChanged.connect(self._runningChanged)
        self._jedieditor.fileChanged.connect(self._lblFilename.setText)
        self._jedieditor.statusChanged.connect(self._updateStatusLabel)
        self._mainwindow: WindowSisyphe | None = None

        # Buttons

        btnlyout = QHBoxLayout()
        btnlyout.setContentsMargins(0, 0, 0, 0)
        btnlyout.setSpacing(5)
        self._bundo = QPushButton('Undo', parent=self)
        self._bundo.setToolTip('Undo the last action in the Python editor')
        self._bundo.clicked.connect(self._jedieditor.undo)
        self._bredo = QPushButton('Redo', parent=self)
        self._bredo.setToolTip('Redo the last action in the Python editor')
        self._bredo.clicked.connect(self._jedieditor.redo)
        self._bcopy = QPushButton('Copy', parent=self)
        self._bcopy.setToolTip('Copy the selection to the clipboard')
        self._bcopy.clicked.connect(self._jedieditor.copy)
        self._bcut = QPushButton('Cut', parent=self)
        self._bcut.setToolTip('Cut the selection to the clipboard')
        self._bcut.clicked.connect(self._jedieditor.cut)
        self._bpaste = QPushButton('Paste', parent=self)
        self._bpaste.setToolTip('Paste from the clipboard at the cursor\'s current position')
        self._bpaste.clicked.connect(self._jedieditor.paste)
        self._bopen = QPushButton('Open...', parent=self)
        self._bopen.clicked.connect(lambda: self._jedieditor.openFile())
        self._bopen.setToolTip('Open a Python file (*.py)')
        self._bsave = QPushButton('Save...', parent=self)
        self._bsave.clicked.connect(lambda: self._jedieditor.saveFile())
        self._bsave.setToolTip('Save the Python script (*.py)')
        self._bclose = QPushButton('Close', parent=self)
        self._bclose.clicked.connect(lambda: self._jedieditor.closeFile())
        self._bclose.setToolTip('Close/clear the Python script')
        self._brun = QPushButton('Run', parent=self)
        self._brun.setToolTip('Run the Python script')
        self._brun.clicked.connect(self._run)
        self._bdebug = QPushButton('Debug', parent=self)
        self._bdebug.setToolTip('Run the Python script in debug mode')
        self._bdebug.clicked.connect(self._jedieditor.debug)
        # < Revision 15/12/2026
        self._bline = QPushButton('Line-by-line', parent=self)
        self._bline.setToolTip('Execute the Python script line-by-line')
        self._bline.clicked.connect(self._jedieditor.line)
        self._bline.setEnabled(False)
        # Revision 15/12/2026 >
        self._bstep = QPushButton('Step-by-step', parent=self)
        self._bstep.setToolTip('Execute the Python script until the next breakpoint')
        self._bstep.clicked.connect(lambda: self._jedieditor._debugger and self._jedieditor._debugger.resumeContinue())
        self._bstep.setEnabled(False)
        self._bstop = QPushButton('Stop', parent=self)
        self._bstop.setToolTip('Stop the execution of the Python script')
        self._bstop.clicked.connect(lambda: self._jedieditor._debugger and self._jedieditor._debugger.stopDebugging())
        self._bstop.setEnabled(False)

        btnlyout.addWidget(self._bundo)
        btnlyout.addWidget(self._bredo)
        btnlyout.addWidget(self._bcopy)
        btnlyout.addWidget(self._bcut)
        btnlyout.addWidget(self._bpaste)
        btnlyout.addStretch()
        btnlyout.addWidget(self._lblFilename)
        btnlyout.addWidget(self._lblStatus)
        btnlyout.addWidget(self._bopen)
        btnlyout.addWidget(self._bsave)
        btnlyout.addWidget(self._bclose)
        btnlyout.addWidget(self._brun)
        btnlyout.addWidget(self._bdebug)
        # < Revision 15/12/2026
        btnlyout.addWidget(self._bline)
        # Revision 15/12/2026 >
        btnlyout.addWidget(self._bstep)
        btnlyout.addWidget(self._bstop)

        self._updateStatusLabel('Ready', '#27ae60')

        # Popup menu

        self._custompopup = QMenu()
        for i, action in enumerate(self._jedieditor._popup.actions()):
            # < Revision 15/12/2026
            # if i < 3 or i > 9:
            if i < 3 or i > 10:
                self._custompopup.addAction(action)
            # Revision 15/12/2026 >

        # Init layout

        lyout = QVBoxLayout()
        lyout.setContentsMargins(0, 0, 0, 0)
        lyout.setSpacing(0)
        lyout.addWidget(self._jedieditor)
        lyout.addLayout(btnlyout)
        self.setLayout(lyout)

    # Private methods

    def _debugPaused(self, ispaused: bool) -> None:
        self._bline.setEnabled(ispaused)
        self._bstep.setEnabled(ispaused)
        self._bstop.setEnabled(ispaused)

    def _runningChanged(self, isrunning: bool) -> None:
        self._bstop.setEnabled(isrunning)
        self._brun.setEnabled(not isrunning)
        # < Revision 15/12/2026
        self._bdebug.setEnabled(not isrunning)
        self._bline.setEnabled(not isrunning)
        self._bstep.setEnabled(not isrunning)
        # Revision 15/12/2026 >

    def _updateStatusLabel(self, text: str, color: str) -> None:
        self._lblStatus.setText(f'{text}')
        self._lblStatus.setStyleSheet(f'color: {color}; font-weight: bold; padding: 2px 6px;')
        if text == 'Ready':
            self._bline.setEnabled(False)
            self._bstep.setEnabled(False)
            self._bstop.setEnabled(False)

    def _run(self):
        self._jedieditor.run()

    # Public methods

    def getPopup(self) -> QMenu:
        return self._custompopup

    def setMainWindow(self, w: WindowSisyphe) -> None:
        from Sisyphe.gui.windowSisyphe import WindowSisyphe
        if isinstance(w, WindowSisyphe):
            self._mainwindow = w
            # < Revision 17/12/2026
            # self._jedieditor.font().setPointSize(w.font().pointSize())
            self._jedieditor.setEditorFont('Consolas', w.font().pointSize())
            # Revision 17/12/2026 >
        else: raise TypeError('parameter type {} is not WindowSisyphe.'.format(type(w)))

    def getMainWindow(self) -> WindowSisyphe:
        return self._mainwindow

    def hasMainWindow(self) -> bool:
        return self._mainwindow is not None
