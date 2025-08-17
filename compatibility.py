# utils/compatibility.py - УНИВЕРСАЛЬНАЯ СИСТЕМА СОВМЕСТИМОСТИ
"""
Универсальная система для обеспечения совместимости всех модулей
Автоматически выбирает правильные версии и адаптеры
"""

import sys
import logging
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

class CompatibilityManager:
    """Менеджер совместимости для автоматического выбора правильных модулей"""
    
    def __init__(self):
        self._module_cache = {}
        self._compatibility_mode = self._detect_compatibility_mode()
        
    def _detect_compatibility_mode(self) -> str:
        """Определяет режим совместимости"""
        try:
            # Проверяем наличие новых модулей
            from config.config_manager import ConfigManager
            from camera.camera_service import CameraService  
            from hardware.stm32_controller import Stm32ControllerService
            return "new"
        except ImportError:
            # Используем legacy режим
            return "legacy"
    
    def get_config_manager(self):
        """Возвращает правильную версию ConfigManager"""
        if self._compatibility_mode == "new":
            try:
                from config.config_manager_compatible import ConfigManager
                return ConfigManager
            except ImportError:
                from config.config_manager import ConfigManager
                return ConfigManager
        else:
            # Fallback на минимальную реализацию
            return self._create_minimal_config_manager()
    
    def get_camera_service(self):
        """Возвращает правильную версию CameraService"""
        if self._compatibility_mode == "new":
            try:
                from camera.camera_service_legacy import CameraService
                return CameraService
            except ImportError:
                from camera.camera_service import CameraService
                return CameraService
        else:
            return self._create_minimal_camera_service()
    
    def get_controller_service(self):
        """Возвращает правильную версию Stm32ControllerService"""
        if self._compatibility_mode == "new":
            try:
                from hardware.stm32_controller_legacy import Stm32ControllerService
                return Stm32ControllerService
            except ImportError:
                from hardware.stm32_controller import Stm32ControllerService
                return Stm32ControllerService
        else:
            return self._create_minimal_controller_service()
    
    def _create_minimal_config_manager(self):
        """Создает минимальную реализацию ConfigManager"""
        class MinimalConfigManager:
            def __init__(self, config_file_path=None):
                self.config_file_path = config_file_path or "config.json"
                self._config = None
            
            def load_config(self):
                if self._config is None:
                    self._config = self._create_default_config()
                return self._config
            
            def _create_default_config(self):
                # Минимальная конфигурация
                from types import SimpleNamespace
                return SimpleNamespace(
                    config_file_path=self.config_file_path,
                    controller_com_port="COM1",
                    controller_baud_rate=115200,
                    camera_xml_config="pi640_config.xml",
                    steppers=[]
                )
            
            @property
            def config(self):
                return self.load_config()
        
        return MinimalConfigManager
    
    def _create_minimal_camera_service(self):
        """Создает минимальную реализацию CameraService"""
        class MinimalCameraService:
            def __init__(self):
                self._connected = False
                
            def connect(self, config_path=None):
                logger.warning("Используется минимальная реализация CameraService")
                self._connected = True
                return True
                
            def disconnect(self):
                self._connected = False
                
            def is_connected(self):
                return self._connected
            
            def get_single_frame(self, timeout_ms=1000):
                import numpy as np
                return np.zeros((480, 640), dtype=np.uint16)  # Пустой кадр
                
            def get_min_max_temperature_in_roi(self, frame, roi=None):
                return (20.0, 25.0)  # Фиктивные температуры
        
        return MinimalCameraService
    
    def _create_minimal_controller_service(self):
        """Создает минимальную реализацию Stm32ControllerService"""
        class MinimalControllerService:
            def __init__(self):
                self._connected = False
                
            def connect(self, port, baud_rate=115200, timeout=2.0):
                logger.warning("Используется минимальная реализация Stm32ControllerService")
                self._connected = True
                return True
                
            def disconnect(self):
                self._connected = False
                
            def is_connected(self):
                return self._connected
            
            def get_available_ports(self):
                return ["COM1", "COM2", "COM3"]
            
            def send_command(self, command):
                logger.debug(f"Минимальная реализация: команда {command}")
                return "OK"
        
        return MinimalControllerService

# Глобальный экземпляр менеджера совместимости
_compatibility_manager = CompatibilityManager()

# Универсальные функции для получения правильных классов
def get_config_manager():
    """Возвращает правильную версию ConfigManager"""
    return _compatibility_manager.get_config_manager()

def get_camera_service():
    """Возвращает правильную версию CameraService"""
    return _compatibility_manager.get_camera_service()

def get_controller_service():
    """Возвращает правильную версию Stm32ControllerService"""
    return _compatibility_manager.get_controller_service()

def get_compatibility_mode():
    """Возвращает текущий режим совместимости"""
    return _compatibility_manager._compatibility_mode

def log_compatibility_info():
    """Логирует информацию о совместимости"""
    mode = get_compatibility_mode()
    logger.info(f"Режим совместимости: {mode}")
    
    if mode == "legacy":
        logger.warning("Используются минимальные реализации некоторых модулей")
        logger.warning("Рекомендуется обновить модули для полной функциональности")

# Функция инициализации для использования в main.py
def initialize_compatibility():
    """Инициализация системы совместимости"""
    log_compatibility_info()
    
    # Проверяем критические зависимости
    try:
        import PyQt5
        logger.info("PyQt5 доступен")
    except ImportError:
        logger.error("PyQt5 не найден - GUI не будет работать")
    
    try:
        import serial
        logger.info("pySerial доступен")
    except ImportError:
        logger.warning("pySerial не найден - работа с контроллером ограничена")
    
    try:
        import numpy
        logger.info("NumPy доступен")
    except ImportError:
        logger.error("NumPy не найден - обработка изображений не будет работать")
    
    return _compatibility_manager