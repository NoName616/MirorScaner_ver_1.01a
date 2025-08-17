# config/config_manager.py - ИСПРАВЛЕННАЯ ВЕРСИЯ
"""
Менеджер конфигурации для MirrorScan
ИСПРАВЛЕНИЯ:
- Исправлены проблемы с config_file_path 
- Исправлены ошибки WindowsPath('.') has an empty name
- Улучшена обработка пустых путей
- Добавлена поддержка PyInstaller
"""

import json
import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any, Union
from dataclasses import asdict
import logging

from .config_model import AppConfig, StepperConfig
from ..utils.exceptions import ConfigError

logger = logging.getLogger(__name__)

class ConfigManager:
    """Менеджер загрузки и сохранения конфигурации"""
    
    def __init__(self, config_file_path: Optional[str] = None):
        """
        Инициализация менеджера конфигурации
        
        Args:
            config_file_path: Путь к файлу конфигурации
        """
        self._setup_paths(config_file_path)
        self._config: Optional[AppConfig] = None
    
    def _setup_paths(self, config_file_path: Optional[str]):
        """Настройка путей с поддержкой PyInstaller"""
        # Определяем базовую директорию
        if getattr(sys, 'frozen', False):
            # Запуск из .exe файла
            if hasattr(sys, '_MEIPASS'):
                # PyInstaller onefile mode
                self.app_dir = Path(sys._MEIPASS)
                self.base_dir = Path(sys.executable).parent
            else:
                # PyInstaller onedir mode
                self.app_dir = Path(sys.executable).parent
                self.base_dir = self.app_dir
        else:
            # Обычный запуск Python
            script_dir = Path(__file__).parent.parent.parent
            self.app_dir = script_dir
            self.base_dir = script_dir
        
        # ИСПРАВЛЕНО: Правильное определение пути к конфигурации
        if config_file_path:
            config_path = Path(config_file_path)
            if config_path.is_absolute():
                self.config_file_path = config_path
            else:
                self.config_file_path = self.base_dir / config_path
        else:
            self.config_file_path = self.base_dir / "config.json"
        
        # Дополнительные пути
        self.config_cfg_path = self.base_dir / "config.cfg"
        self.calibration_data_path = self.base_dir / "calibration_data.json"
        
        # Создаем директории если нужно
        self.config_file_path.parent.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Пути конфигурации:")
        logger.info(f"  Base dir: {self.base_dir}")
        logger.info(f"  App dir: {self.app_dir}")
        logger.info(f"  Config file: {self.config_file_path}")
    
    def load_config(self) -> AppConfig:
        """Загружает конфигурацию из файла"""
        try:
            if self.config_file_path.exists():
                logger.info(f"Загрузка конфигурации из {self.config_file_path}")
                
                with open(self.config_file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # ИСПРАВЛЕНО: Обрабатываем отсутствующие поля
                self._migrate_config_data(data)
                
                # ИСПРАВЛЕНО: Устанавливаем config_file_path
                data['config_file_path'] = str(self.config_file_path)
                
                # Создаем конфигурацию
                config = AppConfig.from_dict(data)
                
                # Проверяем валидность
                if not config.validate():
                    logger.warning("Конфигурация содержит ошибки, используем значения по умолчанию")
                
                self._config = config
                return config
            else:
                logger.info("Файл конфигурации не найден, создаем новый")
                return self.create_default_config()
                
        except Exception as e:
            logger.error(f"Ошибка загрузки конфигурации: {e}")
            logger.info("Создаем конфигурацию по умолчанию")
            return self.create_default_config()
    
    def _migrate_config_data(self, data: Dict[str, Any]):
        """Миграция старых конфигураций к новому формату"""
        # Добавляем отсутствующие поля со значениями по умолчанию
        defaults = {
            'config_file_path': str(self.config_file_path),
            'controller_frequencies': [115200, 57600, 38400, 19200, 9600],
            'camera_dll_paths': self._get_default_dll_paths(),
            'config_scan_path': str(self.base_dir / "config_scan.cfg"),
            'calibration_cam_path': str(self.base_dir / "calibration_cam.cfg"),
            'calibration_controller_path': str(self.base_dir / "calibration_controller.cfg"),
            'log_level': 'INFO',
            'log_file_path': str(self.base_dir / "logs" / "app.log"),
            'debug_mode': False,
            'debug_controller_only': False,
            'debug_camera_only': False,
            'ui_theme': 'dark',
            'window_width': 1200,
            'window_height': 800,
            'analysis_roi_enabled': True,
            'analysis_temperature_unit': 'celsius'
        }
        
        for key, default_value in defaults.items():
            if key not in data:
                data[key] = default_value
        
        # Преобразуем старые конфигурации двигателей если нужно
        if 'steppers' in data:
            if not isinstance(data['steppers'], list):
                data['steppers'] = []
            
            # Конвертируем каждую конфигурацию двигателя в правильный формат
            converted_steppers = []
            for stepper_data in data['steppers']:
                if isinstance(stepper_data, dict):
                    # Добавляем отсутствующие поля двигателя
                    stepper_defaults = {
                        'name': 'Unknown',
                        'spd': 500,
                        'acc': 1000,
                        'dec': 1000,
                        'max_spd': 2000,
                        'min_spd': 0,
                        'cur': 100,
                        'hold_cur': 50,
                        'microstep': 4,
                        'rotate_steps': 200,
                        'pitch': 8.0,
                        'max_steps': 8000,
                        'direction': 1
                    }
                    
                    for key, default_val in stepper_defaults.items():
                        if key not in stepper_data:
                            stepper_data[key] = default_val
                    
                    converted_steppers.append(stepper_data)
            
            data['steppers'] = converted_steppers
    
    def _get_default_dll_paths(self) -> list:
        """Возвращает пути к DLL по умолчанию"""
        dll_paths = []
        
        # Для PyInstaller
        if getattr(sys, 'frozen', False):
            if hasattr(sys, '_MEIPASS'):
                dll_paths.append(str(Path(sys._MEIPASS) / "camera" / "ImagerIPC2x64.dll"))
            dll_paths.append(str(self.app_dir / "camera" / "ImagerIPC2x64.dll"))
        else:
            # Обычный запуск
            dll_paths.extend([
                str(self.app_dir / "camera" / "ImagerIPC2x64.dll"),
                str(self.base_dir / "ImagerIPC2x64.dll"),
                "ImagerIPC2x64.dll"  # В PATH
            ])
        
        # Фильтруем пустые пути
        return [path for path in dll_paths if path and path != "None"]
    
    def create_default_config(self) -> AppConfig:
        """Создает конфигурацию по умолчанию"""
        try:
            # ИСПРАВЛЕНО: Обрабатываем пустые пути корректно
            xml_config_path = self._get_default_xml_path()
            
            # Создаем конфигурацию
            config = AppConfig(
                config_file_path=str(self.config_file_path),
                controller_com_port="COM1",
                controller_baud_rate=115200,
                controller_timeout=2.0,
                controller_frequencies=[115200, 57600, 38400, 19200, 9600],
                camera_xml_config=xml_config_path,
                camera_dll_paths=self._get_default_dll_paths(),
                camera_emissivity=0.95,
                camera_ambient_temp=23.0,
                camera_high_precision=False,
                default_radius_mm=50.0,
                default_radial_step_mm=1.0,
                default_arc_step_mm=1.0,
                default_angle_deg=360.0,
                default_delay_ms=1000,
                steppers=[],  # Будут созданы в __post_init__
                config_scan_path=str(self.base_dir / "config_scan.cfg"),
                calibration_cam_path=str(self.base_dir / "calibration_cam.cfg"),
                calibration_controller_path=str(self.base_dir / "calibration_controller.cfg"),
                log_level="INFO",
                log_file_path=str(self.base_dir / "logs" / "app.log"),
                debug_mode=False,
                debug_controller_only=False,
                debug_camera_only=False,
                ui_theme="dark",
                window_width=1200,
                window_height=800,
                analysis_roi_enabled=True,
                analysis_temperature_unit="celsius"
            )
            
            self._config = config
            self.save_config(config)
            
            logger.info("Создана конфигурация по умолчанию")
            return config
            
        except Exception as e:
            logger.error(f"Ошибка создания конфигурации по умолчанию: {e}")
            raise ConfigError(f"Не удается создать конфигурацию: {e}")
    
    def _get_default_xml_path(self) -> str:
        """Получение пути к XML конфигурации камеры по умолчанию"""
        # Возможные местоположения XML файла
        xml_candidates = [
            self.app_dir / "pi640_config.xml",
            self.base_dir / "pi640_config.xml",
            Path("pi640_config.xml")
        ]
        
        # Для PyInstaller
        if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
            xml_candidates.insert(0, Path(sys._MEIPASS) / "pi640_config.xml")
        
        # Возвращаем первый существующий файл
        for xml_path in xml_candidates:
            if xml_path.exists():
                return str(xml_path)
        
        # Если файл не найден, возвращаем путь по умолчанию
        return str(self.app_dir / "pi640_config.xml")
    
    def save_config(self, config: AppConfig):
        """Сохраняет конфигурацию в файл"""
        try:
            # ИСПРАВЛЕНО: Убеждаемся что config_file_path установлен
            config.config_file_path = str(self.config_file_path)
            
            # Конвертируем в dict
            data = config.to_dict()
            
            # Создаем директорию если нужно
            self.config_file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Сохраняем с красивым форматированием
            with open(self.config_file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False, default=str)
            
            self._config = config
            logger.info(f"Конфигурация сохранена в {self.config_file_path}")
            
        except Exception as e:
            logger.error(f"Ошибка сохранения конфигурации: {e}")
            raise ConfigError(f"Не удается сохранить конфигурацию: {e}")
    
    @staticmethod
    def load(path: str) -> AppConfig:
        """Статический метод загрузки конфигурации - ИСПРАВЛЕНО"""
        try:
            manager = ConfigManager(path)
            config = manager.load_config()
            # ИСПРАВЛЕНО: Устанавливаем config_file_path правильно
            config.config_file_path = str(manager.config_file_path)
            return config
        except Exception as e:
            logger.error(f"Ошибка статической загрузки конфигурации: {e}")
            raise
    
    def load_stepper_configs_from_cfg(self, cfg_path: Optional[str] = None) -> List[StepperConfig]:
        """Загружает конфигурации двигателей из .cfg файла"""
        try:
            if cfg_path is None:
                cfg_path = self.config_cfg_path
            else:
                cfg_path = Path(cfg_path)
            
            if not cfg_path.exists():
                logger.warning(f"Файл .cfg не найден: {cfg_path}")
                return []
            
            with open(cfg_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # Разбираем файл по секциям двигателей
            steppers = []
            current_stepper_lines = []
            
            for line in lines:
                line = line.strip()
                
                # Начало новой секции или конец файла
                if (line.startswith('#') and 'двигател' in line.lower()) or not line:
                    if current_stepper_lines:
                        try:
                            stepper = StepperConfig.from_lines(current_stepper_lines)
                            if stepper.validate():
                                steppers.append(stepper)
                            else:
                                logger.warning(f"Конфигурация двигателя {stepper.name} не прошла валидацию")
                        except Exception as e:
                            logger.error(f"Ошибка парсинга конфигурации двигателя: {e}")
                        current_stepper_lines = []
                else:
                    current_stepper_lines.append(line)
            
            # Обрабатываем последнюю секцию
            if current_stepper_lines:
                try:
                    stepper = StepperConfig.from_lines(current_stepper_lines)
                    if stepper.validate():
                        steppers.append(stepper)
                except Exception as e:
                    logger.error(f"Ошибка парсинга последней конфигурации двигателя: {e}")
            
            logger.info(f"Загружено {len(steppers)} конфигураций двигателей из {cfg_path}")
            return steppers
            
        except Exception as e:
            logger.error(f"Ошибка загрузки .cfg файла: {e}")
            return []
    
    def save_stepper_configs_to_cfg(self, steppers: List[StepperConfig], 
                                   cfg_path: Optional[str] = None):
        """Сохраняет конфигурации двигателей в .cfg файл"""
        try:
            if cfg_path is None:
                cfg_path = self.config_cfg_path
            else:
                cfg_path = Path(cfg_path)
            
            # Создаем директорию если нужно
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            
            lines = [
                "# Конфигурация шаговых двигателей MirrorScan",
                f"# Автоматически сгенерировано",
                ""
            ]
            
            for stepper in steppers:
                lines.extend(stepper.to_lines())
            
            with open(cfg_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines))
            
            logger.info(f"Конфигурации двигателей сохранены в {cfg_path}")
            
        except Exception as e:
            logger.error(f"Ошибка сохранения .cfg файла: {e}")
            raise ConfigError(f"Не удается сохранить .cfg файл: {e}")
    
    @property
    def config(self) -> AppConfig:
        """Возвращает текущую конфигурацию"""
        if self._config is None:
            self._config = self.load_config()
        return self._config
    
    def get_resource_path(self, relative_path: str) -> str:
        """
        Возвращает абсолютный путь к ресурсу (совместимо с PyInstaller)
        
        Args:
            relative_path: Относительный путь к ресурсу
            
        Returns:
            Абсолютный путь к ресурсу
        """
        # ИСПРАВЛЕНО: Обрабатываем случай пустого пути
        if not relative_path or relative_path in ["", ".", "None"]:
            return ""
        
        relative_path_obj = Path(relative_path)
        
        # Если путь уже абсолютный и существует
        if relative_path_obj.is_absolute():
            return str(relative_path_obj) if relative_path_obj.exists() else ""
        
        # Для PyInstaller
        if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
            resource_path = Path(sys._MEIPASS) / relative_path
            if resource_path.exists():
                return str(resource_path)
        
        # Относительно app_dir
        resource_path = self.app_dir / relative_path
        if resource_path.exists():
            return str(resource_path)
        
        # Относительно base_dir
        resource_path = self.base_dir / relative_path
        if resource_path.exists():
            return str(resource_path)
        
        # Возвращаем исходный путь если файл не найден
        return str(self.base_dir / relative_path)