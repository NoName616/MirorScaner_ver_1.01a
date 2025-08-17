# camera/camera_service_legacy.py - ОБРАТНО СОВМЕСТИМАЯ ВЕРСИЯ
"""
Обёртка для CameraService с сохранением старого API
Обеспечивает совместимость с debug_window.py и другими модулями
"""

import logging
from typing import Optional, Tuple, Callable
from .camera_service import CameraService as NewCameraService
import numpy as np

logger = logging.getLogger(__name__)

class CameraService:
    """Обратно совместимая версия CameraService"""
    
    def __init__(self):
        self._new_service = NewCameraService()
        
        # Старые атрибуты для совместимости
        self.on_frame_ready = None
        self.on_error = None
        
        # Настраиваем callback'и
        self._new_service.set_callbacks(
            frame_callback=self._on_frame_ready_wrapper,
            error_callback=self._on_error_wrapper
        )
    
    def _on_frame_ready_wrapper(self, frame):
        """Обёртка для старого callback frame_ready"""
        if self.on_frame_ready and callable(self.on_frame_ready):
            try:
                self.on_frame_ready(frame)
            except Exception as e:
                logger.error(f"Ошибка в callback on_frame_ready: {e}")
    
    def _on_error_wrapper(self, error_msg):
        """Обёртка для старого callback error"""
        if self.on_error and callable(self.on_error):
            try:
                self.on_error(error_msg)
            except Exception as e:
                logger.error(f"Ошибка в callback on_error: {e}")
    
    def connect(self, config_path: Optional[str] = None) -> bool:
        """Старый API подключения - без dll_paths"""
        try:
            # Используем новый API с дефолтными параметрами
            return self._new_service.connect(config_path=config_path)
        except Exception as e:
            logger.error(f"Ошибка подключения камеры (legacy): {e}")
            return False
    
    def disconnect(self):
        """Отключение камеры"""
        return self._new_service.disconnect()
    
    def get_single_frame(self, timeout_ms: int = 1000) -> Optional[np.ndarray]:
        """Получение одного кадра - старый API"""
        return self._new_service.get_single_frame(timeout_ms)
    
    def get_min_max_temperature_in_roi(self, frame: np.ndarray, roi=None) -> Tuple[float, float]:
        """Старый API для получения температур - без типизации ROI"""
        if roi is not None and not isinstance(roi, tuple):
            # Конвертируем старый формат ROI если нужно
            try:
                if hasattr(roi, 'x') and hasattr(roi, 'y') and hasattr(roi, 'width') and hasattr(roi, 'height'):
                    roi = (roi.x, roi.y, roi.width, roi.height)
                elif isinstance(roi, list) and len(roi) >= 4:
                    roi = tuple(roi[:4])
            except Exception as e:
                logger.warning(f"Не удалось конвертировать ROI: {e}")
                roi = None
        
        return self._new_service.get_min_max_temperature_in_roi(frame, roi)
    
    def start_live_view(self, frame_callback=None):
        """Запуск live view - старый API"""
        if frame_callback:
            self.on_frame_ready = frame_callback
        return self._new_service.start_live_view(self._on_frame_ready_wrapper)
    
    def stop_live_view(self):
        """Остановка live view"""
        return self._new_service.stop_live_view()
    
    def is_connected(self) -> bool:
        """Проверка подключения"""
        return self._new_service.is_connected()
    
    # Новые методы - доступны если нужны
    def set_analysis_mode(self, mode: str):
        """Установка режима анализа: 'fast' или 'precise'"""
        return self._new_service.set_analysis_mode(mode)
    
    def get_frame_with_mode(self, timeout_ms: int = 1000) -> Optional[np.ndarray]:
        """Получение кадра с учётом режима анализа"""
        return self._new_service.get_frame_with_mode(timeout_ms)
    
    # Дополнительные методы для совместимости
    def get_chip_temperature(self) -> Optional[float]:
        """Получение температуры чипа камеры"""
        if hasattr(self._new_service, '_wrapper') and self._new_service._wrapper:
            return self._new_service._wrapper.get_chip_temperature()
        return None
    
    def set_emissivity(self, emissivity: float) -> bool:
        """Установка эмиссивности"""
        if hasattr(self._new_service, '_wrapper') and self._new_service._wrapper:
            return self._new_service._wrapper.set_emissivity(emissivity)
        return False
    
    def set_ambient_temp(self, temp: float) -> bool:
        """Установка температуры окружения"""
        if hasattr(self._new_service, '_wrapper') and self._new_service._wrapper:
            return self._new_service._wrapper.set_ambient_temp(temp)
        return False
    
    def get_frame_size(self) -> Tuple[int, int]:
        """Получение размера кадра"""
        if hasattr(self._new_service, '_wrapper') and self._new_service._wrapper:
            return self._new_service._wrapper.get_frame_size()
        return (640, 480)  # Дефолт для PI 640