"""Look of the app: one light theme on every system, scrolling pages."""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractSpinBox, QComboBox, QFrame, QScrollArea, QVBoxLayout, QWidget

CSS = """
QMainWindow, QDialog { background: #eef2f4; }
QWidget { font-size: 13px; color: #172936; }
QListWidget#nav { background: #17393f; border: none; border-radius: 6px; padding: 6px; }
QListWidget#nav::item { color: #d6e6e8; padding: 13px 12px; border-radius: 5px; font-size: 14px; }
QListWidget#nav::item:selected { background: #2a8580; color: white; font-weight: bold; }
QListWidget#nav::item:hover:!selected { background: #24525a; }
QStackedWidget { background: #f7fafb; border: 1px solid #d3dee4; border-radius: 6px; }
QFrame#card { background: white; border: 1px solid #d3dee4; border-radius: 6px; }
QLabel#cardtitle { font-size: 15px; font-weight: bold; color: #134445; border: none; }
QLabel#hint { color: #586971; border: none; }
QLabel#state { font-weight: bold; color: #134445; border: none; }
QLabel#xyz { font-family: Consolas, monospace; font-size: 20px; font-weight: bold; color: #10191f;
             background: #eef5f5; border: none; border-radius: 4px; padding: 6px 10px; }
QLabel#footer { color: #34505c; padding: 4px 2px; }
QPushButton, QToolButton { background: white; padding: 7px 12px; border: 1px solid #9db5bf; border-radius: 4px; }
QPushButton:hover, QToolButton:hover { background: #dceeea; }
QToolButton::menu-indicator { image: none; }
QPushButton#primary { background: #146865; color: white; font-weight: bold; border-color: #146865; }
QPushButton#primary:hover { background: #1b7f7b; }
QPushButton#halt { background: #b3262e; color: white; font-weight: bold; font-size: 13px; padding: 2px; }
QPushButton#halt:pressed { background: #7d151b; }
QPushButton#abort { background: #b3262e; color: white; font-weight: bold; font-size: 15px; padding: 8px 22px; }
QPushButton:disabled, QPushButton#primary:disabled { background: #e0e7eb; color: #8a989f; border-color: #c6d4dc; }
QLabel#title { font-size: 22px; font-weight: bold; color: #134445; }
QLabel#result { background: #e2efee; padding: 12px; border-radius: 5px; font-weight: bold; }
QLineEdit, QComboBox, QPlainTextEdit, QTableWidget, QSpinBox, QDoubleSpinBox { background: white; }
/* Fixed light colours for everything the system would otherwise draw in dark mode. */
QLineEdit, QComboBox, QPlainTextEdit, QTextEdit, QTableWidget, QTableView, QListWidget, QListView, QTreeView,
QSpinBox, QDoubleSpinBox { color: #172936; selection-background-color: #2a8580; selection-color: white; }
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled { color: #8a989f; background: #eef2f4; }
QComboBox QAbstractItemView { background: white; color: #172936; border: 1px solid #9db5bf;
                              selection-background-color: #2a8580; selection-color: white; outline: none; }
QListWidget, QListView, QTableView, QTreeView { background: white; alternate-background-color: #f1f6f7; }
QHeaderView::section { background: #e2ebee; color: #172936; border: none; border-right: 1px solid #c6d4dc; padding: 4px; }
QMenu { background: white; color: #172936; border: 1px solid #9db5bf; padding: 4px; }
QMenu::item { background: transparent; color: #172936; padding: 7px 24px 7px 14px; border-radius: 3px; }
QMenu::item:selected { background: #2a8580; color: white; }
QMenu::item:disabled { color: #8a989f; }
QMenu::separator { height: 1px; background: #d3dee4; margin: 4px 8px; }
QMenuBar { background: #eef2f4; color: #172936; }
QMenuBar::item:selected { background: #dceeea; color: #172936; }
QCheckBox, QRadioButton { color: #172936; }
QCheckBox:disabled, QRadioButton:disabled { color: #8a989f; }
QGroupBox { color: #134445; }
QTabWidget::pane { background: #f7fafb; border: 1px solid #d3dee4; }
QTabBar::tab { background: #e2ebee; color: #172936; padding: 6px 12px; }
QTabBar::tab:selected { background: white; color: #134445; font-weight: bold; }
QScrollArea#pagescroll { background: transparent; border: none; }
QScrollArea#pagescroll > QWidget > QWidget#page { background: transparent; }
QToolButton#info { color: white; background: #7f9aa4; border: none; border-radius: 9px; padding: 0;
                   font-size: 11px; font-weight: bold; }
QToolButton#info:hover { background: #146865; }
QToolButton#detach { background: transparent; border: none; color: #7f9aa4; font-size: 15px; padding: 0 2px; }
QToolButton#detach:hover { color: #146865; }
QWidget#floating { background: #eef2f4; }
QToolTip { background: #fffbe6; color: #172936; border: 1px solid #9db5bf; padding: 4px; }
QMessageBox, QInputDialog, QFileDialog, QProgressDialog { background: #eef2f4; }
QMessageBox QLabel, QInputDialog QLabel, QProgressDialog QLabel { color: #172936; background: transparent; }
"""


def narrow_combo(characters=14):
    """Combo box that does not demand the width of its longest entry (the list still shows it in full)."""
    combo = QComboBox()
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(characters)
    return combo


class _PageHolder(QWidget):
    """Holds a page in the scroll area. Reports the page's full minimum size, so the scroll area scrolls
    instead of squeezing fields on top of each other."""

    def __init__(self, page):
        super().__init__()
        self.setObjectName("page")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(page)

    def minimumSizeHint(self):
        return self.layout().minimumSize()


def scrolling(widget):
    """Wrap a page so it keeps its minimum size and scrolls (mouse wheel too) when the window is smaller.
    The pages are laid out so that sideways scrolling is only needed in very narrow windows."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setObjectName("pagescroll")
    area.setWidget(_PageHolder(widget))
    return area


class WheelGuard(QObject):
    """Mouse wheel over a number field or selection box that was not clicked first scrolls the page
    instead of changing the value, so scrolling cannot change tolerances or settings by accident."""

    def eventFilter(self, obj, event):
        if (event.type() == QEvent.Type.Wheel and isinstance(obj, (QAbstractSpinBox, QComboBox))
                and not obj.hasFocus()):
            parent = obj.parentWidget()
            while parent is not None and not isinstance(parent, QScrollArea):
                parent = parent.parentWidget()
            if parent is not None:
                bar = parent.verticalScrollBar()
                bar.setValue(bar.value() - int(event.angleDelta().y() / 120 * 3 * bar.singleStep()))
            return True
        return False


def light_palette():
    """Light palette for all colour roles, so nothing depends on the colour scheme of the system."""
    from PySide6.QtGui import QColor, QPalette
    palette = QPalette()
    text, disabled = QColor("#172936"), QColor("#8a989f")
    roles = {
        QPalette.ColorRole.Window: QColor("#eef2f4"), QPalette.ColorRole.WindowText: text,
        QPalette.ColorRole.Base: QColor("white"), QPalette.ColorRole.AlternateBase: QColor("#f1f6f7"),
        QPalette.ColorRole.Text: text, QPalette.ColorRole.Button: QColor("white"),
        QPalette.ColorRole.ButtonText: text, QPalette.ColorRole.BrightText: QColor("#b3262e"),
        QPalette.ColorRole.ToolTipBase: QColor("#fffbe6"), QPalette.ColorRole.ToolTipText: text,
        QPalette.ColorRole.PlaceholderText: QColor("#7a8a92"), QPalette.ColorRole.Highlight: QColor("#2a8580"),
        QPalette.ColorRole.HighlightedText: QColor("white"), QPalette.ColorRole.Link: QColor("#146865"),
        QPalette.ColorRole.LinkVisited: QColor("#0e4d4b"), QPalette.ColorRole.Light: QColor("white"),
        QPalette.ColorRole.Midlight: QColor("#e0e7eb"), QPalette.ColorRole.Mid: QColor("#9db5bf"),
        QPalette.ColorRole.Dark: QColor("#5f7680"), QPalette.ColorRole.Shadow: QColor("#34505c"),
    }
    for role, colour in roles.items():
        palette.setColor(role, colour)
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText,
                 QPalette.ColorRole.HighlightedText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, disabled)
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, QColor("#eef2f4"))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, QColor("#e0e7eb"))
    return palette


def apply_light_theme(app):
    """Same light look in light and dark mode: Fusion style, light palette, one stylesheet for
    all windows, including menus, combo box lists, message boxes and dialogs without a parent."""
    if app.property("mpcncTheme"):
        return
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)  # Qt ≥ 6.8: do not follow the dark mode of the system
    except (AttributeError, TypeError):
        pass
    from .widgets import TipFilter
    app.setStyle("Fusion")
    app.setPalette(light_palette())
    app.setStyleSheet(CSS)
    app._wheel_guard = WheelGuard(app)
    app.installEventFilter(app._wheel_guard)
    app._tips = TipFilter(app)
    app.installEventFilter(app._tips)
    app.setProperty("mpcncTheme", True)
