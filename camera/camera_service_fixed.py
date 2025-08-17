# camera/camera_service.py - ИСПРАВЛЕННАЯ ВЕРСИЯ
import logging
import time
import threading
import numpy as np
from typing import Optional, Tuple, List
from pathlib import Path

from .optris_wrapper import OptrisWrapper
from ..utils.exceptions import CameraException

logger = logging.getLogger(__name__)

class CameraService:
    """Сервис для работы с камерой Optris PI 640 - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
    
    def __init__(self):
        self._wrapper: Optional[OptrisWrapper] = None
        self._is_initialized = False
        self._is_live_view_running = False
        self._grab_thread: Optional[threading.Thread] = None
        self._frame_callback = None
        self._error_callback = None
        
        # Исправление: Добавляем буферизацию кадров для стабильности
        self._frame_buffer = []
        self._max_buffer_size = 5
        self._last_frame_time = 0
        self._frame_timeout = 10.0  # секунд
        
        # Новое: Режимы анализа изображения 
        self.analysis_mode = "fast"  # "fast" или "precise"
        self._frame_average_buffer = []
        self._max_average_frames = 10
        
    def connect(self, config_path: Optional[str] = None, dll_paths: Optional[List[str]] = None) -> bool:
        """
        Подключение к камере с улучшенной обработкой ошибок
        
        Args:
            config_path: Путь к XML конфигурации
            dll_paths: Список путей для поиска DLL
            
        Returns:
            bool: True если подключение успешно
        """
        try:
            logger.info("Начинаем подключение к камере Optris PI 640")
            
            # Создаем wrapper
            if dll_paths:
                self._wrapper = OptrisWrapper(dll_paths=dll_paths)
            else:
                self._wrapper = OptrisWrapper()
            
            # Исправление: Проверяем все возможные пути к XML
            xml_path = self._find_config_xml(config_path)
            if xml_path:
                logger.info(f"Используем XML конфигурацию: {xml_path}")
            else:
                logger.warning("XML конфигурация не найдена, пробуем без неё")
            
            # Инициализируем камеру
            success = self._wrapper.initialize(xml_path)
            if not success:
                raise CameraException("Не удалось инициализировать камеру")
            
            # Применяем настройки калибровки
            self._apply_calibration_settings()
            
            # Проверяем работоспособность
            if not self._test_camera_connection():
                raise CameraException("Камера не отвечает на тестовые запросы")
            
            self._is_initialized = True
            logger.info("Камера успешно подключена")
            
            # Получаем информацию о камере
            self._log_camera_info()
            
            return True
            
        except Exception as e:
            logger.error(f"Ошибка подключения к камере: {e}")
            self._cleanup()
            if self._error_callback:
                self._error_callback(f"Ошибка подключения к камере: {e}")
            return False
    
    def _find_config_xml(self, config_path: Optional[str]) -> Optional[str]:
        """Находит путь к XML конфигурации"""
        if config_path and Path(config_path).exists():
            return config_path
        
        # Пробуем стандартные пути
        possible_paths = [
            "pi640_config.xml",
            "config/pi640_config.xml", 
            "../pi640_config.xml",
            Path(__file__).parent.parent.parent / "pi640_config.xml"
        ]
        
        # Для PyInstaller
        import sys
        if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
            possible_paths.insert(0, str(Path(sys._MEIPASS) / "pi640_config.xml"))
            
        for path in possible_paths:
            if Path(path).exists():
                return str(Path(path).resolve())
                
        return None
    
    def _test_camera_connection(self) -> bool:
        """Тестирует соединение с камерой"""
        try:
            # Пробуем получить кадр
            test_frame = self.get_single_frame(timeout_ms=2000)
            if test_frame is None:
                logger.error("Не удалось получить тестовый кадр")
                return False
                
            # Проверяем размер кадра
            if test_frame.size == 0:
                logger.error("Получен пустой кадр")
                return False
                
            logger.info(f"Тестовый кадр получен, размер: {test_frame.shape}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка тестирования камеры: {e}")
            return False
    
    def _apply_calibration_settings(self):
        """Применяет настройки калибровки"""
        try:
            if not self._wrapper:
                return
                
            # Устанавливаем эмиссивность
            if not self._wrapper.set_emissivity(0.95):
                logger.warning("Не удалось установить эмиссивность")
                
            # Устанавливаем температуру окружения  
            if not self._wrapper.set_ambient_temp(23.0):
                logger.warning("Не удалось установить температуру окружения")
                
            # Устанавливаем режим высокой точности
            if not self._wrapper.set_high_precision_mode(False):
                logger.warning("Не удалось установить режим точности")
                
        except Exception as e:
            logger.warning(f"Ошибка применения настроек калибровки: {e}")
    
    def _log_camera_info(self):
        """Логирует информацию о камере"""
        try:
            if not self._wrapper:
                return
                
            # Получаем разрешение
            width, height = self._wrapper.get_frame_size()
            logger.info(f"Разрешение камеры: {width}x{height}")
            
            # Получаем температуру чипа
            chip_temp = self._wrapper.get_chip_temperature()
            if chip_temp is not None:
                logger.info(f"Температура чипа: {chip_temp}°C")
                
        except Exception as e:
            logger.warning(f"Не удалось получить информацию о камере: {e}")
    
    def disconnect(self):
        """Отключение от камеры"""
        try:
            logger.info("Отключение от камеры")
            
            # Останавливаем live view
            self.stop_live_view()
            
            # Очищаем буферы
            self._frame_buffer.clear()
            self._frame_average_buffer.clear()
            
            # Освобождаем ресурсы
            self._cleanup()
            
            logger.info("Камера отключена")
            
        except Exception as e:
            logger.error(f"Ошибка отключения камеры: {e}")
    
    def _cleanup(self):
        """Очищает ресурсы"""
        try:
            if self._wrapper:
                self._wrapper.release()
                self._wrapper = None
                
            self._is_initialized = False
            
        except Exception as e:
            logger.error(f"Ошибка очистки ресурсов камеры: {e}")
    
    def get_single_frame(self, timeout_ms: int = 1000) -> Optional[np.ndarray]:
        """
        Получает один кадр с камеры
        
        Args:
            timeout_ms: Таймаут в миллисекундах
            
        Returns:
            np.ndarray или None: Массив температур или None при ошибке
        """
        if not self._is_initialized or not self._wrapper:
            logger.error("Камера не инициализирована")
            return None
            
        try:
            frame = self._wrapper.get_frame(timeout_ms)
            
            if frame is not None:
                # Исправление: Добавляем валидацию кадра
                if self._validate_frame(frame):
                    self._last_frame_time = time.time()
                    
                    # Добавляем в буфер для усреднения
                    if self.analysis_mode == "precise":
                        self._add_frame_to_average_buffer(frame)
                        
                    return frame
                else:
                    logger.warning("Получен невалидный кадр")
                    return None
            else:
                logger.warning(f"Не удалось получить кадр за {timeout_ms}мс")
                return None
                
        except Exception as e:
            logger.error(f"Ошибка получения кадра: {e}")
            return None
    
    def _validate_frame(self, frame: np.ndarray) -> bool:
        """Проверяет валидность кадра"""
        try:
            if frame is None or frame.size == 0:
                return False
                
            # Проверяем ожидаемый размер (640x480 для PI 640)
            if frame.shape != (480, 640):
                logger.warning(f"Неожиданный размер кадра: {frame.shape}")
                
            # Проверяем диапазон температур (разумные значения)
            min_val, max_val = np.min(frame), np.max(frame)
            if min_val == max_val:
                logger.warning("Кадр содержит одинаковые значения")
                return False
                
            if max_val > 65535 or min_val < 0:  # 16-битные значения
                logger.warning(f"Значения вне ожидаемого диапазона: {min_val}-{max_val}")
                
            return True
            
        except Exception as e:
            logger.error(f"Ошибка валидации кадра: {e}")
            return False
    
    def _add_frame_to_average_buffer(self, frame: np.ndarray):
        """Добавляет кадр в буфер для усреднения"""
        self._frame_average_buffer.append(frame.copy())
        
        # Ограничиваем размер буфера
        if len(self._frame_average_buffer) > self._max_average_frames:
            self._frame_average_buffer.pop(0)
    
    def get_averaged_frame(self) -> Optional[np.ndarray]:
        """Возвращает усредненный кадр"""
        if not self._frame_average_buffer:
            return self.get_single_frame()
            
        try:
            # Усредняем кадры
            averaged = np.mean(self._frame_average_buffer, axis=0, dtype=np.float32)
            return averaged.astype(np.uint16)
            
        except Exception as e:
            logger.error(f"Ошибка усреднения кадров: {e}")
            return None
    
    def get_min_max_temperature_in_roi(self, frame: np.ndarray, roi: Optional[Tuple[int, int, int, int]] = None) -> Tuple[float, float]:
        """
        Получает минимальную и максимальную температуру в области интереса
        
        Args:
            frame: Кадр с температурами
            roi: Область интереса (x, y, width, height) или None для всего кадра
            
        Returns:
            Tuple[float, float]: (min_temp, max_temp)
        """
        try:
            if frame is None or frame.size == 0:
                logger.warning("Передан пустой кадр")
                return (0.0, 0.0)
            
            # Выделяем область интереса
            if roi is not None:
                x, y, w, h = roi
                # Проверяем границы
                x = max(0, min(x, frame.shape[1] - 1))
                y = max(0, min(y, frame.shape[0] - 1))
                w = max(1, min(w, frame.shape[1] - x))
                h = max(1, min(h, frame.shape[0] - y))
                
                roi_frame = frame[y:y+h, x:x+w]
            else:
                roi_frame = frame
            
            if roi_frame.size == 0:
                return (0.0, 0.0)
                
            # Вычисляем мин/макс
            min_temp = float(np.min(roi_frame))
            max_temp = float(np.max(roi_frame))
            
            # Конвертируем в градусы Цельсия (если нужно)
            # ADU -> °C коэффициент зависит от калибровки камеры
            min_temp_celsius = self.adu_to_celsius(min_temp)
            max_temp_celsius = self.adu_to_celsius(max_temp)
            
            return (min_temp_celsius, max_temp_celsius)
            
        except Exception as e:
            logger.error(f"Ошибка вычисления мин/макс температуры: {e}")
            return (0.0, 0.0)
    
    def adu_to_celsius(self, adu_value: float) -> float:
        """Конвертирует значения ADU в градусы Цельсия"""
        # Это зависит от калибровки конкретной камеры
        # Для PI 640 обычно: 1 ADU = 0.01°C
        return adu_value * 0.01
    
    def start_live_view(self, frame_callback=None):
        """Запускает режим живого просмотра"""
        if not self._is_initialized:
            logger.error("Камера не инициализирована")
            return False
            
        if self._is_live_view_running:
            logger.warning("Live view уже запущен")
            return True
            
        try:
            self._frame_callback = frame_callback
            self._is_live_view_running = True
            
            # Запускаем поток захвата
            self._grab_thread = threading.Thread(target=self._grab_loop, daemon=True)
            self._grab_thread.start()
            
            logger.info("Live view запущен")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка запуска live view: {e}")
            return False
    
    def stop_live_view(self):
        """Останавливает режим живого просмотра"""
        if not self._is_live_view_running:
            return
            
        try:
            self._is_live_view_running = False
            
            # Ждем завершения потока
            if self._grab_thread and self._grab_thread.is_alive():
                self._grab_thread.join(timeout=2.0)
                
            logger.info("Live view остановлен")
            
        except Exception as e:
            logger.error(f"Ошибка остановки live view: {e}")
    
    def _grab_loop(self):
        """Цикл захвата кадров для live view"""
        logger.info("Запущен цикл захвата кадров")
        
        while self._is_live_view_running:
            try:
                # Получаем кадр
                frame = self.get_single_frame(timeout_ms=500)
                
                if frame is not None:
                    # Вызываем callback если он есть
                    if self._frame_callback:
                        self._frame_callback(frame)
                        
                    # Добавляем небольшую задержку
                    time.sleep(0.1)
                else:
                    # Увеличиваем задержку при ошибке
                    time.sleep(0.5)
                    
            except Exception as e:
                logger.error(f"Ошибка в цикле захвата: {e}")
                time.sleep(1.0)
                
        logger.info("Цикл захвата кадров завершен")
    
    def set_analysis_mode(self, mode: str):
        """Устанавливает режим анализа изображения"""
        if mode in ["fast", "precise"]:
            self.analysis_mode = mode
            logger.info(f"Установлен режим анализа: {mode}")
            
            # Очищаем буфер при смене режима
            if mode == "fast":
                self._frame_average_buffer.clear()
        else:
            logger.warning(f"Неизвестный режим анализа: {mode}")
    
    def is_connected(self) -> bool:
        """Проверяет подключение к камере"""
        return self._is_initialized and self._wrapper is not None
    
    def get_frame_with_mode(self, timeout_ms: int = 1000) -> Optional[np.ndarray]:
        """Получает кадр в зависимости от режима анализа"""
        if self.analysis_mode == "precise":
            return self.get_averaged_frame()
        else:
            return self.get_single_frame(timeout_ms)
    
    def set_callbacks(self, frame_callback=None, error_callback=None):
        """Устанавливает callback функции"""
        self._frame_callback = frame_callback
        self._error_callback = error_callback