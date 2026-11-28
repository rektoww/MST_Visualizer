import os

import pytest
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from app.core.algorithms.kruskal import kruskal
from app.core.graph import Graph
from app.views.playback import AlgorithmPlayback


@pytest.fixture
def playback():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    player = AlgorithmPlayback()
    graph = Graph()
    for vertex in range(1, 5):
        graph.add_vertex(vertex)
    for edge in ((1, 2, -1), (2, 3, 2), (1, 3, 3), (3, 4, 4)):
        graph.add_edge(*edge)
    player.set_result(kruskal(graph), 0.125, step_mode=True)
    yield player
    player.reset()
    player.deleteLater()
    app.processEvents()


def test_preview_excludes_undecided_edge_and_preserves_rejected_step(playback):
    playback.next()
    assert playback.selected_edges == ()
    assert playback.preview
    playback.finish_preview()
    assert len(playback.selected_edges) == 1
    playback.next()
    playback.finish_preview()
    playback.next()
    assert len(playback.selected_edges) == 2
    playback.finish_preview()
    assert len(playback.selected_edges) == 2
    playback.previous()
    assert playback.step_index == 2
    assert not playback.preview
    assert not playback.playing


def test_timer_decision_finishes_and_restart_cancels_old_preview(playback):
    playback.change_speed(2)
    playback.toggle()
    assert playback.playing
    playback.next()
    assert not playback.playing
    QTest.qWait(220)
    assert not playback.preview
    assert len(playback.selected_edges) == 1

    for _ in range(playback.step_count - 1):
        playback.next()
    assert playback.step_index == playback.step_count
    assert playback.preview
    playback.toggle()
    assert playback.step_index == 0
    assert playback.playing
    assert not playback.decision_timer.isActive()
    assert not playback.preview
    assert playback.selected_edges == ()


def test_reset_stops_both_timers_and_clears_result(playback):
    playback.toggle()
    playback.advance()
    assert playback.decision_timer.isActive()
    assert playback.playing
    playback.reset()
    QTest.qWait(200)
    assert playback.result is None
    assert playback.duration_ms is None
    assert playback.step_index is None
    assert not playback.playing
    assert not playback.preview


def test_full_result_and_no_step_result_do_not_start_timers(playback):
    result = playback.result
    playback.set_result(result, 0.5, step_mode=False)
    playback.toggle()
    playback.next()
    assert playback.step_index is None
    assert playback.selected_edges == result.edges
    assert not playback.playing

    graph = Graph()
    graph.add_vertex(1)
    playback.set_result(kruskal(graph), 0.25, step_mode=True)
    playback.toggle()
    playback.next()
    playback.previous()
    assert playback.step_index == 0
    assert playback.selected_edges == ()
    assert not playback.playing
    assert not playback.preview
