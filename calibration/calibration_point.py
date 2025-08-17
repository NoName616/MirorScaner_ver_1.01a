# calibration/calibration_point.py - ИСПРАВЛЕННАЯ ВЕРСИЯ
"""
Класс точки калибровки камеры
ИСПРАВЛЕНИЯ: Исправлены отступы в методе from_dict (строка 33)
"""

from dataclasses import dataclass
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

@dataclass
class CalibrationPoint:
    """Точка калибровки камеры"""
    
    # Пиксельные координаты на изображении
    pixel_x: int
    pixel_y: int
    
    # Физические координаты
    radius_mm: float
    angle_deg: float
    
    # Тип точки калибровки
    point_type: str  # "center", "radius", "angle"
    
    def __post_init__(self):
        """Валидация данных после создания"""
        if self.pixel_x < 0 or self.pixel_y < 0:
            raise ValueError("Пиксельные координаты не могут быть отрицательными")
        
        if self.radius_mm < 0:
            raise ValueError("Радиус не может быть отрицательным")
            
        if self.point_type not in ["center", "radius", "angle"]:
            raise ValueError(f"Неизвестный тип точки: {self.point_type}")
            
        # Для центральной точки радиус должен быть 0
        if self.point_type == "center" and self.radius_mm != 0:
            logger.warning("Для центральной точки радиус должен быть 0, исправляем автоматически")
            self.radius_mm = 0.0
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CalibrationPoint':
        """Создание точки из словаря - ИСПРАВЛЕН ОТСТУП"""
        try:
            return cls(
                pixel_x=int(data['pixel_x']),
                pixel_y=int(data['pixel_y']),
                radius_mm=float(data['radius_mm']),
                angle_deg=float(data['angle_deg']),
                point_type=str(data['point_type'])
            )
        except KeyError as e:
            raise ValueError(f"Отсутствует обязательное поле: {e}")
        except (ValueError, TypeError) as e:
            raise ValueError(f"Ошибка преобразования типов: {e}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразование точки в словарь"""
        return {
            'pixel_x': self.pixel_x,
            'pixel_y': self.pixel_y,
            'radius_mm': self.radius_mm,
            'angle_deg': self.angle_deg,
            'point_type': self.point_type
        }
    
    def distance_to_pixel(self, pixel_x: int, pixel_y: int) -> float:
        """Расстояние до указанных пиксельных координат"""
        dx = self.pixel_x - pixel_x
        dy = self.pixel_y - pixel_y
        return (dx * dx + dy * dy) ** 0.5
    
    def is_center(self) -> bool:
        """Проверка, является ли точка центральной"""
        return self.point_type == "center"
    
    def is_radius_reference(self) -> bool:
        """Проверка, является ли точка опорной для радиуса"""
        return self.point_type == "radius"
    
    def is_angle_reference(self) -> bool:
        """Проверка, является ли точка опорной для угла"""
        return self.point_type == "angle"
    
    def validate_for_calibration(self) -> bool:
        """Валидация точки для использования в калибровке"""
        try:
            # Проверяем базовую валидность
            if self.pixel_x < 0 or self.pixel_y < 0:
                logger.error(f"Некорректные пиксельные координаты: {self.pixel_x}, {self.pixel_y}")
                return False
            
            # Проверяем физические координаты в зависимости от типа
            if self.is_center():
                if self.radius_mm != 0:
                    logger.error(f"Центральная точка должна иметь радиус 0, получен: {self.radius_mm}")
                    return False
            else:
                if self.radius_mm <= 0:
                    logger.error(f"Опорная точка должна иметь положительный радиус, получен: {self.radius_mm}")
                    return False
            
            # Угол должен быть в разумных пределах
            if not (-360 <= self.angle_deg <= 360):
                logger.error(f"Угол вне допустимого диапазона: {self.angle_deg}")
                return False
                
            return True
            
        except Exception as e:
            logger.error(f"Ошибка валидации точки калибровки: {e}")
            return False
    
    def __str__(self) -> str:
        """Строковое представление точки"""
        return f"CalibrationPoint({self.point_type}: px=({self.pixel_x},{self.pixel_y}), phys=({self.radius_mm:.1f}mm,{self.angle_deg:.1f}°))"
    
    def __eq__(self, other) -> bool:
        """Сравнение точек калибровки"""
        if not isinstance(other, CalibrationPoint):
            return False
        
        return (
            self.pixel_x == other.pixel_x and
            self.pixel_y == other.pixel_y and
            abs(self.radius_mm - other.radius_mm) < 1e-6 and
            abs(self.angle_deg - other.angle_deg) < 1e-6 and
            self.point_type == other.point_type
        )