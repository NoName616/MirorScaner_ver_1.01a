# main.py - ОБНОВЛЕННАЯ ВЕРСИЯ С СИСТЕМОЙ СОВМЕСТИМОСТИ
"""
Главный файл MirrorScan с полной системой совместимости
Автоматически адаптируется к доступным модулям
"""

import sys
import os
import argparse
import logging
from pathlib import Path

# Добавляем путь к модулям если нужно
if __name__ == "__main__":
    current_dir = Path(__file__).parent
    src_dir = current_dir / "src" if (current_dir / "src").exists() else current_dir
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

def setup_logging(debug: bool = False):
    """Настройка логирования"""
    level = logging.DEBUG if debug else logging.INFO
    
    # Создаем папку logs если её нет
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    # Настраиваем форматирование
    formatter = logging.Formatter(
        '%(asctime)s [%(levelname)-7s] [%(name)-12s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Консольный обработчик
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    
    # Файловый обработчик
    file_handler = logging.FileHandler(logs_dir / "app.log", encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    
    # Настраиваем корневой логгер
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    
    return logging.getLogger(__name__)

def parse_arguments():
    """Парсинг аргументов командной строки"""
    parser = argparse.ArgumentParser(
        description="MirrorScan - температурный сканер зеркал",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  python main.py                              # Обычный запуск
  python main.py --debug                      # Режим отладки
  python main.py --config custom_config.json # Кастомная конфигурация
  python main.py --no-xml-config             # Без XML конфигурации камеры
        """
    )
    
    parser.add_argument(
        '--config', 
        type=str,
        help='Путь к JSON файлу конфигурации (по умолчанию: config.json)'
    )
    
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Включить подробное логирование'
    )
    
    parser.add_argument(
        '--no-xml-config',
        action='store_true', 
        help='Попытаться инициализировать камеру без pi640_config.xml'
    )
    
    parser.add_argument(
        '--controller-only',
        action='store_true',
        help='Режим отладки: только контроллер'
    )
    
    parser.add_argument(
        '--camera-only', 
        action='store_true',
        help='Режим отладки: только камера'
    )
    
    return parser.parse_args()

def check_dependencies():
    """Проверка критических зависимостей"""
    missing_deps = []
    
    try:
        import PyQt5
    except ImportError:
        missing_deps.append("PyQt5")
    
    try:
        import serial
    except ImportError:
        missing_deps.append("pyserial")
    
    try:
        import numpy
    except ImportError:
        missing_deps.append("numpy")
    
    if missing_deps:
        print(f"❌ Отсутствуют зависимости: {', '.join(missing_deps)}")
        print("Установите их командой: pip install " + " ".join(missing_deps))
        return False
    
    return True

def main():
    """Главная функция приложения"""
    args = parse_arguments()
    logger = setup_logging(args.debug)
    
    logger.info("=" * 60)
    logger.info("🚀 Запуск MirrorScan")
    logger.info("=" * 60)
    
    # Проверяем зависимости
    if not check_dependencies():
        sys.exit(1)
    
    try:
        # Инициализируем систему совместимости
        from utils.compatibility import initialize_compatibility, get_config_manager, get_camera_service, get_controller_service
        compatibility_manager = initialize_compatibility()
        
        # Получаем правильные версии классов
        ConfigManager = get_config_manager()
        CameraService = get_camera_service()
        ControllerService = get_controller_service()
        
        logger.info("✅ Система совместимости инициализирована")
        
        # Загружаем конфигурацию
        config_manager = ConfigManager(args.config)
        config = config_manager.load_config()
        
        logger.info(f"✅ Конфигурация загружена из {config_manager.config_file_path}")
        
        # Обновляем режимы отладки из аргументов
        if hasattr(config, 'debug_mode'):
            config.debug_mode = args.debug
        if hasattr(config, 'debug_controller_only'):
            config.debug_controller_only = args.controller_only
        if hasattr(config, 'debug_camera_only'):
            config.debug_camera_only = args.camera_only
        
        # Инициализируем PyQt приложение
        from PyQt5.QtWidgets import QApplication
        from PyQt5.QtCore import QTranslator, QLocale
        
        app = QApplication(sys.argv)
        app.setApplicationName("MirrorScan")
        app.setApplicationVersion("2.0")
        app.setOrganizationName("MirrorScan Team")
        
        logger.info("✅ PyQt приложение инициализировано")
        
        # Применяем стили
        try:
            style_path = Path(__file__).parent / "ui" / "style.qss"
            if style_path.exists():
                with open(style_path, 'r', encoding='utf-8') as f:
                    app.setStyleSheet(f.read())
                logger.info("✅ Тема применена")
        except Exception as e:
            logger.warning(f"Не удалось применить тему: {e}")
        
        # Создаем сервисы
        logger.info("🔧 Инициализация сервисов...")
        
        camera_service = None
        controller_service = None
        
        if not args.controller_only:
            try:
                camera_service = CameraService()
                logger.info("✅ CameraService создан")
            except Exception as e:
                logger.error(f"❌ Ошибка создания CameraService: {e}")
                if not args.camera_only:
                    camera_service = None
        
        if not args.camera_only:
            try:
                controller_service = ControllerService()
                logger.info("✅ ControllerService создан")
            except Exception as e:
                logger.error(f"❌ Ошибка создания ControllerService: {e}")
                if not args.controller_only:
                    controller_service = None
        
        # Создаем главное окно
        try:
            # Пытаемся использовать новое главное окно
            try:
                from ui.main_window import MainWindow
            except ImportError:
                # Fallback на старое
                logger.warning("Используется fallback главное окно")
                from ui.main_window_compatible import MainWindow
            
            main_window = MainWindow(
                config_manager=config_manager,
                camera_service=camera_service,
                controller_service=controller_service
            )
            
            logger.info("✅ Главное окно создано")
            
        except Exception as e:
            logger.error(f"❌ Ошибка создания главного окна: {e}")
            
            # Создаем минимальное окно
            from PyQt5.QtWidgets import QMainWindow, QLabel, QVBoxLayout, QWidget
            
            class MinimalWindow(QMainWindow):
                def __init__(self):
                    super().__init__()
                    self.setWindowTitle("MirrorScan - Минимальный режим")
                    self.setGeometry(100, 100, 600, 400)
                    
                    central = QWidget()
                    layout = QVBoxLayout(central)
                    
                    label = QLabel("MirrorScan запущен в минимальном режиме\n"
                                 "Некоторые модули недоступны")
                    layout.addWidget(label)
                    
                    self.setCentralWidget(central)
            
            main_window = MinimalWindow()
            logger.info("✅ Минимальное окно создано")
        
        # Показываем окно
        main_window.show()
        
        logger.info("🎉 MirrorScan успешно запущен!")
        logger.info("📋 Для отладки используйте меню 'Инструменты' -> 'Отладка'")
        
        # Запускаем главный цикл
        exit_code = app.exec_()
        
        logger.info("👋 MirrorScan завершает работу")
        
        # Очистка ресурсов
        if camera_service and hasattr(camera_service, 'disconnect'):
            try:
                camera_service.disconnect()
                logger.info("✅ Камера отключена")
            except Exception as e:
                logger.warning(f"Ошибка отключения камеры: {e}")
        
        if controller_service and hasattr(controller_service, 'disconnect'):
            try:
                controller_service.disconnect()
                logger.info("✅ Контроллер отключен")
            except Exception as e:
                logger.warning(f"Ошибка отключения контроллера: {e}")
        
        sys.exit(exit_code)
        
    except KeyboardInterrupt:
        logger.info("🛑 Получен сигнал прерывания")
        sys.exit(0)
        
    except Exception as e:
        logger.error(f"💥 Критическая ошибка: {e}")
        logger.exception("Детали ошибки:")
        
        # Показываем пользователю ошибку
        try:
            from PyQt5.QtWidgets import QApplication, QMessageBox
            app = QApplication.instance() or QApplication(sys.argv)
            
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Critical)
            msg.setWindowTitle("Критическая ошибка MirrorScan")
            msg.setText(f"Произошла критическая ошибка:\n\n{str(e)}")
            msg.setDetailedText(f"Для решения проблемы:\n"
                              f"1. Проверьте лог файл: logs/app.log\n"
                              f"2. Убедитесь что все зависимости установлены\n"
                              f"3. Проверьте права доступа к файлам\n"
                              f"4. Попробуйте запустить с флагом --debug")
            msg.exec_()
        except:
            print(f"Критическая ошибка: {e}")
        
        sys.exit(1)

if __name__ == "__main__":
    main()