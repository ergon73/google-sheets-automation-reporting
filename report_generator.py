"""
GUI-приложение для генерации отчётов в Google Sheets.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timedelta
import random

from google_sheets import GoogleSheetsClient, sanitize_value


class ReportGeneratorApp:
    """Главное окно приложения."""
    
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Генератор отчётов")
        self.root.geometry("400x300")
        self.root.resizable(False, False)
        
        self.client = GoogleSheetsClient()
        self._create_widgets()
    
    def _create_widgets(self):
        """Создать элементы интерфейса."""
        # Заголовок
        title_label = tk.Label(
            self.root,
            text="Генератор отчётов Google Sheets",
            font=("Arial", 14, "bold"),
            pady=10
        )
        title_label.pack()
        
        # Фрейм для полей ввода
        frame = tk.Frame(self.root, padx=20, pady=10)
        frame.pack(fill=tk.BOTH, expand=True)
        
        # Дата начала
        tk.Label(frame, text="Дата начала (YYYY-MM-DD):").grid(row=0, column=0, sticky="w", pady=5)
        self.date_from = tk.Entry(frame, width=25)
        self.date_from.grid(row=0, column=1, pady=5)
        # Значение по умолчанию
        default_from = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        self.date_from.insert(0, default_from)
        
        # Дата окончания
        tk.Label(frame, text="Дата окончания (YYYY-MM-DD):").grid(row=1, column=0, sticky="w", pady=5)
        self.date_to = tk.Entry(frame, width=25)
        self.date_to.grid(row=1, column=1, pady=5)
        # Значение по умолчанию
        default_to = datetime.now().strftime("%Y-%m-%d")
        self.date_to.insert(0, default_to)
        
        # Менеджер/Отдел
        tk.Label(frame, text="Менеджер/Отдел:").grid(row=2, column=0, sticky="w", pady=5)
        self.manager = tk.Entry(frame, width=25)
        self.manager.grid(row=2, column=1, pady=5)
        # Значение по умолчанию
        self.manager.insert(0, "Иванов И.И.")
        
        # Количество строк
        tk.Label(frame, text="Количество строк:").grid(row=3, column=0, sticky="w", pady=5)
        self.rows_count = tk.Spinbox(frame, from_=10, to=50, width=22)
        self.rows_count.grid(row=3, column=1, pady=5)
        self.rows_count.delete(0, tk.END)
        self.rows_count.insert(0, "20")
        
        # Кнопка генерации
        button = tk.Button(
            frame,
            text="Сгенерировать отчёт",
            command=self._generate_report,
            bg="#4CAF50",
            fg="white",
            font=("Arial", 12, "bold"),
            padx=20,
            pady=10,
            cursor="hand2"
        )
        button.grid(row=4, column=0, columnspan=2, pady=20)
    
    def _generate_report(self):
        """Сгенерировать и записать отчёт."""
        try:
            # Получить значения из полей
            date_from = self.date_from.get().strip()
            date_to = self.date_to.get().strip()
            manager = self.manager.get().strip()
            rows_count = int(self.rows_count.get())
            
            # Валидация
            if not date_from or not date_to or not manager:
                messagebox.showerror("Ошибка", "Заполните все поля!")
                return
            
            if rows_count < 10 or rows_count > 50:
                messagebox.showerror("Ошибка", "Количество строк должно быть от 10 до 50!")
                return
            
            # ШАГ 1: Создать новый лист
            sheet_name = f"Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            result = self.client.create_sheet(sheet_name)
            sheet_id = result["sheetId"]
            
            # ШАГ 2: Подготовить данные
            data = []
            
            # Строка 1: Заголовок (A1:F1 - потом merge)
            data.append([sanitize_value("АВТОМАТИЧЕСКИЙ ОТЧЁТ"), "", "", "", "", ""])
            
            # Строка 2: Период
            data.append([sanitize_value(f"Период: {date_from} - {date_to}"), "", "", "", "", ""])
            
            # Строка 3: Менеджер
            data.append([sanitize_value(f"Менеджер/Отдел: {manager}"), "", "", "", "", ""])
            
            # Строка 4: Дата генерации
            data.append([sanitize_value(f"Дата генерации: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"), "", "", "", "", ""])
            
            # Строка 5: Пустая
            data.append(["", "", "", "", "", ""])
            
            # Строка 6: Заголовки таблицы
            headers = ["Дата", "Клиент", "Сделка №", "Статус", "Сумма", "Менеджер"]
            data.append([sanitize_value(h) for h in headers])
            
            # Строки 7-N: Случайные данные
            statuses = ["Закрыта", "В работе", "Отменена"]
            managers = ["Иванов", "Петров", "Сидоров", "Козлов"]
            
            # Парсинг дат для генерации случайных дат в диапазоне
            try:
                date_from_obj = datetime.strptime(date_from, "%Y-%m-%d")
                date_to_obj = datetime.strptime(date_to, "%Y-%m-%d")
                date_range = (date_to_obj - date_from_obj).days
            except ValueError:
                date_from_obj = datetime.now() - timedelta(days=30)
                date_to_obj = datetime.now()
                date_range = 30
            
            total_sum = 0
            for i in range(rows_count):
                # Случайная дата в диапазоне
                random_days = random.randint(0, date_range)
                random_date = date_from_obj + timedelta(days=random_days)
                
                # Случайная сумма
                amount = random.randint(10000, 500000)
                total_sum += amount
                
                row = [
                    sanitize_value(random_date.strftime("%d.%m.%Y")),
                    sanitize_value(f"Клиент {random.randint(1, 100)}"),
                    sanitize_value(f"№{random.randint(1000, 9999)}"),
                    sanitize_value(random.choice(statuses)),
                    amount,  # Число - не строка!
                    sanitize_value(random.choice(managers))
                ]
                data.append(row)
            
            # Строка N+1: Итоги
            data.append([
                sanitize_value("ИТОГО:"),
                "",
                "",
                "",
                total_sum,  # Число - не строка!
                ""
            ])
            
            # Записать все данные одним вызовом
            # Убеждаемся, что все строки имеют 6 элементов
            for row in data:
                while len(row) < 6:
                    row.append("")
            
            # Записываем весь диапазон A1:F{последняя_строка}
            last_row = len(data)
            self.client.write_range(f"A1:F{last_row}", data, sheet_name)
            
            # ШАГ 3: Применить форматирование
            
            # 3.1. Объединить заголовок (A1:F1)
            self.client.merge_cells(
                sheet_id=sheet_id,
                start_row=0,
                end_row=1,
                start_col=0,
                end_col=6,
                merge_type="MERGE_ALL"
            )
            
            # 3.2. Форматировать заголовок (A1:F1)
            self.client.format_cells(
                sheet_id=sheet_id,
                start_row=0,
                end_row=1,
                start_col=0,
                end_col=6,
                bg_color=(0.2, 0.4, 0.8),  # Синий
                text_color=(1, 1, 1),      # Белый
                text_bold=True,
                text_size=16,
                h_align="CENTER",
                v_align="MIDDLE"
            )
            
            # 3.3. Форматировать шапку таблицы (A6:F6)
            self.client.format_cells(
                sheet_id=sheet_id,
                start_row=5,  # 0-based: строка 6 = индекс 5
                end_row=6,
                start_col=0,
                end_col=6,
                bg_color=(0.9, 0.9, 0.9),  # Светло-серый
                text_bold=True,
                h_align="CENTER"
            )
            
            # 3.4. Форматировать столбец "Сумма" (E7:E{N+1})
            self.client.format_cells(
                sheet_id=sheet_id,
                start_row=6,  # Начало данных
                end_row=6 + rows_count + 1,  # +1 для итогов
                start_col=4,  # Столбец E (индекс 4)
                end_col=5,
                number_format="#,##0 ₽"
            )
            
            # 3.5. Форматировать итоговую строку
            self.client.format_cells(
                sheet_id=sheet_id,
                start_row=6 + rows_count,  # Строка с итогами
                end_row=6 + rows_count + 1,
                start_col=0,
                end_col=6,
                bg_color=(1, 1, 0.8),  # Светло-жёлтый
                text_bold=True
            )
            
            # 3.6. Установить границы таблицы (A6:F{N+1})
            self.client.set_borders(
                sheet_id=sheet_id,
                start_row=5,  # Начало с шапки
                end_row=6 + rows_count + 1,
                start_col=0,
                end_col=6
            )
            
            # 3.7. Установить ширины колонок
            widths = [120, 150, 100, 120, 120, 120]  # A, B, C, D, E, F
            for i, w in enumerate(widths):
                self.client.set_column_width(
                    sheet_id=sheet_id,
                    start_col=i,
                    end_col=i + 1,
                    width_pixels=w
                )
            
            # ШАГ 4: Показать результат
            messagebox.showinfo(
                "Успех",
                f"Отчёт создан!\nЛист: {sheet_name}\nКоличество строк: {rows_count}\nИтого: {total_sum:,} ₽"
            )
            
        except Exception as e:
            messagebox.showerror("Ошибка", f"Произошла ошибка:\n{str(e)}")


if __name__ == "__main__":
    root = tk.Tk()
    app = ReportGeneratorApp(root)
    root.mainloop()

