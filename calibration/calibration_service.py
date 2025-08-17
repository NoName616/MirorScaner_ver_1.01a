# calibration/calibration_service.py - ИСПРАВЛЕННАЯ ВЕРСИЯ
"""
Сервис калибровки камеры
ИСПРАВЛЕНИЯ: Дописан метод set_calibration_data с правильными отступами
"""

import logging
import json
import numpy as np
from typing import List, Optional, Tuple, Dict, Any
from pathlib import Path
import cv2

from .calibration_point import CalibrationPoint
from .calibration_data import CalibrationData
from ..config.calibration_metadata import CalibrationMetadata
from ..utils.exceptions import CalibrationError
from ..utils.math_utils import calculate_homography

logger = logging.getLogger(__name__)

class CalibrationService:
    """Сервис для калибровки камеры"""
    
    def __init__(self):
        self._calibration_data: Optional[CalibrationData] = None
        self._metadata: Optional[CalibrationMetadata] = None
        self._homography_matrix: Optional[np.ndarray] = None
        self._inverse_homography: Optional[np.ndarray] = None
        
    def add_calibration_point(self, pixel_x: int, pixel_y: int, 
                            radius_mm: float, angle_deg: float, 
                            point_type: str) -> bool:
        """Добавление точки калибровки"""
        try:
            # Создаем точку калибровки
            point = CalibrationPoint(
                pixel_x=pixel_x,
                pixel_y=pixel_y,
                radius_mm=radius_mm,
                angle_deg=angle_deg,
                point_type=point_type
            )
            
            # Валидируем точку
            if not point.validate_for_calibration():
                logger.error("Точка калибровки не прошла валидацию")
                return False
            
            # Создаем CalibrationData если его еще нет
            if self._calibration_data is None:
                self._calibration_data = CalibrationData()
            
            # Добавляем точку
            return self._calibration_data.add_point(point)
            
        except Exception as e:
            logger.error(f"Ошибка добавления точки калибровки: {e}")
            return False
    
    def clear_calibration_points(self):
        """Очистка всех точек калибровки"""
        if self._calibration_data:
            self._calibration_data.clear_points()
        self._homography_matrix = None
        self._inverse_homography = None
        logger.info("Точки калибровки очищены")
    
    def get_calibration_points(self) -> List[CalibrationPoint]:
        """Получение списка точек калибровки"""
        if self._calibration_data:
            return self._calibration_data.get_points()
        return []
    
    def can_calibrate(self) -> bool:
        """Проверка, можно ли выполнить калибровку"""
        if not self._calibration_data:
            return False
        return self._calibration_data.can_calibrate()
    
    def perform_calibration(self) -> bool:
        """Выполнение калибровки"""
        try:
            if not self.can_calibrate():
                logger.error("Недостаточно данных для калибровки")
                return False
            
            points = self._calibration_data.get_points()
            
            # Извлекаем координаты
            pixel_coords = []
            physical_coords = []
            
            for point in points:
                pixel_coords.append([point.pixel_x, point.pixel_y])
                
                # Преобразуем полярные координаты в декартовы
                x_mm = point.radius_mm * np.cos(np.radians(point.angle_deg))
                y_mm = point.radius_mm * np.sin(np.radians(point.angle_deg))
                physical_coords.append([x_mm, y_mm])
            
            # Конвертируем в numpy массивы
            pixel_coords = np.array(pixel_coords, dtype=np.float32)
            physical_coords = np.array(physical_coords, dtype=np.float32)
            
            # Вычисляем гомографию
            homography, mask = cv2.findHomography(
                pixel_coords, physical_coords, 
                cv2.RANSAC, 5.0
            )
            
            if homography is None:
                logger.error("Не удалось вычислить гомографию")
                return False
            
            # Вычисляем обратную гомографию
            inverse_homography = np.linalg.inv(homography)
            
            # Сохраняем результаты
            self._homography_matrix = homography
            self._inverse_homography = inverse_homography
            
            # Создаем метаданные
            self._metadata = CalibrationMetadata(
                camera_resolution=(640, 480),  # Предполагаем PI640
                calibration_points_count=len(points),
                homography_matrix=homography.tolist(),
                rms_error=self._calculate_rms_error(points, homography)
            )
            
            logger.info(f"Калибровка выполнена успешно, RMS ошибка: {self._metadata.rms_error:.3f}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка выполнения калибровки: {e}")
            return False
    
    def _calculate_rms_error(self, points: List[CalibrationPoint], 
                           homography: np.ndarray) -> float:
        """Вычисление RMS ошибки калибровки"""
        total_error = 0.0
        
        for point in points:
            # Преобразуем пиксельные координаты в физические
            pixel_coords = np.array([[point.pixel_x, point.pixel_y]], dtype=np.float32)
            transformed = cv2.perspectiveTransform(
                pixel_coords.reshape(-1, 1, 2), homography
            ).reshape(-1, 2)[0]
            
            # Ожидаемые физические координаты
            expected_x = point.radius_mm * np.cos(np.radians(point.angle_deg))
            expected_y = point.radius_mm * np.sin(np.radians(point.angle_deg))
            
            # Вычисляем ошибку
            dx = transformed[0] - expected_x
            dy = transformed[1] - expected_y
            error = np.sqrt(dx * dx + dy * dy)
            total_error += error * error
        
        return np.sqrt(total_error / len(points))
    
    def pixel_to_physical(self, pixel_x: int, pixel_y: int) -> Tuple[float, float]:
        """Преобразование пиксельных координат в физические"""
        if self._homography_matrix is None:
            raise CalibrationError("Калибровка не выполнена")
        
        try:
            pixel_coords = np.array([[pixel_x, pixel_y]], dtype=np.float32)
            physical_coords = cv2.perspectiveTransform(
                pixel_coords.reshape(-1, 1, 2), self._homography_matrix
            ).reshape(-1, 2)[0]
            
            return float(physical_coords[0]), float(physical_coords[1])
            
        except Exception as e:
            logger.error(f"Ошибка преобразования координат: {e}")
            raise CalibrationError(f"Ошибка преобразования: {e}")
    
    def physical_to_pixel(self, x_mm: float, y_mm: float) -> Tuple[int, int]:
        """Преобразование физических координат в пиксельные"""
        if self._inverse_homography is None:
            raise CalibrationError("Калибровка не выполнена")
        
        try:
            physical_coords = np.array([[x_mm, y_mm]], dtype=np.float32)
            pixel_coords = cv2.perspectiveTransform(
                physical_coords.reshape(-1, 1, 2), self._inverse_homography
            ).reshape(-1, 2)[0]
            
            return int(round(pixel_coords[0])), int(round(pixel_coords[1]))
            
        except Exception as e:
            logger.error(f"Ошибка обратного преобразования координат: {e}")
            raise CalibrationError(f"Ошибка обратного преобразования: {e}")
    
    def pixel_to_polar(self, pixel_x: int, pixel_y: int) -> Tuple[float, float]:
        """Преобразование пиксельных координат в полярные (радиус, угол)"""
        x_mm, y_mm = self.pixel_to_physical(pixel_x, pixel_y)
        
        radius = np.sqrt(x_mm * x_mm + y_mm * y_mm)
        angle = np.degrees(np.arctan2(y_mm, x_mm))
        
        # Нормализуем угол к диапазону [0, 360)
        if angle < 0:
            angle += 360
            
        return radius, angle
    
    def is_calibrated(self) -> bool:
        """Проверка, выполнена ли калибровка"""
        return self._homography_matrix is not None
    
    def get_calibration_metadata(self) -> Optional[CalibrationMetadata]:
        """Получение метаданных калибровки"""
        return self._metadata
    
    def set_calibration_data(self, calibration_data: CalibrationData):
        """Установка данных калибровки - ИСПРАВЛЕН ОТСТУП И ДОБАВЛЕНА ЛОГИКА"""
        if not isinstance(calibration_data, CalibrationData):
            raise ValueError("calibration_data должен быть экземпляром CalibrationData")
        
        self._calibration_data = calibration_data
        
        # Сбрасываем вычисленные данные при изменении исходных данных
        self._homography_matrix = None
        self._inverse_homography = None
        self._metadata = None
        
        logger.info(f"Установлены данные калибровки с {len(calibration_data.get_points())} точками")
    
    def save_calibration(self, file_path: str) -> bool:
        """Сохранение калибровки в файл"""
        try:
            if not self.is_calibrated():
                logger.error("Калибровка не выполнена, нечего сохранять")
                return False
            
            data = {
                'calibration_points': [point.to_dict() for point in self.get_calibration_points()],
                'homography_matrix': self._homography_matrix.tolist(),
                'metadata': self._metadata.to_dict() if self._metadata else None
            }
            
            file_path = Path(file_path)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Калибровка сохранена в {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка сохранения калибровки: {e}")
            return False
    
    def load_calibration(self, file_path: str) -> bool:
        """Загрузка калибровки из файла"""
        try:
            file_path = Path(file_path)
            if not file_path.exists():
                logger.error(f"Файл калибровки не найден: {file_path}")
                return False
            
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Восстанавливаем точки калибровки
            self._calibration_data = CalibrationData()
            for point_data in data.get('calibration_points', []):
                point = CalibrationPoint.from_dict(point_data)
                self._calibration_data.add_point(point)
            
            # Восстанавливаем матрицу гомографии
            if 'homography_matrix' in data:
                self._homography_matrix = np.array(data['homography_matrix'], dtype=np.float32)
                self._inverse_homography = np.linalg.inv(self._homography_matrix)
            
            # Восстанавливаем метаданные
            if 'metadata' in data and data['metadata']:
                self._metadata = CalibrationMetadata.from_dict(data['metadata'])
            
            logger.info(f"Калибровка загружена из {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка загрузки калибровки: {e}")
            return False
    
    def get_calibration_summary(self) -> Dict[str, Any]:
        """Получение сводки по калибровке"""
        if not self.is_calibrated():
            return {"status": "not_calibrated"}
        
        points = self.get_calibration_points()
        return {
            "status": "calibrated",
            "points_count": len(points),
            "rms_error": self._metadata.rms_error if self._metadata else "unknown",
            "camera_resolution": self._metadata.camera_resolution if self._metadata else "unknown",
            "created_at": self._metadata.created_at if self._metadata else "unknown"
        }