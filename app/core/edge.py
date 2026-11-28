from dataclasses import dataclass

# frozen запрещает менять поля после создания
# dataclass позволяет не писать служебные методы
@dataclass(frozen=True)
class Edge:
    start: int
    end: int
    weight: float

