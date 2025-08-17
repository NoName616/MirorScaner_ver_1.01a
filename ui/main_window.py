# src/ui/main_window.py — основной файл главного окна MirrorScan (унифицированная версия)

import logging
from typing import Optional
from pathlib import Path

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QDoubleSpinBox, QSpinBox, QComboBox,
    QTextEdit, QProgressBar, QAction, QFileDialog, QMessageBox,
    QGroupBox, QSplitter
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal

from ..config.config_manager import ConfigManager
from ..config.config_model import AppConfig, OutputFormat
from ..hardware.stm32_controller import Stm32ControllerService
from ..camera.camera_service import CameraService
from ..scan.scan_engine import ScanEngine
from ..plotting.chart_controller import ChartController
from .calibration_window import CalibrationWindow
from .debug_window import DebugWindow
from .config_editor import ConfigEditor

logger = logging.getLogger(__name__)


class StatusIndicator(QLabel):
    def __init__(self, text: str = "Отключен"):
        super().__init__(text)
        self.setMinimumWidth(90)
        self.setAlignment(Qt.AlignCenter)
        self._update_style("#5c1a1a", "#f44336")

    def _update_style(self, bg: str, fg: str):
        self.setStyleSheet(f"background:{bg};color:{fg};border:1px solid #555;padding:2px 8px;font-weight:bold;border-radius:3px;")

    def set_connected(self):
        self.setText("Подключен")
        self._update_style("#2d5016", "#4caf50")

    def set_disconnected(self):
        self.setText("Отключен")
        self._update_style("#5c1a1a", "#f44336")

    def set_busy(self):
        self.setText("Занят")
        self._update_style("#5c4a1a", "#ff9800")


class Main(QMainWindow):
    controller_status_changed = pyqtSignal(str)
    camera_status_changed = pyqtSignal(str)
    scan_progress_changed = pyqtSignal(int)
    scan_status_changed = pyqtSignal(str)

    def __init__(self, cfg_mgr: ConfigManager, camera_service: Optional[CameraService] = None,
                 controller_service: Optional[Stm32ControllerService] = None):
        super().__init__()
        self.config_manager = cfg_mgr
        self.camera_service = camera_service
        self.controller_service = controller_service
        self.scan_engine: Optional[ScanEngine] = None
        self.chart_controller: Optional[ChartController] = None
        self.calibration_window: Optional[CalibrationWindow] = None
        self.debug_window: Optional[DebugWindow] = None
        self.config_editor: Optional[ConfigEditor] = None
        self.is_scanning = False
        self.config = self.config_manager.load_config()

        self._build_ui()
        self._connect_signals()
        self._load_defaults()
        self._init_timers()
        self.setStyleSheet(self._load_qss())

    def _load_qss(self):
        try:
            qss_path = Path(__file__).parent / "style.qss"
            if qss_path.exists():
                with open(qss_path, "r", encoding="utf-8") as f:
                    return f.read()
        except Exception as e:
            logger.warning(f"Не удалось загрузить тему: {e}")
        return ""

    def _build_ui(self):
        self.setWindowTitle("MirrorScan – температурный сканер зеркал")
        self.resize(self.config.window_width, self.config.window_height)
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        # LEFT PANEL
        left = self._create_control_panel()
        main_layout.addWidget(left)

        # RIGHT PANEL (график)
        splitter = QSplitter(Qt.Horizontal)
        chart = self._create_chart_panel()
        splitter.addWidget(chart)
        splitter.setSizes([400, 800])
        main_layout.addWidget(splitter)

        self._create_menus()
        self.statusBar().showMessage("Готов к работе")

    def _create_control_panel(self):
        panel = QWidget()
        panel.setMaximumWidth(420)
        vbox = QVBoxLayout(panel)

        # HARDWARE
        hw_box = QGroupBox("Подключение оборудования")
        grid = QGridLayout(hw_box)
        grid.addWidget(QLabel("Контроллер:"), 0, 0)
        self.btn_ctrl = QPushButton("Подключить")
        self.ind_ctrl = StatusIndicator()
        grid.addWidget(self.btn_ctrl, 0, 1)
        grid.addWidget(self.ind_ctrl, 0, 2)

        grid.addWidget(QLabel("Камера:"), 1, 0)
        self.btn_cam = QPushButton("Подключить")
        self.ind_cam = StatusIndicator()
        grid.addWidget(self.btn_cam, 1, 1)
        grid.addWidget(self.ind_cam, 1, 2)
        vbox.addWidget(hw_box)

        # CALIBRATION
        cal_box = QGroupBox("Калибровка")
        vb = QVBoxLayout(cal_box)
        self.btn_mcal = QPushButton("Механическая калибровка")
        self.btn_ccal = QPushButton("Калибровка камеры")
        vb.addWidget(self.btn_mcal)
        vb.addWidget(self.btn_ccal)
        vbox.addWidget(cal_box)

        # SCAN PARAMS
        scan_box = QGroupBox("Параметры сканирования")
        sg = QGridLayout(scan_box)
        sg.addWidget(QLabel("Радиус (мм):"), 0, 0)
        self.spin_radius = QDoubleSpinBox(); self.spin_radius.setRange(1, 200); self.spin_radius.setDecimals(1)
        sg.addWidget(self.spin_radius, 0, 1)

        sg.addWidget(QLabel("Шаг радиуса (мм):"), 1, 0)
        self.spin_rstep = QDoubleSpinBox(); self.spin_rstep.setRange(0.1, 10); self.spin_rstep.setDecimals(1)
        sg.addWidget(self.spin_rstep, 1, 1)

        sg.addWidget(QLabel("Шаг дуги (мм):"), 2, 0)
        self.spin_astep = QDoubleSpinBox(); self.spin_astep.setRange(0.1, 10); self.spin_astep.setDecimals(1)
        sg.addWidget(self.spin_astep, 2, 1)

        sg.addWidget(QLabel("Угол (°):"), 3, 0)
        self.spin_angle = QDoubleSpinBox(); self.spin_angle.setRange(1, 360); self.spin_angle.setDecimals(1)
        sg.addWidget(self.spin_angle, 3, 1)

        sg.addWidget(QLabel("Задержка (мс):"), 4, 0)
        self.spin_delay = QSpinBox(); self.spin_delay.setRange(100, 10000); self.spin_delay.setSingleStep(100)
        sg.addWidget(self.spin_delay, 4, 1)

        sg.addWidget(QLabel("Формат:"), 5, 0)
        self.combo_fmt = QComboBox(); self.combo_fmt.addItems([e.value.upper() for e in OutputFormat])
        sg.addWidget(self.combo_fmt, 5, 1)
        vbox.addWidget(scan_box)

        # CONTROL
        ctl_box = QGroupBox("Управление сканированием")
        vb2 = QVBoxLayout(ctl_box)
        self.btn_scan = QPushButton("Старт сканирования"); self.btn_scan.setEnabled(False)
        self.btn_stop = QPushButton("Стоп"); self.btn_stop.setEnabled(False)
        self.prg = QProgressBar()
        vb2.addWidget(self.btn_scan)
        vb2.addWidget(self.btn_stop)
        vb2.addWidget(self.prg)
        vbox.addWidget(ctl_box)

        # LOG
        log_box = QGroupBox("Журнал событий")
        vb3 = QVBoxLayout(log_box)
        self.txt_log = QTextEdit(); self.txt_log.setReadOnly(True); self.txt_log.setMaximumHeight(160)
        vb3.addWidget(self.txt_log)
        vbox.addWidget(log_box)

        vbox.addStretch()
        return panel

    def _create_chart_panel(self):
        panel = QWidget()
        v = QVBoxLayout(panel)
        title = QLabel("Температурное распределение"); title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:16px;font-weight:bold;margin:6px;")
        v.addWidget(title)
        chart_w = QWidget(); chart_w.setStyleSheet("background:#2b2b2b;border:1px solid #555;")
        chart_w.setMinimumSize(600, 400)
        v.addWidget(chart_w)
        self.chart_controller = ChartController(); self.chart_controller.setup_chart_widget(chart_w)
        return panel

    def _create_menus(self):
        bar = self.menuBar()
        m_file = bar.addMenu("Файл")
        act_open = QAction("Открыть конфигурацию...", self); act_open.triggered.connect(self._on_open_config)
        act_save = QAction("Сохранить конфигурацию", self); act_save.triggered.connect(self._on_save_config)
        act_sas  = QAction("Сохранить конфигурацию как...", self); act_sas.triggered.connect(self._on_save_config_as)
        m_file.addActions([act_open, act_save, act_sas]); m_file.addSeparator(); m_file.addAction("Выход", self.close)

        m_tools = bar.addMenu("Инструменты")
        m_tools.addAction("Отладка", self._on_open_debug)
        m_tools.addAction("Редактор конфигурации", self._on_open_cfg_editor)
        bar.addMenu("Справка").addAction("О программе", self._on_about)

    def _connect_signals(self):
        self.btn_ctrl.clicked.connect(self._on_controller)
        self.btn_cam.clicked.connect(self._on_camera)
        self.btn_mcal.clicked.connect(self._on_mech_cal)
        self.btn_ccal.clicked.connect(self._on_cam_cal)
        self.btn_scan.clicked.connect(self._on_scan)
        self.btn_stop.clicked.connect(self._on_stop)
        self.controller_status_changed.connect(self._update_ctrl_status)
        self.camera_status_changed.connect(self._update_cam_status)
        self.scan_progress_changed.connect(self.prg.setValue)

    def _load_defaults(self):
        self.spin_radius.setValue(self.config.default_radius_mm)
        self.spin_rstep.setValue(self.config.default_radial_step_mm)
        self.spin_astep.setValue(self.config.default_arc_step_mm)
        self.spin_angle.setValue(self.config.default_angle_deg)
        self.spin_delay.setValue(self.config.default_delay_ms)
        self.combo_fmt.setCurrentText(OutputFormat.CSV.value.upper())

    def _init_timers(self):
        self.timer = QTimer(self); self.timer.timeout.connect(self._update_hw); self.timer.start(1000)

    def _on_controller(self):
        if not self.controller_service:
            QMessageBox.warning(self, "Контроллер", "Сервис контроллера не инициализирован")
            return
        if self.controller_service.is_connected():
            self.controller_service.disconnect()
        else:
            if not self.controller_service.connect(self.config.controller_com_port, self.config.controller_baud_rate):
                QMessageBox.critical(self, "Контроллер", "Не удалось подключить контроллер")

    def _on_camera(self):
        if not self.camera_service:
            QMessageBox.warning(self, "Камера", "Сервис камеры не инициализирован")
            return
        if self.camera_service.is_connected():
            self.camera_service.disconnect()
        else:
            xml_path = self.config.get_effective_camera_xml_path()
            if not self.camera_service.connect(str(xml_path) if xml_path else None):
                QMessageBox.critical(self, "Камера", "Не удалось подключить камеру")

    def _on_mech_cal(self):
        QMessageBox.information(self, "Калибровка", "Механическая калибровка пока не реализована")

    def _on_cam_cal(self):
        if not self.calibration_window:
            self.calibration_window = CalibrationWindow(self.camera_service, self.config_manager)
        self.calibration_window.show()

    def _on_scan(self):
        if self.is_scanning:
            return
        self.is_scanning = True
        self.btn_scan.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.prg.setValue(0)
        params = {
            "radius": self.spin_radius.value(),
            "r_step": self.spin_rstep.value(),
            "a_step": self.spin_astep.value(),
            "angle": self.spin_angle.value(),
            "delay": self.spin_delay.value(),
            "fmt": self.combo_fmt.currentText().lower()
        }
        self.scan_engine = ScanEngine(
            self.camera_service, self.controller_service, params,
            self.scan_progress_changed.emit, self._on_scan_finished
        )
        self.scan_engine.start()

    def _on_stop(self):
        if self.scan_engine:
            self.scan_engine.stop()
        self._on_scan_finished()

    def _on_scan_finished(self):
        self.is_scanning = False
        self.btn_stop.setEnabled(False)
        self._update_hw()

    def _on_open_config(self):
        fp, _ = QFileDialog.getOpenFileName(self, "Открыть конфигурацию", "", "JSON (*.json)")
        if fp:
            cfg = ConfigManager.load(fp)
            self.config_manager._config = cfg; self.config = cfg
            self._load_defaults(); self.statusBar().showMessage(f"Загружено: {Path(fp).name}")

    def _on_save_config(self):
        self.config_manager.save_config(self.config)
        self.statusBar().showMessage("Конфигурация сохранена")

    def _on_save_config_as(self):
        fp, _ = QFileDialog.getSaveFileName(self, "Сохранить как", "config.json", "JSON (*.json)")
        if fp:
            self.config.config_file_path = fp
            self.config_manager.save_config(self.config)
            self.statusBar().showMessage(f"Сохранено: {Path(fp).name}")

    def _on_open_debug(self):
        if not self.debug_window:
            self.debug_window = DebugWindow(self.camera_service, self.controller_service)
        self.debug_window.show()

    def _on_open_cfg_editor(self):
        if not self.config_editor:
            self.config_editor = ConfigEditor(self.config_manager)
        self.config_editor.show()

    def _on_about(self):
        QMessageBox.about(self, "О программе", "MirrorScan v1.00\nАвтоматизированная система температурного сканирования.")

    def _update_hw(self):
        self._update_ctrl_status("connected" if (self.controller_service and self.controller_service.is_connected()) else "disconnected")
        self._update_cam_status("connected" if (self.camera_service and self.camera_service.is_connected()) else "disconnected")
        ready = all([self.ind_cam.text()=="Подключен", self.ind_ctrl.text()=="Подключен", not self.is_scanning])
        self.btn_scan.setEnabled(ready)
        self.btn_scan.setText("Старт сканирования" if ready else ("Сканирование..." if self.is_scanning else "Не готов"))

    def _update_ctrl_status(self, st: str):
        if st == "connected":
            self.ind_ctrl.set_connected(); self.btn_ctrl.setText("Отключить")
        else:
            self.ind_ctrl.set_disconnected(); self.btn_ctrl.setText("Подключить")

    def _update_cam_status(self, st: str):
        if st == "connected":
            self.ind_cam.set_connected(); self.btn_cam.setText("Отключить")
        else:
            self.ind_cam.set_disconnected(); self.btn_cam.setText("Подключить")

    def log(self, msg: str):
        self.txt_log.append(msg)
        self.txt_log.ensureCursorVisible()
