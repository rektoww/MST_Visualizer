from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from app.core.algorithms.result import MSTResult
from app.core.edge import Edge


class AlgorithmPlayback(QObject):
    changed = pyqtSignal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.result: MSTResult | None = None
        self.duration_ms: float | None = None
        self.step_index: int | None = None
        self.preview = False
        self.playback_timer = QTimer(self, interval=1000)
        self.decision_timer = QTimer(self, singleShot=True)
        self.playback_timer.timeout.connect(self.advance)
        self.decision_timer.timeout.connect(self.finish_preview)

    @property
    def playing(self) -> bool:
        return self.playback_timer.isActive()

    @property
    def step_count(self) -> int:
        return len(self.result.steps) if self.result is not None else 0

    @property
    def selected_edges(self) -> tuple[Edge, ...]:
        if self.result is None:
            return ()
        if self.step_index is None:
            return self.result.edges
        count = self.step_index - int(self.preview)
        return tuple(step.edge for step in self.result.steps[:count] if step.accepted)

    def stop(self) -> None:
        self.playback_timer.stop()
        self.decision_timer.stop()
        self.preview = False
        self.changed.emit()

    def reset(self) -> None:
        self.result = None
        self.duration_ms = None
        self.step_index = None
        self.stop()

    def set_result(self, result: MSTResult, duration_ms: float, step_mode: bool) -> None:
        self.playback_timer.stop()
        self.decision_timer.stop()
        self.result = result
        self.duration_ms = duration_ms
        self.step_index = 0 if step_mode else None
        self.preview = False
        self.changed.emit()

    def pause(self) -> None:
        self.playback_timer.stop()
        self.changed.emit()

    def toggle(self) -> None:
        if self.step_index is None or not self.step_count:
            return
        if self.playing:
            self.pause()
            return
        if self.step_index == self.step_count:
            self.decision_timer.stop()
            self.preview = False
            self.step_index = 0
        self.playback_timer.start()
        self.changed.emit()

    def next(self) -> None:
        self.playback_timer.stop()
        self.advance()

    def previous(self) -> None:
        self.playback_timer.stop()
        self.decision_timer.stop()
        self.preview = False
        if self.step_index is not None and self.step_index > 0:
            self.step_index -= 1
        self.changed.emit()

    def advance(self) -> None:
        if self.step_index is None or self.step_index >= self.step_count:
            self.pause()
            return
        self.decision_timer.stop()
        self.step_index += 1
        self.preview = True
        duration = min(350, max(120, self.playback_timer.interval() // 3))
        self.decision_timer.start(duration)
        if self.step_index == self.step_count:
            self.playback_timer.stop()
        self.changed.emit()

    def finish_preview(self) -> None:
        self.decision_timer.stop()
        self.preview = False
        self.changed.emit()

    def change_speed(self, index: int) -> None:
        intervals = (2000, 1000, 500)
        if 0 <= index < len(intervals):
            self.playback_timer.setInterval(intervals[index])
