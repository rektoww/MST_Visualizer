import json

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLineEdit, QStyledItemDelegate, QTableWidget, QTableWidgetItem

from app.i18n import translate


class ExactNumberDelegate(QStyledItemDelegate):
    def setEditorData(self, editor, index) -> None:
        super().setEditorData(editor, index)
        value = index.data(Qt.ItemDataRole.UserRole)
        if value is not None and isinstance(editor, QLineEdit):
            editor.setText(str(value))
            editor.selectAll()


class SortableTableItem(QTableWidgetItem):
    def __lt__(self, other: QTableWidgetItem) -> bool:
        value = self.data(Qt.ItemDataRole.UserRole)
        other_value = other.data(Qt.ItemDataRole.UserRole)
        if value is not None and other_value is not None:
            return value < other_value
        return super().__lt__(other)


def set_record_row(table: QTableWidget, row: int, values: list, sort_keys: dict) -> None:
    for column, value in enumerate(values):
        item = SortableTableItem(str(value))
        if column in sort_keys:
            item.setData(Qt.ItemDataRole.UserRole, sort_keys[column])
        table.setItem(row, column, item)


def show_calculations(table: QTableWidget, calculations: list[dict], language: str) -> None:
    table.setSortingEnabled(False)
    try:
        table.setRowCount(len(calculations))
        for row, calculation in enumerate(calculations):
            algorithm = calculation["algorithm"]
            if algorithm in ("kruskal", "prim"):
                algorithm = translate(algorithm, language)
            mode = calculation["run_mode"]
            if mode in ("build", "step"):
                mode = translate(f"history_mode_{mode}", language)
            values = [
                calculation["id"], calculation["created_at"].strftime("%d.%m.%Y %H:%M:%S"),
                algorithm, mode, calculation["vertex_count"], calculation["edge_count"],
                f'{calculation["total_weight"]:.2f}', f'{calculation["duration_ms"]:.4f}',
            ]
            sort_keys = {
                0: calculation["id"], 1: calculation["created_at"],
                4: calculation["vertex_count"], 5: calculation["edge_count"],
                6: calculation["total_weight"], 7: calculation["duration_ms"],
            }
            set_record_row(table, row, values, sort_keys)
    finally:
        table.setSortingEnabled(True)


def calculation_id_at(table: QTableWidget, row: int) -> int | None:
    item = table.item(row, 0)
    return item.data(Qt.ItemDataRole.UserRole) if item is not None else None


def show_events(table: QTableWidget, records: list[dict], level: str | None) -> None:
    events = records if level is None else [event for event in records if event["level"] == level]
    table.setSortingEnabled(False)
    try:
        table.setRowCount(len(events))
        for row, event in enumerate(events):
            values = [
                event["id"], event["created_at"].strftime("%d.%m.%Y %H:%M:%S"),
                event["level"], event["source"], event["event_code"], event["message"],
                event.get("calculation_id") or "",
            ]
            sort_keys = {0: event["id"], 1: event["created_at"], 6: event.get("calculation_id") or 0}
            set_record_row(table, row, values, sort_keys)
            if event.get("details"):
                table.item(row, 5).setToolTip(json.dumps(event["details"], ensure_ascii=False, indent=2, default=str))
    finally:
        table.setSortingEnabled(True)
