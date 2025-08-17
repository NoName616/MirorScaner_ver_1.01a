# config/config_model.py - ИСПРАВЛЕННАЯ ВЕРСИЯ
"""
Модели конфигурации для MirrorScan
ИСПРАВЛЕНИЯ: 
- Добавлено поле config_file_path в AppConfig
- Исправлен незавершенный условный оператор в from_lines (строки 159-160)
- Добавлены недостающие поля конфигурации
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from pathlib import Path
import logging
from enum import Enum

logger = logging.getLogger(__name__)

class AngleUnit(Enum):
    """Единицы измерения углов"""
    DEGREES = "degrees"
    RADIANS = "radians"
    DMS = "dms"  # degrees-minutes-seconds

class OutputFormat(Enum):
    """Форматы выходных файлов"""
    TXT = "txt"
    CSV = "csv" 
    MD = "md"
    EXCEL = "xlsx"

@dataclass
class StepperConfig:
    """Конфигурация шагового двигателя"""
    name: str = ""
    spd: int = 500          # Скорость
    acc: int = 1000         # Ускорение
    dec: int = 1000         # Замедление
    max_spd: int = 2000     # Максимальная скорость
    min_spd: int = 0        # Минимальная скорость
    cur: int = 100          # Ток удержания
    hold_cur: int = 50      # Ток покоя
    microstep: int = 4      # Микрошаг (степень 2)
    rotate_steps: int = 200 # Шагов на оборот
    pitch: float = 8.0      # Шаг винта (мм)
    max_steps: int = 8000   # Максимальное количество шагов
    direction: int = 1      # Направление (1 или -1)
    
    @property
    def microstep_factor(self) -> int:
        """Коэффициент микрошага"""
        return 2 ** self.microstep
    
    @property
    def steps_per_mm(self) -> float:
        """Количество шагов на миллиметр"""
        if self.pitch <= 0:
            return 1.0
        return (self.rotate_steps * self.microstep_factor) / self.pitch
    
    @property
    def steps_per_degree(self) -> float:
        """Количество шагов на градус (для поворотного двигателя)"""
        return (self.rotate_steps * self.microstep_factor) / 360.0
    
    def validate(self) -> bool:
        """Валидация конфигурации двигателя"""
        if not self.name:
            logger.error("Имя двигателя не может быть пустым")
            return False
        
        if self.spd <= 0 or self.spd > self.max_spd:
            logger.error(f"Некорректная скорость: {self.spd}")
            return False
            
        if self.microstep < 0 or self.microstep > 8:
            logger.error(f"Некорректный микрошаг: {self.microstep}")
            return False
            
        if self.pitch <= 0:
            logger.error(f"Некорректный шаг винта: {self.pitch}")
            return False
            
        return True
    
    @classmethod
    def from_lines(cls, lines: List[str]) -> 'StepperConfig':
        """Создание конфигурации из строк .cfg файла - ИСПРАВЛЕН УСЛОВНЫЙ ОПЕРАТОР"""
        config = cls()
        
        for line in lines:
            line = line.strip()
            # ИСПРАВЛЕНО: было "if not line or line.startswith('#'):" без тела
            if not line or line.startswith('#'):
                continue  # Пропускаем пустые строки и комментарии
                
            if '=' in line:
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip()
                
                try:
                    if hasattr(config, key):
                        # Преобразуем тип значения
                        field_type = type(getattr(config, key))
                        if field_type == int:
                            setattr(config, key, int(value))
                        elif field_type == float:
                            setattr(config, key, float(value))
                        elif field_type == str:
                            setattr(config, key, value)
                        else:
                            logger.warning(f"Неизвестный тип поля: {key}")
                    else:
                        logger.warning(f"Неизвестное поле в конфигурации: {key}")
                        
                except ValueError as e:
                    logger.error(f"Ошибка преобразования значения {key}={value}: {e}")
        
        return config
    
    def to_lines(self) -> List[str]:
        """Преобразование конфигурации в строки для .cfg файла"""
        lines = [
            f"# Конфигурация двигателя {self.name}",
            f"name={self.name}",
            f"spd={self.spd}",
            f"acc={self.acc}", 
            f"dec={self.dec}",
            f"max_spd={self.max_spd}",
            f"min_spd={self.min_spd}",
            f"cur={self.cur}",
            f"hold_cur={self.hold_cur}",
            f"microstep={self.microstep}",
            f"rotate_steps={self.rotate_steps}",
            f"pitch={self.pitch}",
            f"max_steps={self.max_steps}",
            f"direction={self.direction}",
            ""
        ]
        return lines

@dataclass
class AppConfig:
    """Основная конфигурация приложения - ДОБАВЛЕНЫ НЕДОСТАЮЩИЕ ПОЛЯ"""
    
    # ИСПРАВЛЕНО: Добавлено недостающее поле config_file_path
    config_file_path: str = ""
    
    # Настройки контроллера STM32
    controller_com_port: str = "COM1"
    controller_baud_rate: int = 115200
    controller_timeout: float = 2.0
    controller_frequencies: List[int] = field(default_factory=lambda: [115200, 57600, 38400, 19200, 9600])
    
    # Настройки камеры Optris
    camera_xml_config: str = ""
    camera_dll_paths: List[str] = field(default_factory=list)
    camera_emissivity: float = 0.95
    camera_ambient_temp: float = 23.0
    camera_high_precision: bool = False
    
    # Параметры сканирования по умолчанию
    default_radius_mm: float = 50.0
    default_radial_step_mm: float = 1.0
    default_arc_step_mm: float = 1.0
    default_angle_deg: float = 360.0
    default_delay_ms: int = 1000
    
    # Конфигурации шаговых двигателей
    steppers: List[StepperConfig] = field(default_factory=list)
    
    # Пути к конфигурационным файлам
    config_scan_path: str = ""
    calibration_cam_path: str = ""
    calibration_controller_path: str = ""
    
    # Настройки логирования
    log_level: str = "INFO"
    log_file_path: str = ""
    
    # Режимы отладки
    debug_mode: bool = False
    debug_controller_only: bool = False
    debug_camera_only: bool = False
    
    # Настройки интерфейса
    ui_theme: str = "dark"
    window_width: int = 1200
    window_height: int = 800
    
    # Настройки анализа
    analysis_roi_enabled: bool = True
    analysis_temperature_unit: str = "celsius"
    
    def __post_init__(self):
        """Инициализация после создания"""
        # Создаем конфигурации двигателей по умолчанию если их нет
        if not self.steppers:
            self.steppers = self._create_default_steppers()
        
        # Создаем пути к DLL по умолчанию если их нет
        if not self.camera_dll_paths:
            self.camera_dll_paths = self._create_default_dll_paths()
    
    def _create_default_steppers(self) -> List[StepperConfig]:
        """Создание конфигураций двигателей по умолчанию"""
        return [
            StepperConfig(
                name="X",
                spd=500, acc=1000, dec=1000,
                max_spd=2000, min_spd=0,
                cur=100, hold_cur=50,
                microstep=4, rotate_steps=200,
                pitch=8.0, max_steps=8000, direction=1
            ),
            StepperConfig(
                name="Theta",
                spd=300, acc=800, dec=800,
                max_spd=1000, min_spd=0,
                cur=80, hold_cur=40,
                microstep=4, rotate_steps=200,
                pitch=360.0, max_steps=64000, direction=1
            )
        ]
    
    def _create_default_dll_paths(self) -> List[str]:
        """Создание путей к DLL по умолчанию"""
        return [
            "camera/ImagerIPC2x64.dll",
            "ImagerIPC2x64.dll",  # В текущей директории
            "lib/ImagerIPC2x64.dll"  # В папке lib
        ]
    
    def get_stepper_config(self, name: str) -> Optional[StepperConfig]:
        """Получение конфигурации двигателя по имени"""
        for stepper in self.steppers:
            if stepper.name.lower() == name.lower():
                return stepper
        return None
    
    def add_stepper_config(self, stepper: StepperConfig) -> bool:
        """Добавление конфигурации двигателя"""
        if not isinstance(stepper, StepperConfig):
            logger.error("Передан объект неправильного типа")
            return False
            
        if not stepper.validate():
            logger.error("Конфигурация двигателя не прошла валидацию")
            return False
        
        # Проверяем уникальность имени
        for existing in self.steppers:
            if existing.name.lower() == stepper.name.lower():
                logger.error(f"Двигатель с именем {stepper.name} уже существует")
                return False
        
        self.steppers.append(stepper)
        return True
    
    def remove_stepper_config(self, name: str) -> bool:
        """Удаление конфигурации двигателя"""
        for i, stepper in enumerate(self.steppers):
            if stepper.name.lower() == name.lower():
                self.steppers.pop(i)
                return True
        return False
    
    def validate(self) -> bool:
        """Валидация конфигурации"""
        errors = []
        
        # Проверяем COM порт
        if not self.controller_com_port:
            errors.append("COM порт контроллера не указан")
        
        # Проверяем скорость порта
        if self.controller_baud_rate not in self.controller_frequencies:
            errors.append(f"Скорость {self.controller_baud_rate} не входит в список поддерживаемых")
        
        # Проверяем конфигурации двигателей
        for stepper in self.steppers:
            if not stepper.validate():
                errors.append(f"Некорректная конфигурация двигателя {stepper.name}")
        
        # Проверяем уникальность имен двигателей
        names = [s.name.lower() for s in self.steppers]
        if len(names) != len(set(names)):
            errors.append("Найдены дублирующиеся имена двигателей")
        
        # Проверяем параметры сканирования
        if self.default_radius_mm <= 0:
            errors.append("Радиус сканирования должен быть положительным")
            
        if self.default_radial_step_mm <= 0:
            errors.append("Шаг по радиусу должен быть положительным")
            
        if self.default_arc_step_mm <= 0:
            errors.append("Шаг по дуге должен быть положительным")
        
        if errors:
            for error in errors:
                logger.error(f"Ошибка валидации конфигурации: {error}")
            return False
        
        return True
    
    def get_effective_camera_xml_path(self) -> Optional[Path]:
        """Получение эффективного пути к XML файлу камеры"""
        if not self.camera_xml_config:
            return None
            
        xml_path = Path(self.camera_xml_config)
        if xml_path.is_absolute() and xml_path.exists():
            return xml_path
        
        # Ищем относительно директории конфигурации
        if self.config_file_path:
            config_dir = Path(self.config_file_path).parent
            relative_path = config_dir / xml_path
            if relative_path.exists():
                return relative_path
        
        # Ищем в текущей директории
        if xml_path.exists():
            return xml_path
            
        return None
    
    def get_effective_dll_paths(self) -> List[Path]:
        """Получение эффективных путей к DLL файлам"""
        effective_paths = []
        
        for dll_path_str in self.camera_dll_paths:
            dll_path = Path(dll_path_str)
            
            # Абсолютный путь
            if dll_path.is_absolute() and dll_path.exists():
                effective_paths.append(dll_path)
                continue
            
            # Относительно директории конфигурации
            if self.config_file_path:
                config_dir = Path(self.config_file_path).parent
                relative_path = config_dir / dll_path
                if relative_path.exists():
                    effective_paths.append(relative_path)
                    continue
            
            # В текущей директории
            if dll_path.exists():
                effective_paths.append(dll_path)
        
        return effective_paths
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразование в словарь"""
        result = {}
        for key, value in self.__dict__.items():
            if key == 'steppers':
                result[key] = [stepper.__dict__ for stepper in value]
            else:
                result[key] = value
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AppConfig':
        """Создание из словаря"""
        # Обрабатываем конфигурации двигателей отдельно
        steppers_data = data.pop('steppers', [])
        
        # Создаем основную конфигурацию
        config = cls(**data)
        
        # Восстанавливаем конфигурации двигателей
        config.steppers = []
        for stepper_data in steppers_data:
            if isinstance(stepper_data, dict):
                stepper = StepperConfig(**stepper_data)
                config.steppers.append(stepper)
        
        return config