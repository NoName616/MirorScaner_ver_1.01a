# ui/main_window.py – минимальные правки для лучшего UX
from PyQt5 import QtWidgets, QtGui, QtCore
from pathlib import Path
from ..config.config_manager import ConfigManager
from ..utils.logger import logger

class MainWindow(QtWidgets.QMainWindow):
    """Главное окно MirrorScan с лёгким facelift"""

    def __init__(self, cfg_manager: ConfigManager):
        super().__init__()
        self.cfg_manager = cfg_manager
        self.setWindowTitle("MirrorScan")
        self.resize(1100, 720)
        self.setMinimumSize(1000, 600)
        
        # Загружаем QSS
        self._apply_dark_theme()
        
        # Создаём UI
        self._init_ui()

    def _apply_dark_theme(self):
        try:
            qss_path = Path(__file__).parent / "style.qss"
            if qss_path.exists():
                with open(qss_path, "r", encoding="utf-8") as f:
                    self.setStyleSheet(f.read())
        except Exception as e:
            logger.warning(f"Не удалось применить тему: {e}")

    def _init_ui(self):
        central = QtWidgets.QWidget(self)
        layout = QtWidgets.QVBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Заголовок
        title = QtWidgets.QLabel("MirrorScan – температурный сканер зеркал", self, objectName="titleLabel")
        layout.addWidget(title)

        # Группы параметров в QSplitter – чтобы пользователь мог менять ширину панелей
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal, self)
        layout.addWidget(splitter, 1)

        # Левая панель – параметры сканирования
        left_panel = QtWidgets.QFrame(splitter)
        left_panel.setMinimumWidth(250)
        form = QtWidgets.QFormLayout(left_panel)
        form.setSpacing(4)

        self.radiusSpin = QtWidgets.QDoubleSpinBox(left_panel)
        self.radiusSpin.setRange(1, 500)
        self.radiusSpin.setSuffix(" мм")
        form.addRow("Радиус образца:", self.radiusSpin)

        self.radialStepSpin = QtWidgets.QDoubleSpinBox(left_panel)
        self.radialStepSpin.setRange(0.01, 10)
        self.radialStepSpin.setSuffix(" мм")
        form.addRow("Шаг по радиусу:", self.radialStepSpin)

        self.arcStepSpin = QtWidgets.QDoubleSpinBox(left_panel)
        self.arcStepSpin.setRange(0.01, 10)
        self.arcStepSpin.setSuffix(" мм")
        form.addRow("Шаг по дуге:", self.arcStepSpin)

        self.angleSpin = QtWidgets.QSpinBox(left_panel)
        self.angleSpin.setRange(1, 360)
        self.angleSpin.setSuffix(" °")
        form.addRow("Угол сканирования:", self.angleSpin)

        self.delaySpin = QtWidgets.QSpinBox(left_panel)
        self.delaySpin.setRange(0, 10000)
        self.delaySpin.setSuffix(" мс")
        form.addRow("Задержка точек:", self.delaySpin)

        # Кнопки управления
        btnLayout = QtWidgets.QHBoxLayout()
        self.startBtn = QtWidgets.QPushButton("Старт")
        self.stopBtn = QtWidgets.QPushButton("Стоп")
        self.stopBtn.setEnabled(False)
        btnLayout.addWidget(self.startBtn)
        btnLayout.addWidget(self.stopBtn)
        form.addRow(btnLayout)

        # Правая панель – график (заглушка виджета)
        right_panel = QtWidgets.QFrame(splitter)
        right_layout = QtWidgets.QVBoxLayout(right_panel)
        self.plotLabel = QtWidgets.QLabel("График распределения появится здесь", right_panel)
        self.plotLabel.setAlignment(QtCore.Qt.AlignCenter)
        right_layout.addWidget(self.plotLabel)

        # StatusBar
        self.statusBar().showMessage("Готов")

        self.setCentralWidget(central)

        # Подключаем слоты
        self.startBtn.clicked.connect(self._on_start_clicked)
        self.stopBtn.clicked.connect(self._on_stop_clicked)

    # ----- слоты -----
    def _on_start_clicked(self):
        # (Вызов движка сканирования опущен)  
        self.startBtn.setEnabled(False)
        self.stopBtn.setEnabled(True)
        self.statusBar().showMessage("Сканирование запущено…")

    def _on_stop_clicked(self):
        # (Остановка движка)  
        self.stopBtn.setEnabled(False)
        self.startBtn.setEnabled(True)
        self.statusBar().showMessage("Сканирование остановлено")