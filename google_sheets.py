"""
Модуль для работы с Google Sheets API через Service Account.
"""

import os
from typing import Optional, Any
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from dotenv import load_dotenv

load_dotenv()


def sanitize_value(value: Any) -> Any:
    """
    Защита от formula injection.
    
    Если строка начинается с = + - @ → добавить апостроф в начало.
    
    Args:
        value: Любое значение для записи в таблицу
        
    Returns:
        Санитизированное значение
    """
    if isinstance(value, str) and value and value[0] in ('=', '+', '-', '@'):
        return f"'{value}"
    return value


class GoogleSheetsClient:
    """Клиент для работы с Google Sheets API."""
    
    def __init__(self, credentials_path: Optional[str] = None, spreadsheet_id: Optional[str] = None):
        """
        Инициализация клиента.
        
        Args:
            credentials_path: Путь к JSON-ключу (или из .env)
            spreadsheet_id: ID таблицы (или из .env)
        """
        self.credentials_path = credentials_path or os.getenv("GSHEETS_CREDENTIALS_PATH")
        self.spreadsheet_id = spreadsheet_id or os.getenv("GSHEETS_SPREADSHEET_ID")
        
        if not self.credentials_path:
            raise ValueError("Не указан путь к credentials. Установите GSHEETS_CREDENTIALS_PATH в .env")
        if not self.spreadsheet_id:
            raise ValueError("Не указан spreadsheet_id. Установите GSHEETS_SPREADSHEET_ID в .env")
        
        # Создание credentials из Service Account JSON
        self.credentials = Credentials.from_service_account_file(
            self.credentials_path,
            scopes=['https://www.googleapis.com/auth/spreadsheets']
        )
        
        # Создание сервиса
        self.service = build('sheets', 'v4', credentials=self.credentials)
        self.sheets = self.service.spreadsheets()
    
    # === CRUD МЕТОДЫ ===
    
    def get_sheet_names(self) -> list[str]:
        """
        Получить список названий всех листов.
        
        Returns:
            Список названий листов
        """
        try:
            spreadsheet = self.sheets.get(spreadsheetId=self.spreadsheet_id).execute()
            return [sheet['properties']['title'] for sheet in spreadsheet.get('sheets', [])]
        except HttpError as error:
            raise Exception(f"Ошибка при получении списка листов: {error}")
    
    def read_range(self, range_a1: str, sheet_name: Optional[str] = None) -> list[list]:
        """
        Прочитать данные из диапазона.
        
        Args:
            range_a1: Диапазон в формате A1 (например, "A1:Z10")
            sheet_name: Название листа (если None, используется первый лист)
            
        Returns:
            Список списков (строки данных)
        """
        try:
            if sheet_name:
                range_name = f"{sheet_name}!{range_a1}"
            else:
                range_name = range_a1
            
            result = self.sheets.values().get(
                spreadsheetId=self.spreadsheet_id,
                range=range_name
            ).execute()
            
            return result.get('values', [])
        except HttpError as error:
            raise Exception(f"Ошибка при чтении диапазона: {error}")
    
    def read_all_cells(self, sheet_name: Optional[str] = None, empty_rows_threshold: int = 5) -> list[list]:
        """
        Прочитать все данные с листа до встречи N пустых строк подряд.
        
        Args:
            sheet_name: Название листа (если None, используется первый лист)
            empty_rows_threshold: Количество пустых строк подряд для остановки (по умолчанию 5)
            
        Returns:
            Список списков (все данные листа до пустых строк)
        """
        all_data = []
        batch_size = 100  # Читаем по 100 строк за раз
        start_row = 1
        
        while True:
            # Формируем диапазон для чтения
            end_row = start_row + batch_size - 1
            range_a1 = f"A{start_row}:Z{end_row}"
            
            # Читаем порцию данных
            batch_data = self.read_range(range_a1, sheet_name)
            
            if not batch_data:
                # Если данных нет, останавливаемся
                break
            
            # Добавляем данные к общему списку
            all_data.extend(batch_data)
            
            # Проверяем в конце всего накопленного результата наличие N пустых строк подряд
            empty_count = 0
            for i in range(len(all_data) - 1, -1, -1):
                row = all_data[i]
                # Строка считается пустой, если все ячейки пустые или содержат только пробелы
                if not row or all(not str(cell).strip() if cell else True for cell in row):
                    empty_count += 1
                    if empty_count >= empty_rows_threshold:
                        # Найдено N пустых строк подряд - удаляем их из результата и останавливаемся
                        all_data = all_data[:len(all_data) - empty_count]
                        return all_data
                else:
                    # Встретили непустую строку - останавливаем проверку
                    break
            
            # Если прочитали меньше batch_size, значит достигли конца данных
            if len(batch_data) < batch_size:
                break
            
            # Переходим к следующей порции
            start_row = end_row + 1
        
        return all_data
    
    def write_range(self, range_a1: str, values: list[list], sheet_name: Optional[str] = None) -> dict:
        """
        Записать данные в диапазон.
        
        ВАЖНО: Применять sanitize_value() к каждому значению!
        
        Args:
            range_a1: Диапазон в формате A1 (например, "A1:F10")
            values: Список списков (данные для записи)
            sheet_name: Название листа (если None, используется первый лист)
            
        Returns:
            Результат операции
        """
        try:
            # Санитизация всех значений
            sanitized_values = []
            for row in values:
                sanitized_row = [sanitize_value(val) for val in row]
                sanitized_values.append(sanitized_row)
            
            if sheet_name:
                range_name = f"{sheet_name}!{range_a1}"
            else:
                range_name = range_a1
            
            body = {
                'values': sanitized_values
            }
            
            result = self.sheets.values().update(
                spreadsheetId=self.spreadsheet_id,
                range=range_name,
                valueInputOption='USER_ENTERED',
                body=body
            ).execute()
            
            return result
        except HttpError as error:
            raise Exception(f"Ошибка при записи диапазона: {error}")
    
    def update_cell(self, cell_a1: str, value, sheet_name: Optional[str] = None) -> dict:
        """
        Обновить одну ячейку.
        
        ВАЖНО: Применять sanitize_value() к значению!
        
        Args:
            cell_a1: Адрес ячейки в формате A1 (например, "A1")
            value: Значение для записи
            sheet_name: Название листа (если None, используется первый лист)
            
        Returns:
            Результат операции
        """
        return self.write_range(cell_a1, [[sanitize_value(value)]], sheet_name)
    
    def append_row(self, values: list, sheet_name: Optional[str] = None) -> dict:
        """
        Добавить строку в конец.
        
        ВАЖНО: Применять sanitize_value() к каждому элементу!
        
        Args:
            values: Список значений для строки
            sheet_name: Название листа (если None, используется первый лист)
            
        Returns:
            Результат операции
        """
        try:
            # Санитизация всех значений
            sanitized_values = [sanitize_value(val) for val in values]
            
            if sheet_name:
                range_name = f"{sheet_name}!A:A"
            else:
                range_name = "A:A"
            
            body = {
                'values': [sanitized_values]
            }
            
            result = self.sheets.values().append(
                spreadsheetId=self.spreadsheet_id,
                range=range_name,
                valueInputOption='USER_ENTERED',
                insertDataOption='INSERT_ROWS',
                body=body
            ).execute()
            
            return result
        except HttpError as error:
            raise Exception(f"Ошибка при добавлении строки: {error}")
    
    def clear_range(self, range_a1: str, sheet_name: Optional[str] = None) -> dict:
        """
        Очистить диапазон.
        
        Args:
            range_a1: Диапазон в формате A1 (например, "A1:Z10")
            sheet_name: Название листа (если None, используется первый лист)
            
        Returns:
            Результат операции
        """
        try:
            if sheet_name:
                range_name = f"{sheet_name}!{range_a1}"
            else:
                range_name = range_a1
            
            result = self.sheets.values().clear(
                spreadsheetId=self.spreadsheet_id,
                range=range_name
            ).execute()
            
            return result
        except HttpError as error:
            raise Exception(f"Ошибка при очистке диапазона: {error}")
    
    def create_sheet(self, title: str) -> dict:
        """
        Создать новый лист.
        
        Args:
            title: Название нового листа
            
        Returns:
            dict: {"sheetId": int, "title": str}
            
        КРИТИЧНО: Всегда возвращать sheetId!
        """
        try:
            request = {
                "addSheet": {
                    "properties": {
                        "title": title
                    }
                }
            }
            
            result = self.batch_update([request])
            props = result["replies"][0]["addSheet"]["properties"]
            
            return {
                "sheetId": props["sheetId"],
                "title": props["title"]
            }
        except HttpError as error:
            raise Exception(f"Ошибка при создании листа: {error}")
    
    # === ФОРМАТИРОВАНИЕ ===
    
    def batch_update(self, requests: list[dict]) -> dict:
        """
        Выполнить batch update с несколькими запросами.
        
        Args:
            requests: Список запросов для выполнения
            
        Returns:
            Результат операции
        """
        try:
            body = {
                'requests': requests
            }
            
            result = self.sheets.batchUpdate(
                spreadsheetId=self.spreadsheet_id,
                body=body
            ).execute()
            
            return result
        except HttpError as error:
            raise Exception(f"Ошибка при batch update: {error}")
    
    def merge_cells(
        self,
        sheet_id: int,
        start_row: int,
        end_row: int,
        start_col: int,
        end_col: int,
        merge_type: str = "MERGE_ALL"
    ) -> dict:
        """
        Объединить ячейки.
        
        Args:
            sheet_id: ID листа (из create_sheet)
            start_row, end_row: Строки (0-based, end не включается)
            start_col, end_col: Столбцы (0-based, end не включается)
            merge_type: "MERGE_ALL", "MERGE_ROWS", "MERGE_COLUMNS"
            
        Returns:
            Результат операции
        """
        request = {
            "mergeCells": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": start_row,
                    "endRowIndex": end_row,
                    "startColumnIndex": start_col,
                    "endColumnIndex": end_col
                },
                "mergeType": merge_type
            }
        }
        
        return self.batch_update([request])
    
    def format_cells(
        self,
        sheet_id: int,
        start_row: int,
        end_row: int,
        start_col: int,
        end_col: int,
        bg_color: Optional[tuple] = None,
        text_color: Optional[tuple] = None,
        text_bold: Optional[bool] = None,
        text_size: Optional[int] = None,
        h_align: Optional[str] = None,
        v_align: Optional[str] = None,
        number_format: Optional[str] = None
    ) -> dict:
        """
        Форматировать ячейки.
        
        ВАЖНО: Цвета в формате float 0-1, НЕ int 0-255!
        
        Args:
            sheet_id: ID листа
            start_row, end_row: Строки (0-based, end не включается)
            start_col, end_col: Столбцы (0-based, end не включается)
            bg_color: Цвет фона (r, g, b) в формате 0-1
            text_color: Цвет текста (r, g, b) в формате 0-1
            text_bold: Жирный шрифт
            text_size: Размер шрифта
            h_align: Горизонтальное выравнивание ("LEFT", "CENTER", "RIGHT")
            v_align: Вертикальное выравнивание ("TOP", "MIDDLE", "BOTTOM")
            number_format: Формат числа (например, "#,##0 ₽")
            
        Returns:
            Результат операции
        """
        user_entered_format = {}
        
        # Цвет фона
        if bg_color:
            user_entered_format["backgroundColor"] = {
                "red": float(bg_color[0]),
                "green": float(bg_color[1]),
                "blue": float(bg_color[2])
            }
        
        # Цвет текста
        if text_color:
            user_entered_format["textFormat"] = user_entered_format.get("textFormat", {})
            user_entered_format["textFormat"]["foregroundColor"] = {
                "red": float(text_color[0]),
                "green": float(text_color[1]),
                "blue": float(text_color[2])
            }
        
        # Жирный шрифт
        if text_bold is not None:
            user_entered_format["textFormat"] = user_entered_format.get("textFormat", {})
            user_entered_format["textFormat"]["bold"] = text_bold
        
        # Размер шрифта
        if text_size is not None:
            user_entered_format["textFormat"] = user_entered_format.get("textFormat", {})
            user_entered_format["textFormat"]["fontSize"] = text_size
        
        # Выравнивание
        if h_align:
            user_entered_format["horizontalAlignment"] = h_align
        if v_align:
            user_entered_format["verticalAlignment"] = v_align
        
        # Формат числа
        if number_format:
            user_entered_format["numberFormat"] = {
                "type": "NUMBER",
                "pattern": number_format
            }
        
        request = {
            "repeatCell": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": start_row,
                    "endRowIndex": end_row,
                    "startColumnIndex": start_col,
                    "endColumnIndex": end_col
                },
                "cell": {
                    "userEnteredFormat": user_entered_format
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat,horizontalAlignment,verticalAlignment,numberFormat)"
            }
        }
        
        return self.batch_update([request])
    
    def set_column_width(
        self,
        sheet_id: int,
        start_col: int,
        end_col: int,
        width_pixels: int
    ) -> dict:
        """
        Установить ширину колонок.
        
        Args:
            sheet_id: ID листа
            start_col, end_col: Столбцы (0-based, end не включается)
            width_pixels: Ширина в пикселях
            
        Returns:
            Результат операции
        """
        request = {
            "updateDimensionProperties": {
                "range": {
                    "sheetId": sheet_id,
                    "dimension": "COLUMNS",
                    "startIndex": start_col,
                    "endIndex": end_col
                },
                "properties": {
                    "pixelSize": width_pixels
                },
                "fields": "pixelSize"
            }
        }
        
        return self.batch_update([request])
    
    def set_borders(
        self,
        sheet_id: int,
        start_row: int,
        end_row: int,
        start_col: int,
        end_col: int,
        style: str = "SOLID",
        width: int = 1,
        color: tuple = (0, 0, 0)
    ) -> dict:
        """
        Установить границы ячеек.
        
        Args:
            sheet_id: ID листа
            start_row, end_row: Строки (0-based, end не включается)
            start_col, end_col: Столбцы (0-based, end не включается)
            style: Стиль границы ("SOLID", "DASHED", "DOTTED")
            width: Толщина границы
            color: Цвет границы (r, g, b) в формате 0-1
            
        Returns:
            Результат операции
        """
        request = {
            "updateBorders": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": start_row,
                    "endRowIndex": end_row,
                    "startColumnIndex": start_col,
                    "endColumnIndex": end_col
                },
                "top": {
                    "style": style,
                    "width": width,
                    "color": {
                        "red": float(color[0]),
                        "green": float(color[1]),
                        "blue": float(color[2])
                    }
                },
                "bottom": {
                    "style": style,
                    "width": width,
                    "color": {
                        "red": float(color[0]),
                        "green": float(color[1]),
                        "blue": float(color[2])
                    }
                },
                "left": {
                    "style": style,
                    "width": width,
                    "color": {
                        "red": float(color[0]),
                        "green": float(color[1]),
                        "blue": float(color[2])
                    }
                },
                "right": {
                    "style": style,
                    "width": width,
                    "color": {
                        "red": float(color[0]),
                        "green": float(color[1]),
                        "blue": float(color[2])
                    }
                },
                "innerHorizontal": {
                    "style": style,
                    "width": width,
                    "color": {
                        "red": float(color[0]),
                        "green": float(color[1]),
                        "blue": float(color[2])
                    }
                },
                "innerVertical": {
                    "style": style,
                    "width": width,
                    "color": {
                        "red": float(color[0]),
                        "green": float(color[1]),
                        "blue": float(color[2])
                    }
                }
            }
        }
        
        return self.batch_update([request])


# === ТОЧКА ВХОДА ДЛЯ ТЕСТИРОВАНИЯ ===

if __name__ == "__main__":
    # 1. Создать клиент (путь и ID из .env)
    client = GoogleSheetsClient()
    
    # 2. Вывести список листов
    print("Доступные листы:")
    for name in client.get_sheet_names():
        print(f"  - {name}")
    
    # 3. Прочитать все данные с первого листа
    print("\nЧтение всех данных листа:")
    data = client.read_all_cells()
    print(f"Всего прочитано строк: {len(data)}")
    print("\nПервые 20 строк:")
    for i, row in enumerate(data[:20], 1):
        print(f"Строка {i}: {row}")
    
    if len(data) > 20:
        print(f"\n... (показано 20 из {len(data)} строк)")

