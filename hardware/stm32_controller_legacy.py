# hardware/stm32_controller_legacy.py - ОБРАТНО СОВМЕСТИМАЯ ВЕРСИЯ
"""
Обёртка для Stm32ControllerService с сохранением старого API
Обеспечивает совместимость с debug_window.py, scan_engine.py и другими модулями
"""

import logging
from typing import Optional, Callable, Dict, Any
from .stm32_controller import Stm32ControllerService as NewControllerService, ControllerState

logger = logging.getLogger(__name__)

class Stm32ControllerService:
    """Обратно совместимая версия Stm32ControllerService"""
    
    def __init__(self):
        self._new_service = NewControllerService()
        
        # Старые callback атрибуты для совместимости
        self.on_connected = None
        self.on_disconnected = None
        self.on_error = None
        self.on_data_received = None
        self.on_calibration_done = None
        self.on_homing_done = None
        self.on_movement_done = None
        
        # Регистрируем обёртки для всех событий
        self._setup_legacy_callbacks()
    
    def _setup_legacy_callbacks(self):
        """Настраивает обёртки для старых callback'ов"""
        self._new_service.add_callback('on_connected', self._on_connected_wrapper)
        self._new_service.add_callback('on_disconnected', self._on_disconnected_wrapper)
        self._new_service.add_callback('on_error', self._on_error_wrapper)
        self._new_service.add_callback('on_data_received', self._on_data_received_wrapper)
        self._new_service.add_callback('on_calibration_done', self._on_calibration_done_wrapper)
        self._new_service.add_callback('on_homing_done', self._on_homing_done_wrapper)
        self._new_service.add_callback('on_movement_done', self._on_movement_done_wrapper)
    
    def _on_connected_wrapper(self, controller_id: str, firmware_version: str):
        """Обёртка для старого callback connected"""
        if self.on_connected and callable(self.on_connected):
            try:
                # Старый API мог принимать меньше параметров
                if self.on_connected.__code__.co_argcount >= 3:  # self + 2 параметра
                    self.on_connected(controller_id, firmware_version)
                else:
                    self.on_connected()
            except Exception as e:
                logger.error(f"Ошибка в callback on_connected: {e}")
    
    def _on_disconnected_wrapper(self):
        """Обёртка для старого callback disconnected"""
        if self.on_disconnected and callable(self.on_disconnected):
            try:
                self.on_disconnected()
            except Exception as e:
                logger.error(f"Ошибка в callback on_disconnected: {e}")
    
    def _on_error_wrapper(self, error_msg: str):
        """Обёртка для старого callback error"""
        if self.on_error and callable(self.on_error):
            try:
                self.on_error(error_msg)
            except Exception as e:
                logger.error(f"Ошибка в callback on_error: {e}")
    
    def _on_data_received_wrapper(self, data: str):
        """Обёртка для старого callback data_received"""
        if self.on_data_received and callable(self.on_data_received):
            try:
                self.on_data_received(data)
            except Exception as e:
                logger.error(f"Ошибка в callback on_data_received: {e}")
    
    def _on_calibration_done_wrapper(self):
        """Обёртка для старого callback calibration_done"""
        if self.on_calibration_done and callable(self.on_calibration_done):
            try:
                self.on_calibration_done()
            except Exception as e:
                logger.error(f"Ошибка в callback on_calibration_done: {e}")
    
    def _on_homing_done_wrapper(self, axis: str):
        """Обёртка для старого callback homing_done"""
        if self.on_homing_done and callable(self.on_homing_done):
            try:
                # Проверяем сигнатуру старого callback'а
                if self.on_homing_done.__code__.co_argcount >= 2:  # self + axis
                    self.on_homing_done(axis)
                else:
                    self.on_homing_done()
            except Exception as e:
                logger.error(f"Ошибка в callback on_homing_done: {e}")
    
    def _on_movement_done_wrapper(self):
        """Обёртка для старого callback movement_done"""
        if self.on_movement_done and callable(self.on_movement_done):
            try:
                self.on_movement_done()
            except Exception as e:
                logger.error(f"Ошибка в callback on_movement_done: {e}")
    
    # === СТАРЫЕ API МЕТОДЫ ===
    
    def connect(self, port: str, baud_rate: int = 115200, timeout: float = 2.0) -> bool:
        """Старый API подключения - без автоматического перебора скоростей"""
        return self._new_service.connect(port, baud_rate, timeout)
    
    def disconnect(self):
        """Отключение от контроллера"""
        return self._new_service.disconnect()
    
    def send_command(self, command: str) -> Optional[str]:
        """Отправка команды - старый API без wait_response"""
        return self._new_service.send_command(command, wait_response=False)
    
    def start_calibration(self) -> bool:
        """Запуск механической калибровки"""
        return self._new_service.start_calibration()
    
    def start_homing(self, axis: str) -> bool:
        """Запуск homing оси"""
        return self._new_service.start_homing(axis)
    
    def move_axis(self, x_steps: int = 0, y_steps: int = 0, theta_steps: int = 0) -> bool:
        """Перемещение осей"""
        return self._new_service.move_axis(x_steps, y_steps, theta_steps)
    
    def emergency_stop(self) -> bool:
        """Экстренная остановка"""
        return self._new_service.emergency_stop()
    
    def set_zero(self) -> bool:
        """Установка нуля координат"""
        return self._new_service.set_zero()
    
    def get_position(self) -> bool:
        """Запрос текущей позиции"""
        return self._new_service.get_position()
    
    def is_connected(self) -> bool:
        """Проверка подключения"""
        return self._new_service.is_connected()
    
    def get_available_ports(self) -> list:
        """Получение списка доступных портов"""
        return self._new_service.get_available_ports()
    
    # === ДОПОЛНИТЕЛЬНЫЕ МЕТОДЫ ДЛЯ СОВМЕСТИМОСТИ ===
    
    def get_controller_info(self) -> Dict[str, str]:
        """Получение информации о контроллере"""
        return self._new_service.get_controller_info()
    
    def get_state(self) -> str:
        """Получение состояния контроллера - возвращает строку для совместимости"""
        state = self._new_service.get_state()
        return state.value if isinstance(state, ControllerState) else str(state)
    
    # === НОВЫЕ МЕТОДЫ (доступны при необходимости) ===
    
    def connect_auto_baud(self, port: str, timeout: float = 5.0) -> bool:
        """Подключение с автоматическим перебором скоростей"""
        return self._new_service.connect(port, 115200, timeout)  # Новый API автоматически перебирает
    
    def change_baud_rate(self, new_baud_rate: int) -> bool:
        """Смена скорости соединения"""
        return self._new_service.change_baud_rate(new_baud_rate)
    
    def send_command_with_response(self, command: str, timeout: float = 5.0) -> Optional[str]:
        """Отправка команды с ожиданием ответа"""
        return self._new_service.send_command(command, wait_response=True, timeout=timeout)
    
    # === LEGACY СВОЙСТВА ===
    
    @property
    def controller_id(self) -> str:
        """ID контроллера - для совместимости"""
        info = self._new_service.get_controller_info()
        return info.get('id', '')
    
    @property
    def firmware_version(self) -> str:
        """Версия прошивки - для совместимости"""
        info = self._new_service.get_controller_info()
        return info.get('firmware', '')
    
    @property
    def current_baud_rate(self) -> int:
        """Текущая скорость соединения"""
        info = self._new_service.get_controller_info()
        return int(info.get('baud_rate', 115200))
    
    # === МЕТОДЫ ДЛЯ ОТЛАДКИ ===
    
    def send_raw_command(self, command: str):
        """Отправка сырой команды - для debug_window"""
        if hasattr(self._new_service, '_send_raw_command'):
            self._new_service._send_raw_command(command)
        else:
            self.send_command(command)
    
    def get_debug_info(self) -> Dict[str, Any]:
        """Получение отладочной информации"""
        return {
            'connected': self.is_connected(),
            'state': self.get_state(),
            'controller_id': self.controller_id,
            'firmware_version': self.firmware_version,
            'baud_rate': self.current_baud_rate,
            'available_ports': self.get_available_ports()
        }