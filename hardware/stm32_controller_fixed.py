# hardware/stm32_controller.py - ИСПРАВЛЕННАЯ ВЕРСИЯ
import serial
import serial.tools.list_ports
import threading
import time
import logging
import queue
from typing import Optional, List, Callable, Dict, Any
from enum import Enum

logger = logging.getLogger(__name__)

class ControllerState(Enum):
    """Состояние контроллера"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting" 
    CONNECTED = "connected"
    CALIBRATING = "calibrating"
    MOVING = "moving"
    ERROR = "error"

class Stm32ControllerService:
    """Сервис для работы с контроллером STM32F415RGT6 - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
    
    def __init__(self):
        self._serial: Optional[serial.Serial] = None
        self._read_thread: Optional[threading.Thread] = None
        self._command_queue = queue.Queue()
        self._response_queue = queue.Queue()
        
        self._is_connected = False
        self._is_running = False
        self._state = ControllerState.DISCONNECTED
        
        # Информация о контроллере
        self._controller_id = ""
        self._firmware_version = ""
        
        # Новое: Поддержка разных частот
        self._current_baud_rate = 115200
        self._available_baud_rates = [115200, 57600, 38400, 19200, 9600]
        self._connection_timeout = 5.0
        
        # Callback функции
        self._callbacks: Dict[str, List[Callable]] = {
            'on_connected': [],
            'on_disconnected': [], 
            'on_error': [],
            'on_data_received': [],
            'on_calibration_done': [],
            'on_homing_done': [],
            'on_movement_done': [],
            'on_state_changed': []
        }
        
        # Команды и ответы
        self._pending_commands = {}
        self._command_id = 0
        
    def add_callback(self, event: str, callback: Callable):
        """Добавляет callback функцию"""
        if event in self._callbacks:
            self._callbacks[event].append(callback)
        else:
            logger.warning(f"Неизвестное событие: {event}")
    
    def remove_callback(self, event: str, callback: Callable):
        """Удаляет callback функцию"""
        if event in self._callbacks and callback in self._callbacks[event]:
            self._callbacks[event].remove(callback)
    
    def _emit_event(self, event: str, *args, **kwargs):
        """Вызывает callback функции для события"""
        if event in self._callbacks:
            for callback in self._callbacks[event]:
                try:
                    callback(*args, **kwargs)
                except Exception as e:
                    logger.error(f"Ошибка в callback {event}: {e}")
    
    def _set_state(self, new_state: ControllerState):
        """Устанавливает состояние контроллера"""
        if self._state != new_state:
            old_state = self._state
            self._state = new_state
            logger.info(f"Состояние контроллера: {old_state.value} -> {new_state.value}")
            self._emit_event('on_state_changed', new_state, old_state)
    
    def get_available_ports(self) -> List[str]:
        """Возвращает список доступных COM портов"""
        try:
            ports = serial.tools.list_ports.comports()
            available_ports = []
            
            for port in ports:
                # Фильтруем потенциальные STM32 порты
                if any(keyword in port.description.lower() for keyword in ['stm', 'usb', 'serial', 'virtual']):
                    available_ports.append(port.device)
                else:
                    # Добавляем все порты, но с пометкой
                    available_ports.append(port.device)
            
            if not available_ports:
                # Если не нашли подходящих, добавляем все
                available_ports = [port.device for port in ports]
                
            logger.info(f"Найдено {len(available_ports)} COM портов: {available_ports}")
            return available_ports
            
        except Exception as e:
            logger.error(f"Ошибка получения списка портов: {e}")
            return []
    
    def connect(self, port: str, baud_rate: int = 115200, timeout: float = 2.0) -> bool:
        """
        Подключение к контроллеру с попыткой разных частот
        
        Args:
            port: COM порт
            baud_rate: Скорость по умолчанию
            timeout: Таймаут подключения
            
        Returns:
            bool: True если подключение успешно
        """
        if self._is_connected:
            logger.warning("Контроллер уже подключен")
            return True
            
        self._set_state(ControllerState.CONNECTING)
        
        # Сначала пробуем указанную скорость
        baud_rates_to_try = [baud_rate]
        
        # Добавляем остальные скорости если основная не сработала
        for rate in self._available_baud_rates:
            if rate != baud_rate:
                baud_rates_to_try.append(rate)
        
        for attempt_baud in baud_rates_to_try:
            logger.info(f"Попытка подключения к {port} на скорости {attempt_baud}")
            
            if self._try_connect_with_baud_rate(port, attempt_baud, timeout):
                self._current_baud_rate = attempt_baud
                logger.info(f"Успешное подключение на скорости {attempt_baud}")
                return True
            
            # Небольшая задержка между попытками
            time.sleep(0.5)
        
        self._set_state(ControllerState.ERROR)
        error_msg = f"Не удалось подключиться к {port} ни на одной из скоростей: {baud_rates_to_try}"
        logger.error(error_msg)
        self._emit_event('on_error', error_msg)
        return False
    
    def _try_connect_with_baud_rate(self, port: str, baud_rate: int, timeout: float) -> bool:
        """Пробует подключиться с определенной скоростью"""
        try:
            # Создаем подключение
            self._serial = serial.Serial(
                port=port,
                baudrate=baud_rate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=timeout,
                xonxoff=False,
                rtscts=False,
                dsrdtr=False
            )
            
            # Очищаем буферы
            self._serial.flushInput()
            self._serial.flushOutput()
            
            # Выполняем handshake
            if self._perform_handshake(timeout):
                # Запускаем поток чтения
                self._is_running = True
                self._read_thread = threading.Thread(target=self._read_loop, daemon=True)
                self._read_thread.start()
                
                self._is_connected = True
                self._set_state(ControllerState.CONNECTED)
                
                logger.info(f"Контроллер подключен: ID={self._controller_id}, FW={self._firmware_version}")
                self._emit_event('on_connected', self._controller_id, self._firmware_version)
                return True
            else:
                self._serial.close()
                self._serial = None
                return False
                
        except Exception as e:
            logger.error(f"Ошибка подключения на скорости {baud_rate}: {e}")
            if self._serial:
                try:
                    self._serial.close()
                except:
                    pass
                self._serial = None
            return False
    
    def _perform_handshake(self, timeout: float) -> bool:
        """Выполняет handshake с контроллером"""
        try:
            logger.debug("Выполняем handshake с контроллером")
            
            # Отправляем команды для идентификации
            self._send_raw_command("getid")
            time.sleep(0.1)
            self._send_raw_command("getver") 
            time.sleep(0.1)
            
            # Ждем ответы
            start_time = time.time()
            id_received = False
            ver_received = False
            
            while time.time() - start_time < timeout:
                if self._serial and self._serial.in_waiting > 0:
                    try:
                        line = self._serial.readline().decode('utf-8').strip()
                        logger.debug(f"Handshake получен: {line}")
                        
                        if line.startswith("id:"):
                            self._controller_id = line[3:]
                            id_received = True
                            logger.debug(f"ID контроллера: {self._controller_id}")
                            
                        elif line.startswith("fw:") or line.startswith("ver:"):
                            self._firmware_version = line[3:] if line.startswith("fw:") else line[4:]
                            ver_received = True
                            logger.debug(f"Версия прошивки: {self._firmware_version}")
                            
                        if id_received and ver_received:
                            logger.info("Handshake успешно завершен")
                            return True
                            
                    except Exception as e:
                        logger.debug(f"Ошибка чтения во время handshake: {e}")
                        
                time.sleep(0.05)
            
            logger.warning(f"Handshake не завершен за {timeout}с (ID: {id_received}, VER: {ver_received})")
            return False
            
        except Exception as e:
            logger.error(f"Ошибка handshake: {e}")
            return False
    
    def _send_raw_command(self, command: str):
        """Отправляет команду напрямую"""
        if self._serial and self._serial.is_open:
            try:
                cmd_bytes = (command + "\r\n").encode('utf-8')
                self._serial.write(cmd_bytes)
                self._serial.flush()
                logger.debug(f"Отправлена команда: {command}")
            except Exception as e:
                logger.error(f"Ошибка отправки команды {command}: {e}")
    
    def disconnect(self):
        """Отключение от контроллера"""
        try:
            logger.info("Отключение от контроллера")
            
            self._is_running = False
            self._is_connected = False
            
            # Останавливаем поток чтения
            if self._read_thread and self._read_thread.is_alive():
                self._read_thread.join(timeout=2.0)
            
            # Закрываем порт
            if self._serial and self._serial.is_open:
                self._serial.close()
            
            self._serial = None
            self._set_state(ControllerState.DISCONNECTED)
            
            # Очищаем очереди
            while not self._command_queue.empty():
                try:
                    self._command_queue.get_nowait()
                except queue.Empty:
                    break
                    
            while not self._response_queue.empty():
                try:
                    self._response_queue.get_nowait()
                except queue.Empty:
                    break
            
            self._emit_event('on_disconnected')
            logger.info("Контроллер отключен")
            
        except Exception as e:
            logger.error(f"Ошибка отключения: {e}")
    
    def _read_loop(self):
        """Поток чтения данных от контроллера"""
        logger.info("Запущен поток чтения контроллера")
        
        while self._is_running and self._serial and self._serial.is_open:
            try:
                if self._serial.in_waiting > 0:
                    line = self._serial.readline().decode('utf-8').strip()
                    if line:
                        logger.debug(f"Получено от контроллера: {line}")
                        self._process_response(line)
                        
                time.sleep(0.01)  # Небольшая задержка
                
            except Exception as e:
                if self._is_running:  # Показываем ошибку только если еще работаем
                    logger.error(f"Ошибка чтения от контроллера: {e}")
                    self._emit_event('on_error', f"Ошибка чтения: {e}")
                break
                
        logger.info("Поток чтения контроллера завершен")
    
    def _process_response(self, response: str):
        """Обрабатывает ответ от контроллера"""
        try:
            self._emit_event('on_data_received', response)
            
            # Парсим различные типы ответов
            if response.startswith("calibration_done"):
                self._set_state(ControllerState.CONNECTED)
                self._emit_event('on_calibration_done')
                
            elif response.startswith("homing_done"):
                # Парсим какая ось: "homing_done: X" или "homing_done: Theta"
                parts = response.split(":")
                axis = parts[1].strip() if len(parts) > 1 else "unknown"
                self._set_state(ControllerState.CONNECTED)
                self._emit_event('on_homing_done', axis)
                
            elif response.startswith("move_done"):
                self._set_state(ControllerState.CONNECTED)
                self._emit_event('on_movement_done')
                
            elif response.startswith("error:"):
                error_msg = response[6:].strip()
                logger.error(f"Ошибка контроллера: {error_msg}")
                self._set_state(ControllerState.ERROR)
                self._emit_event('on_error', error_msg)
                
            elif response.startswith("pos:"):
                # Получена информация о позиции: "pos: X=1234 Theta=5678"
                self._parse_position_info(response[4:].strip())
                
        except Exception as e:
            logger.error(f"Ошибка обработки ответа '{response}': {e}")
    
    def _parse_position_info(self, pos_info: str):
        """Парсит информацию о позиции"""
        try:
            # Ожидаем формат: "X=1234 Theta=5678"
            positions = {}
            parts = pos_info.split()
            
            for part in parts:
                if '=' in part:
                    axis, value = part.split('=')
                    positions[axis] = int(value)
                    
            logger.debug(f"Позиции осей: {positions}")
            # Можно добавить callback для позиций если нужно
            
        except Exception as e:
            logger.error(f"Ошибка парсинга позиции '{pos_info}': {e}")
    
    def send_command(self, command: str, wait_response: bool = False, timeout: float = 5.0) -> Optional[str]:
        """
        Отправляет команду контроллеру
        
        Args:
            command: Команда для отправки
            wait_response: Ждать ответ
            timeout: Таймаут ожидания ответа
            
        Returns:
            str или None: Ответ контроллера или None
        """
        if not self._is_connected or not self._serial:
            logger.error("Контроллер не подключен")
            return None
            
        try:
            # Отправляем команду
            self._send_raw_command(command)
            
            if not wait_response:
                return "OK"  # Команда отправлена
                
            # Ждем ответ
            start_time = time.time()
            while time.time() - start_time < timeout:
                try:
                    response = self._response_queue.get(timeout=0.1)
                    return response
                except queue.Empty:
                    continue
                    
            logger.warning(f"Таймаут ответа на команду: {command}")
            return None
            
        except Exception as e:
            logger.error(f"Ошибка отправки команды '{command}': {e}")
            return None
    
    def start_calibration(self) -> bool:
        """Запускает механическую калибровку"""
        if not self._is_connected:
            logger.error("Контроллер не подключен")
            return False
            
        try:
            logger.info("Запуск механической калибровки")
            self._set_state(ControllerState.CALIBRATING)
            
            response = self.send_command("calibrate")
            if response:
                logger.info("Команда калибровки отправлена")
                return True
            else:
                self._set_state(ControllerState.ERROR)
                return False
                
        except Exception as e:
            logger.error(f"Ошибка запуска калибровки: {e}")
            self._set_state(ControllerState.ERROR)
            return False
    
    def start_homing(self, axis: str) -> bool:
        """Запускает homing оси"""
        if not self._is_connected:
            logger.error("Контроллер не подключен")
            return False
            
        try:
            if axis.upper() == "X":
                command = "homex"
            elif axis.upper() == "THETA":
                command = "hometheta"
            else:
                logger.error(f"Неизвестная ось: {axis}")
                return False
                
            logger.info(f"Запуск homing оси {axis}")
            self._set_state(ControllerState.CALIBRATING)
            
            response = self.send_command(command)
            if response:
                logger.info(f"Команда homing {axis} отправлена")
                return True
            else:
                self._set_state(ControllerState.ERROR)
                return False
                
        except Exception as e:
            logger.error(f"Ошибка homing оси {axis}: {e}")
            self._set_state(ControllerState.ERROR)
            return False
    
    def move_axis(self, x_steps: int = 0, y_steps: int = 0, theta_steps: int = 0) -> bool:
        """Перемещает оси на указанное количество шагов"""
        if not self._is_connected:
            logger.error("Контроллер не подключен")
            return False
            
        try:
            command = f"move {x_steps} {y_steps} {theta_steps}"
            logger.info(f"Перемещение: X={x_steps}, Y={y_steps}, Theta={theta_steps}")
            
            self._set_state(ControllerState.MOVING)
            
            response = self.send_command(command)
            if response:
                logger.info("Команда перемещения отправлена")
                return True
            else:
                self._set_state(ControllerState.ERROR)
                return False
                
        except Exception as e:
            logger.error(f"Ошибка перемещения: {e}")
            self._set_state(ControllerState.ERROR)
            return False
    
    def emergency_stop(self) -> bool:
        """Экстренная остановка"""
        try:
            logger.warning("ЭКСТРЕННАЯ ОСТАНОВКА")
            
            if self._serial and self._serial.is_open:
                self._send_raw_command("estop")
                self._set_state(ControllerState.CONNECTED)
                return True
            else:
                logger.error("Нет подключения для экстренной остановки")
                return False
                
        except Exception as e:
            logger.error(f"Ошибка экстренной остановки: {e}")
            return False
    
    def set_zero(self) -> bool:
        """Устанавливает текущую позицию как ноль"""
        if not self._is_connected:
            logger.error("Контроллер не подключен")
            return False
            
        try:
            logger.info("Установка нуля координат")
            response = self.send_command("setzero")
            if response:
                logger.info("Ноль координат установлен")
                return True
            else:
                return False
                
        except Exception as e:
            logger.error(f"Ошибка установки нуля: {e}")
            return False
    
    def get_position(self) -> bool:
        """Запрашивает текущую позицию"""
        if not self._is_connected:
            return False
            
        try:
            response = self.send_command("getpos")
            return response is not None
            
        except Exception as e:
            logger.error(f"Ошибка получения позиции: {e}")
            return False
    
    def is_connected(self) -> bool:
        """Проверяет подключение"""
        return self._is_connected and self._serial is not None and self._serial.is_open
    
    def get_state(self) -> ControllerState:
        """Возвращает текущее состояние"""
        return self._state
    
    def get_controller_info(self) -> Dict[str, str]:
        """Возвращает информацию о контроллере"""
        return {
            'id': self._controller_id,
            'firmware': self._firmware_version,
            'baud_rate': str(self._current_baud_rate),
            'state': self._state.value
        }
    
    def change_baud_rate(self, new_baud_rate: int) -> bool:
        """Изменяет скорость соединения"""
        if not self._is_connected:
            logger.error("Контроллер не подключен")
            return False
            
        if new_baud_rate not in self._available_baud_rates:
            logger.error(f"Неподдерживаемая скорость: {new_baud_rate}")
            return False
            
        try:
            # Сначала отправляем команду смены скорости контроллеру
            self.send_command(f"setbaud {new_baud_rate}")
            time.sleep(0.1)
            
            # Меняем скорость на нашей стороне
            self._serial.baudrate = new_baud_rate
            self._current_baud_rate = new_baud_rate
            
            # Проверяем связь
            time.sleep(0.5)
            if self.send_command("ping", wait_response=True, timeout=2.0):
                logger.info(f"Скорость изменена на {new_baud_rate}")
                return True
            else:
                logger.error("Потеряна связь после смены скорости")
                return False
                
        except Exception as e:
            logger.error(f"Ошибка смены скорости: {e}")
            return False