import pytest

from app.core.exceptions import GraphError
from app.core.graph import Graph
from app.core.graph_storage import load_graph
from app.document import GraphDocument, GraphGeometry


def test_document_edits_restore_exact_snapshot_without_qt():
    document = GraphDocument()
    document.add_vertex((0, 0))
    document.add_vertex((100.1234, 50.5678))
    document.add_edge(1, 2, -1.23456789)
    document.mark_clean()
    saved = document.snapshot()

    document.set_edge_weight(1, 2, 3.456789)
    document.move_vertex(2, (150.9876, 50.5678))
    document.remove_vertex(1)
    assert document.dirty
    assert document.graph.edges == ()
    assert document.positions == {2: (150.9876, 50.5678)}

    for _ in range(3):
        assert document.undo()
    assert document.snapshot().matches(saved)
    assert not document.dirty


def test_document_copies_coordinates_and_protects_undo_snapshots():
    document = GraphDocument()
    graph = Graph()
    graph.add_vertex(4)
    positions = {4: (5, 5)}
    document.replace(graph, positions)
    positions[4] = (300, 300)
    document.positions[4] = (400, 400)
    document.move_vertex(4, (50, 50))

    with pytest.raises(TypeError):
        document.undo_entries[-1].snapshot.positions[4] = (500, 500)
    assert document.undo()
    assert document.positions == {4: (5, 5)}
    assert not document.dirty


def test_document_rejects_invalid_replacement_before_undo_or_mutation():
    document = GraphDocument()
    document.add_vertex((100, 100))
    before = document.snapshot()
    undo = document.undo_entries
    graph = Graph()
    graph.add_vertex(9)

    with pytest.raises(GraphError):
        document.replace(graph, {9: (-1, 100)})
    assert document.snapshot() == before
    assert document.undo_entries == undo
    assert document.dirty


def test_document_failed_edit_does_not_consume_undo():
    document = GraphDocument()
    document.add_vertex((100, 100))
    before = document.snapshot()
    undo = document.undo_entries
    with pytest.raises(GraphError):
        document.add_edge(1, 99, 3)
    assert document.snapshot() == before
    assert document.undo_entries == undo


def test_document_drag_records_one_snapshot_for_multiple_positions():
    document = GraphDocument()
    document.add_vertex((100.04, 100.06))
    document.mark_clean()
    before = len(document.undo_entries)
    document.save_undo()
    for x in (101.04, 102.04, 103.04):
        document.move_vertex(1, (x, 100.06), record_undo=False)
    assert len(document.undo_entries) == before + 1
    assert document.undo()
    assert document.positions == {1: (100.04, 100.06)}
    assert not document.dirty


def test_document_save_failure_keeps_path_and_dirty_baseline(tmp_path, monkeypatch):
    document = GraphDocument()
    document.add_vertex((5, 5))
    original = tmp_path / "original.json"
    document.save(original)
    document.move_vertex(1, (6, 6))

    def fail_replace(*args):
        raise OSError("test write failure")

    monkeypatch.setattr("app.core.graph_storage.os.replace", fail_replace)
    with pytest.raises(OSError):
        document.save(tmp_path / "new.json")
    assert document.file_path == original
    assert document.dirty
    assert load_graph(original)[1] == {1: (5, 5)}
    assert document.undo()
    assert not document.dirty


def test_document_undo_limit_and_initial_empty_state():
    document = GraphDocument(GraphGeometry(width=10000))
    assert not document.undo()
    for vertex in range(60):
        document.add_vertex((vertex * 60, 100))
    assert len(document.undo_entries) == 50
    for _ in range(50):
        assert document.undo()
    assert len(document.graph.vertices) == 10
    assert not document.undo()
