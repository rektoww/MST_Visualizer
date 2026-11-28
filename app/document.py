from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import hypot
from pathlib import Path
from types import MappingProxyType

from app.core.edge import Edge
from app.core.exceptions import GraphError
from app.core.graph import Graph, is_number
from app.core.graph_storage import save_graph


type Position = tuple[float, float]


@dataclass(frozen=True)
class GraphGeometry:
    left: float = 0
    top: float = 0
    width: float = 1200
    height: float = 900
    minimum_distance: float = 50

    def contains(self, position: Position) -> bool:
        x, y = position
        return (is_number(x) and is_number(y)
                and self.left <= x <= self.left + self.width
                and self.top <= y <= self.top + self.height)

    def separated(self, first: Position, second: Position) -> bool:
        return hypot(first[0] - second[0], first[1] - second[1]) >= self.minimum_distance

    def can_place(self, position: Position, positions: dict[int, Position], exclude: int | None = None) -> bool:
        return self.contains(position) and all(
            self.separated(position, other) for vertex, other in positions.items() if vertex != exclude
        )

    def validate(self, positions: dict[int, Position]) -> None:
        checked = {}
        for vertex, position in positions.items():
            self.validate_vertex(vertex, position, checked)
            checked[vertex] = position

    def validate_vertex(self, vertex: int, position: Position, positions: dict[int, Position]) -> None:
        if not self.contains(position):
            raise GraphError("Вершина находится за пределами полотна",
                             code="loaded_vertex_out_of_bounds", vertex_id=vertex)
        for other, other_position in positions.items():
            if other != vertex and not self.separated(position, other_position):
                raise GraphError("Вершины слишком близко", code="loaded_vertices_too_close",
                                 first=other, second=vertex)


@dataclass(frozen=True)
class GraphSnapshot:
    vertices: tuple[int, ...]
    edges: tuple[Edge, ...]
    positions: Mapping[int, Position]

    def matches(self, other: "GraphSnapshot") -> bool:
        return (self.vertices == other.vertices and frozenset(self.edges) == frozenset(other.edges)
                and self.positions == other.positions)

    def restore_graph(self) -> Graph:
        graph = Graph()
        for vertex in self.vertices:
            graph.add_vertex(vertex)
        for edge in self.edges:
            graph.add_edge(edge.start, edge.end, edge.weight)
        return graph


@dataclass(frozen=True)
class UndoEntry:
    snapshot: GraphSnapshot
    file_path: Path | None
    clean_snapshot: GraphSnapshot
    restore_file_path: bool


class GraphDocument:
    def __init__(self, geometry: GraphGeometry | None = None) -> None:
        self.geometry = geometry or GraphGeometry()
        self.graph = Graph()
        self._positions: dict[int, Position] = {}
        self.file_path: Path | None = None
        self._clean_snapshot = self.snapshot()
        self._undo_stack: list[UndoEntry] = []

    @property
    def positions(self) -> dict[int, Position]:
        return self._positions.copy()

    @property
    def undo_entries(self) -> tuple[UndoEntry, ...]:
        return tuple(self._undo_stack)

    @property
    def dirty(self) -> bool:
        return not self.snapshot().matches(self._clean_snapshot)

    def snapshot(self) -> GraphSnapshot:
        return GraphSnapshot(tuple(sorted(self.graph.vertices)), self.graph.edges, MappingProxyType(self.positions))

    def save_undo(self, restore_file_path: bool = False) -> None:
        self._remember(self.snapshot(), restore_file_path)

    def _remember(self, snapshot: GraphSnapshot, restore_file_path: bool = False) -> None:
        self._undo_stack.append(UndoEntry(snapshot, self.file_path, self._clean_snapshot, restore_file_path))
        if len(self._undo_stack) > 50:
            self._undo_stack.pop(0)

    def undo(self) -> bool:
        if not self._undo_stack:
            return False
        entry = self._undo_stack.pop()
        self.graph = entry.snapshot.restore_graph()
        self._positions = dict(entry.snapshot.positions)
        if entry.restore_file_path and (entry.file_path is None or entry.file_path != self.file_path):
            self.file_path = entry.file_path
            self._clean_snapshot = entry.clean_snapshot
        return True

    def mark_clean(self) -> None:
        self._clean_snapshot = self.snapshot()
        for index, entry in enumerate(self._undo_stack):
            if entry.restore_file_path and entry.file_path == self.file_path:
                self._undo_stack[index] = replace(entry, clean_snapshot=self._clean_snapshot)

    def save(self, path: Path) -> None:
        save_graph(self.graph, self.positions, path)
        self.file_path = path
        self.mark_clean()

    def replace(self, graph: Graph, positions: dict[int, Position],
                file_path: Path | None = None, *, clean: bool = True) -> None:
        if set(positions) != set(graph.vertices):
            raise GraphError("Координаты вершин не соответствуют графу", code="graph_invalid_positions")
        self.geometry.validate(positions)
        self.save_undo(restore_file_path=True)
        self.graph = graph
        self._positions = positions.copy()
        self.file_path = file_path
        self._clean_snapshot = self.snapshot() if clean else GraphSnapshot((), (), MappingProxyType({}))
        if clean and file_path is not None:
            self.mark_clean()

    def add_vertex(self, position: Position) -> int:
        vertex = max(self.graph.vertices, default=0) + 1
        self.geometry.validate_vertex(vertex, position, self._positions)
        snapshot = self.snapshot()
        self.graph.add_vertex(vertex)
        self._positions[vertex] = position
        self._remember(snapshot)
        return vertex

    def remove_vertex(self, vertex: int) -> None:
        snapshot = self.snapshot()
        self.graph.remove_vertex(vertex)
        del self._positions[vertex]
        self._remember(snapshot)

    def add_edge(self, start: int, end: int, weight: float) -> None:
        snapshot = self.snapshot()
        self.graph.add_edge(start, end, weight)
        self._remember(snapshot)

    def remove_edge(self, start: int, end: int) -> None:
        snapshot = self.snapshot()
        self.graph.remove_edge(start, end)
        self._remember(snapshot)

    def set_edge_weight(self, start: int, end: int, weight: float) -> None:
        snapshot = self.snapshot()
        self.graph.set_edge_weight(start, end, weight)
        self._remember(snapshot)

    def move_vertex(self, vertex: int, position: Position, *, record_undo: bool = True) -> None:
        self.geometry.validate_vertex(vertex, position, self._positions)
        if self._positions[vertex] == position:
            return
        if record_undo:
            self.save_undo()
        self._positions[vertex] = position
