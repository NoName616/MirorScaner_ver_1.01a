# plotting/chart_controller.py - ИСПРАВЛЕННАЯ ВЕРСИЯ
"""
Контроллер для построения графиков температурного распределения
ИСПРАВЛЕНИЯ: Исправлено неполное условие if not (строка 30)
"""

import logging
import numpy as np
from typing import List, Tuple, Optional, Dict, Any
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.patches import Circle
import matplotlib.patches as patches
from scipy.interpolate import griddata

from PyQt5.QtWidgets import QWidget, QVBoxLayout
from PyQt5.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)

class ChartController(QObject):
    """Контроллер для работы с графиками"""
    
    # Сигналы
    chart_updated = pyqtSignal()
    error_occurred = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.figure: Optional[Figure] = None
        self.canvas: Optional[FigureCanvas] = None
        self.chart_widget: Optional[QWidget] = None
        self.current_data: List[Tuple[float, float, float, float]] = []
        
        # Настройки отображения
        self.colormap = 'plasma'
        self.show_grid = True
        self.show_colorbar = True
        self.interpolation_method = 'cubic'
        
    def setup_chart_widget(self, widget: QWidget):
        """Настройка виджета для отображения графика"""
        try:
            self.chart_widget = widget
            
            # Создаем figure и canvas
            self.figure = Figure(figsize=(8, 6), dpi=100)
            self.figure.patch.set_facecolor('#2b2b2b')
            
            self.canvas = FigureCanvas(self.figure)
            self.canvas.setParent(widget)
            
            # Создаем layout для виджета
            layout = QVBoxLayout(widget)
            layout.addWidget(self.canvas)
            layout.setContentsMargins(0, 0, 0, 0)
            
            # Настраиваем стиль matplotlib
            plt.style.use('dark_background')
            
            logger.info("График виджет настроен")
            
        except Exception as e:
            logger.error(f"Ошибка настройки графика: {e}")
            self.error_occurred.emit(f"Ошибка настройки графика: {e}")
    
    def plot_temperature_map(self, data: List[Tuple[float, float, float, float]]):
        """
        Построение карты температурного распределения
        
        Args:
            data: Список кортежей (x_mm, y_mm, radius_mm, angle_deg, temperature)
        """
        try:
            # ИСПРАВЛЕНО: было "if not:" без указания переменной
            if not data:
                logger.info("Нет данных для построения графика")
                self._plot_empty_chart()
                return
            
            self.current_data = data
            
            # Извлекаем координаты и температуры
            x_coords = []
            y_coords = []
            temperatures = []
            
            for point in data:
                if len(point) >= 3:
                    x_mm, y_mm, temp = point[:3]
                    x_coords.append(x_mm)
                    y_coords.append(y_mm)
                    temperatures.append(temp)
                else:
                    logger.warning(f"Некорректная точка данных: {point}")
            
            if not x_coords:
                logger.warning("Нет корректных данных для построения")
                self._plot_empty_chart()
                return
            
            # Преобразуем в numpy массивы
            x = np.array(x_coords)
            y = np.array(y_coords)
            temp = np.array(temperatures)
            
            # Очищаем фигуру
            self.figure.clear()
            
            # Создаем subplot
            ax = self.figure.add_subplot(111)
            ax.set_facecolor('#1e1e1e')
            
            # Определяем границы данных
            x_min, x_max = x.min(), x.max()
            y_min, y_max = y.min(), y.max()
            
            # Расширяем границы на 10%
            x_range = x_max - x_min
            y_range = y_max - y_min
            margin_x = x_range * 0.1
            margin_y = y_range * 0.1
            
            x_min -= margin_x
            x_max += margin_x
            y_min -= margin_y
            y_max += margin_y
            
            # Создаем регулярную сетку для интерполяции
            grid_resolution = 100
            xi = np.linspace(x_min, x_max, grid_resolution)
            yi = np.linspace(y_min, y_max, grid_resolution)
            xi, yi = np.meshgrid(xi, yi)
            
            # Интерполируем данные
            try:
                zi = griddata((x, y), temp, (xi, yi), method=self.interpolation_method)
            except Exception as e:
                logger.warning(f"Ошибка интерполяции {self.interpolation_method}, используем linear: {e}")
                zi = griddata((x, y), temp, (xi, yi), method='linear')
            
            # Строим контурную карту
            contour = ax.contourf(xi, yi, zi, levels=20, cmap=self.colormap, alpha=0.8)
            
            # Добавляем цветовую шкалу
            if self.show_colorbar:
                cbar = self.figure.colorbar(contour, ax=ax, fraction=0.046, pad=0.04)
                cbar.set_label('Температура (°C)', color='white', fontsize=10)
                cbar.ax.tick_params(colors='white', labelsize=8)
            
            # Накладываем точки измерений
            scatter = ax.scatter(x, y, c=temp, cmap=self.colormap, 
                               s=30, edgecolors='white', linewidth=0.5, alpha=0.9)
            
            # Добавляем сетку
            if self.show_grid:
                ax.grid(True, alpha=0.3, color='gray')
            
            # Настраиваем оси
            ax.set_xlabel('X (мм)', color='white', fontsize=10)
            ax.set_ylabel('Y (мм)', color='white', fontsize=10)
            ax.set_title('Температурное распределение', color='white', fontsize=12, fontweight='bold')
            
            # Настраиваем тики
            ax.tick_params(colors='white', labelsize=8)
            
            # Делаем оси равномасштабными
            ax.set_aspect('equal')
            
            # Устанавливаем границы
            ax.set_xlim(x_min, x_max)
            ax.set_ylim(y_min, y_max)
            
            # Обновляем canvas
            self.canvas.draw()
            
            logger.info(f"График построен для {len(data)} точек")
            self.chart_updated.emit()
            
        except Exception as e:
            logger.error(f"Ошибка построения графика: {e}")
            self.error_occurred.emit(f"Ошибка построения графика: {e}")
            self._plot_empty_chart()
    
    def _plot_empty_chart(self):
        """Построение пустого графика с сообщением"""
        try:
            self.figure.clear()
            ax = self.figure.add_subplot(111)
            ax.set_facecolor('#1e1e1e')
            
            # Текст сообщения
            ax.text(0.5, 0.5, 'Нет данных для отображения\nЗапустите сканирование', 
                   ha='center', va='center', transform=ax.transAxes,
                   fontsize=14, color='white', alpha=0.7)
            
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
            ax.set_xticks([])
            ax.set_yticks([])
            
            for spine in ax.spines.values():
                spine.set_visible(False)
            
            self.canvas.draw()
            
        except Exception as e:
            logger.error(f"Ошибка построения пустого графика: {e}")
    
    def plot_polar_chart(self, data: List[Tuple[float, float, float]]):
        """
        Построение графика в полярных координатах
        
        Args:
            data: Список кортежей (radius_mm, angle_deg, temperature)
        """
        try:
            if not data:
                logger.info("Нет данных для полярного графика")
                self._plot_empty_chart()
                return
            
            # Очищаем фигуру
            self.figure.clear()
            
            # Создаем полярный subplot
            ax = self.figure.add_subplot(111, projection='polar')
            ax.set_facecolor('#1e1e1e')
            
            # Извлекаем данные
            radii = []
            angles = []
            temperatures = []
            
            for point in data:
                if len(point) >= 3:
                    r, angle, temp = point[:3]
                    radii.append(r)
                    angles.append(np.radians(angle))  # Преобразуем в радианы
                    temperatures.append(temp)
            
            if not radii:
                self._plot_empty_chart()
                return
            
            # Преобразуем в numpy массивы
            radii = np.array(radii)
            angles = np.array(angles)
            temperatures = np.array(temperatures)
            
            # Строим точки
            scatter = ax.scatter(angles, radii, c=temperatures, cmap=self.colormap, 
                               s=50, alpha=0.8, edgecolors='white', linewidth=0.5)
            
            # Добавляем цветовую шкалу
            if self.show_colorbar:
                cbar = self.figure.colorbar(scatter, ax=ax, fraction=0.046, pad=0.1)
                cbar.set_label('Температура (°C)', color='white', fontsize=10)
                cbar.ax.tick_params(colors='white', labelsize=8)
            
            # Настраиваем полярные оси
            ax.set_title('Полярное температурное распределение', 
                        color='white', fontsize=12, fontweight='bold', pad=20)
            ax.tick_params(colors='white', labelsize=8)
            ax.grid(True, alpha=0.3)
            
            # Устанавливаем радиальные метки
            ax.set_ylim(0, radii.max() * 1.1)
            
            self.canvas.draw()
            
            logger.info(f"Полярный график построен для {len(data)} точек")
            self.chart_updated.emit()
            
        except Exception as e:
            logger.error(f"Ошибка построения полярного графика: {e}")
            self.error_occurred.emit(f"Ошибка построения полярного графика: {e}")
    
    def add_measurement_point(self, x_mm: float, y_mm: float, temperature: float):
        """Добавление новой точки измерения в реальном времени"""
        try:
            # Добавляем точку к текущим данным
            self.current_data.append((x_mm, y_mm, temperature))
            
            # Если график уже настроен, добавляем точку
            if self.figure and len(self.current_data) > 0:
                # Перестраиваем график с новыми данными
                self.plot_temperature_map(self.current_data)
            
        except Exception as e:
            logger.error(f"Ошибка добавления точки: {e}")
    
    def clear_chart(self):
        """Очистка графика"""
        try:
            self.current_data.clear()
            self._plot_empty_chart()
            logger.info("График очищен")
        except Exception as e:
            logger.error(f"Ошибка очистки графика: {e}")
    
    def save_chart(self, file_path: str, dpi: int = 300):
        """Сохранение графика в файл"""
        try:
            if self.figure:
                self.figure.savefig(file_path, dpi=dpi, facecolor='#2b2b2b', 
                                  edgecolor='none', bbox_inches='tight')
                logger.info(f"График сохранен в {file_path}")
                return True
            else:
                logger.error("Нет графика для сохранения")
                return False
        except Exception as e:
            logger.error(f"Ошибка сохранения графика: {e}")
            return False
    
    def update_chart_settings(self, colormap: str = None, show_grid: bool = None, 
                            show_colorbar: bool = None, interpolation: str = None):
        """Обновление настроек отображения графика"""
        try:
            if colormap is not None:
                self.colormap = colormap
            if show_grid is not None:
                self.show_grid = show_grid
            if show_colorbar is not None:
                self.show_colorbar = show_colorbar
            if interpolation is not None:
                self.interpolation_method = interpolation
            
            # Перестраиваем график если есть данные
            if self.current_data:
                self.plot_temperature_map(self.current_data)
            
            logger.info("Настройки графика обновлены")
            
        except Exception as e:
            logger.error(f"Ошибка обновления настроек графика: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Получение статистики по текущим данным"""
        try:
            if not self.current_data:
                return {}
            
            temperatures = [point[2] for point in self.current_data if len(point) >= 3]
            
            if not temperatures:
                return {}
            
            temp_array = np.array(temperatures)
            
            stats = {
                'count': len(temperatures),
                'min_temp': float(temp_array.min()),
                'max_temp': float(temp_array.max()),
                'mean_temp': float(temp_array.mean()),
                'std_temp': float(temp_array.std()),
                'range_temp': float(temp_array.max() - temp_array.min())
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"Ошибка вычисления статистики: {e}")
            return {}
    
    def export_data_for_analysis(self) -> Dict[str, Any]:
        """Экспорт данных для дальнейшего анализа"""
        try:
            if not self.current_data:
                return {}
            
            x_coords = []
            y_coords = []
            temperatures = []
            
            for point in self.current_data:
                if len(point) >= 3:
                    x_coords.append(point[0])
                    y_coords.append(point[1]) 
                    temperatures.append(point[2])
            
            export_data = {
                'x_coordinates': x_coords,
                'y_coordinates': y_coords,
                'temperatures': temperatures,
                'point_count': len(x_coords),
                'statistics': self.get_statistics()
            }
            
            return export_data
            
        except Exception as e:
            logger.error(f"Ошибка экспорта данных: {e}")
            return {}