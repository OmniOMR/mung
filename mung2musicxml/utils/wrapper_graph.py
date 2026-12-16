from typing import Callable, TypeVar, Generic, Self, Optional, Iterable
from collections import defaultdict, deque
from fractions import Fraction
from queue import PriorityQueue
from typing import Any
from enum import Enum
from pathlib import Path
import numpy as np
import itertools

from .topological_sort import topological_sort
from ..logger import logger


T = TypeVar("T")


class WrapperNode(Generic[T]):
    def __init__(
            self,
            obj: T,
            start: int | Fraction = 0,
            duration: int | Fraction = 1,
            priority: int = 0,
            repr_gen: Optional[Callable[[Self], str]] = None
        ):
        self.obj: T = obj
        self.children: list["WrapperNode"] = []
        self.parents: list["WrapperNode"] = []
        self.start = start if isinstance(start, Fraction) else Fraction(start)
        self.duration = duration if isinstance(duration, Fraction) else Fraction(duration)
        self.priority = priority
        self._repr_gen = repr_gen

    def __repr__(self):
        if self._repr_gen is None:
            return str(self.obj)
        else:
            return self._repr_gen(self)

    @property
    def end(self) -> Fraction:
        return self.start + self.duration


class WrapperGraph:
    def __init__(self, nodes: list[WrapperNode] | set[WrapperNode]) -> None:
        self._nodes = list(nodes)
    
    def __getitem__(self, index: int) -> WrapperNode:
        assert -1 < index < len(self)
        return self._nodes[index]

    def __iter__(self):
        return (self[i] for i in range(len(self)))
    
    def __len__(self) -> int:
        return len(self._nodes)

    def __str__(self) -> str:
        edges = ', '.join(itertools.chain.from_iterable((f'({parent}, {child})' for child in parent.children) for parent in self))
        return (
            f"{self.__class__.__name__}"
            f"(nodes=[{', '.join([str(x) for x in self])}], "
            f"edges=[{edges}])"
        )
    
    @classmethod
    def from_other_graph(
        cls,
        nodes: list[T],
        get_neighbors: Callable[[T], list[T]],
        get_start: Optional[Callable[[T], int | Fraction]] = None,
        get_duration: Optional[Callable[[T], int | Fraction]] = None,
        get_priority: Optional[Callable[[T], int]] = None,
        repr_gen: Optional[Callable[[WrapperNode], str]] = None
    ) -> Self:
        return cls(cls.build_graph(nodes, get_neighbors, get_start, get_duration, get_priority, repr_gen))
    
    @staticmethod
    def _default_get_start(_: T) -> Fraction:
        return Fraction(1)
        
    @staticmethod
    def _default_get_duration(_: T) -> Fraction:
        return Fraction(1)
    
    @staticmethod
    def _default_get_priority(obj: T) -> int:
        return id(obj)

    @staticmethod
    def build_graph(
        objects: list[T],
        get_neighbors: Callable[[T], list[T]],
        get_start: Optional[Callable[[T], int | Fraction]] = None,
        get_duration: Optional[Callable[[T], int | Fraction]] = None,
        get_priority: Optional[Callable[[T], int]] = None,
        repr_gen: Optional[Callable[[WrapperNode], str]] = None
        ) -> list[WrapperNode]:
        """
        Build a graph of Node wrappers around given objects.

        :param objects: list of original objects
        :param get_neighbors: function mapping object -> list of neighbor objects
        :return: list of Node instances, each linked to its neighbors
        """
        if get_start is None:
            get_start = WrapperGraph._default_get_start
        if get_duration is None:
            get_duration = WrapperGraph._default_get_duration
        if get_priority is None:
            get_priority = WrapperGraph._default_get_priority
        
        # First create a mapping from original object to its Node
        obj_to_node: dict[T, WrapperNode] = dict()
        for obj in objects:
            start, duration, priority = get_start(obj), get_duration(obj), get_priority(obj)
            obj_to_node[obj] = WrapperNode(obj, start, duration, priority, repr_gen=repr_gen)
            
        # Then populate neighbor relationships
        for obj, node in obj_to_node.items():
            for neigh in get_neighbors(obj):
                if neigh in obj_to_node:  # only link if neighbor is in our object set
                    node.children.append(obj_to_node[neigh])
                    obj_to_node[neigh].parents.append(node)

        return list(obj_to_node.values())
    
    def get_components(self) -> list["WrapperGraph"]:
        """
        Separate a DAG into weakly connected components.
        
        :param nodes: list of Node objects (graph may not be fully connected)
        :return: list of sets, each set is a weakly connected component
        """
        visited = set()
        components = []

        for node in self._nodes:
            if node not in visited:
                # BFS/DFS to collect component
                stack = [node]
                comp = set()
                while stack:
                    curr = stack.pop()
                    if curr not in visited:
                        visited.add(curr)
                        comp.add(curr)
                        # Neighbors in both directions
                        neighbors = set(curr.children)
                        neighbors.update(n for n in self._nodes if curr in n.children)
                        stack.extend(neighbors)
                components.append(comp)

        return [WrapperGraph(x) for x in components]
    
    def topological_sort(self) -> list[WrapperNode]:
        return topological_sort(self._nodes, lambda p, c: c in p.children)
    
    def add_edge(self, parent: WrapperNode, child: WrapperNode) -> None:
        child.parents.append(parent)
        parent.children.append(child)

    def schedule_and_find_width(self) -> list[WrapperNode]:
        """
        Compute schedule (start, end) for each node,
        maximum width (overlap),
        and the set of nodes active at that max width.
        """
        class EventType(Enum):
            START = +1
            END = -1

            def __lt__(self, other: Any) -> bool:
                assert isinstance(other, EventType)
                return self.value < other.value
        
        class Event:
            def __init__(
                    self,
                    onset: Fraction,
                    e_type: EventType,
                    node: WrapperNode
                ):
                self.onset = onset
                self.e_type = e_type
                self.node = node

            def __lt__(self, other: Any) -> bool:
                assert isinstance(other, Event)
                return (self.onset, self.e_type) < (other.onset, other.e_type)
            
            def __repr__(self) -> str:
                return f"Event({self.onset}, {self.e_type.value}, {self.node})"


        events: list[Event] = []
        for node in self:
            events.append(Event(node.start, EventType.START, node))
            events.append(Event(node.end, EventType.END, node))

        # at a point in time, always first deactivate nodes and than activate them
        # as the durations should be interpreted as [start, end)

        # A from 1 to 2, [1, 2), and B from 2 to 3, [2, 3), should not be active
        # at the same time, that's why we need to deactivate A first 
        # print([str(e) for e in events])
        events.sort()
        # print([str(e) for e in events])

        logger.debug(f"Found events sorted: {events}")

        max_width = 0
        active: set[WrapperNode] = set()
        max_active_snapshot: list[WrapperNode] = []

        for event in events:
            # print([str(e) for e in active])
            if event.e_type == EventType.START:
                active.add(event.node)
            elif event.e_type == EventType.END:
                active.remove(event.node)
            else:
                raise ValueError()

            if len(active) > max_width:
                max_width = len(active)
                max_active_snapshot = list(active)

        return max_active_snapshot

    def get_sources(self) -> list[WrapperNode]:
        indegree = {node: 0 for node in self}
        for node in self:
            for neigh in node.children:
                indegree[neigh] += 1
        
        return [node for node in self if indegree[node] == 0]
    
    def dag_layers(self) -> list[list[WrapperNode]]:
        """
        Return a layered decomposition of the DAG.
        Each layer contains nodes whose predecessors are all in earlier layers.
        """
        indegree = {node: 0 for node in self}
        for node in self:
            for neigh in node.children:
                indegree[neigh] += 1

        layers: list[list[WrapperNode]] = []
        q = deque([n for n in self if indegree[n] == 0])

        while q:
            layer = list(q)
            layers.append(layer)
            next_q = deque()

            while q:
                u = q.popleft()
                for v in u.children:
                    indegree[v] -= 1
                    if indegree[v] == 0:
                        next_q.append(v)

            q = next_q

        return layers
    
    def assign_voices(
            self,
            groups: Optional[Iterable[Iterable[WrapperNode]]] = None,
            output_file: Optional[Path | str] = None,
            fps: int = 1
        ) -> dict[WrapperNode, int]:
        return assign_voices(
            self,
            groups=groups,
            output_file=output_file,
            fps=fps
        )


def build_groupmates_map(groups: Iterable[Iterable[T]]) -> defaultdict[T, set[T]]:
    """
    Given a list of groups (each a list of objects), return a dictionary where
    each key is an object, and its value is a list of all other objects that 
    appear with it in the same group(s).
    """
    groupmates = defaultdict(set)
    
    for group in groups:
        for obj in group:
            # add all others from the same group except itself
            others = set(group) - {obj}
            groupmates[obj].update(others)

    return groupmates


def assign_voices(
        graph: WrapperGraph,
        groups: Optional[Iterable[Iterable[WrapperNode]]] = None,
        output_file: Optional[Path | str] = None,
        fps: int = 1
) -> dict[WrapperNode, int]:
    """
    Assign voices to each node in the schedule.

    Finds the widest place in graph - where the most voices overlap,
    and then propagates voices from these nodes to others using a greedy
    approach. The node with the lowest voice propagates first.

    Groups specified will have the same voice assigned.
    Every two nodes in a group must not be parallel.

    :param graph: A graph instance.
    :param groups: List of groups of notes the must have the same voice.
    :param output_file: If specified, the visualization is saved to this file as GIF.
    :param fps: Output GIF fps count.
    :return: dict[node] -> assigned voice id.
    """
    def compute_next_voice(
            nodes: list[WrapperNode],
            voices: dict[WrapperNode, int],
            base_voice: int
    ) -> int:
        max_voice = max([node_voice + 1 for node in nodes if (node_voice := voices.get(node)) is not None], default=base_voice)
        return max(base_voice, max_voice)
    
    # setup algorithm helper structures
    voices: dict[WrapperNode, int] = {}
    if groups is None:
        groups = [[]]
    else:
        groups = [list(group) for group in groups]

    valid_groups = []
    for group in groups:
        nodes_by_start: defaultdict[Fraction, list[WrapperNode]] = defaultdict(list)
        for node in group:
            nodes_by_start[node.start].append(node)
        duplicate_starts = {
            start: nodes for start, nodes in nodes_by_start.items() if len(nodes) > 1
        }
        if duplicate_starts:
            conflicts = "; ".join(
                f"onset {start}: {[str(node) for node in nodes]}"
                for start, nodes in duplicate_starts.items()
            )
            logger.warning(
                "Ignoring voice-propagation group with duplicate onsets; "
                f"its subevents will be assigned voices independently. Conflicts: {conflicts}"
            )
        else:
            valid_groups.append(group)

    operations: list[tuple[str, dict[WrapperNode, int], tuple[WrapperNode, WrapperNode], str]] = []
    group_mapping = build_groupmates_map(valid_groups)
    
    # find widest place in graph
    widest_nodes = graph.schedule_and_find_width()
    widest_sorted = sorted(widest_nodes, key=lambda n: (n.priority, id(n)))

    def process_group_member(group_member: WrapperNode, current_node_voice: int) -> None:
        if group_member not in voices:
            logger.debug(f"Extending voice {current_node_voice} to {group_member}, group member")
            voices[group_member] = current_node_voice
            q.put((current_node_voice, id(group_member), group_member))
            operations.append((
                f"Assign {group_member} -> voice {voices[group_member]}",
                voices.copy(),
                (node, group_member),
                "green"
            ))
    
    q: PriorityQueue[tuple[int, int, WrapperNode]] = PriorityQueue()
    for voice_id, node in enumerate(widest_sorted, start=1):
        voices[node] = voice_id
        q.put((voice_id, id(node), node))
        for group_member in group_mapping[node]:
            process_group_member(group_member, voice_id)
    
    # connect all possible components with a start node
    # add it to graph
    start_node = WrapperNode("__START__", duration=0, priority=-1)
    for source in graph.get_sources():
        graph.add_edge(start_node, source)
    new_graph = WrapperGraph(graph._nodes + [start_node])

    if len(widest_sorted) == 0:
        return voices

    

    while not q.empty():
        current_node_voice, _, node = q.get()

        # process group members
        for group_member in group_mapping[node]:
            process_group_member(group_member, current_node_voice)
        
        # process children, forward
        c_children = sorted(node.children, key=lambda n: n.priority)
        children_voice = compute_next_voice(c_children, voices, current_node_voice)
        for child in c_children:
            if child not in voices:
                voices[child] = children_voice
                q.put((children_voice, id(child), child))
                operations.append((
                    f"Assign {child} -> voice {voices[child]}",
                    voices.copy(),
                    (node, child),
                    "red"
                ))
                children_voice += 1
        
        # process parents, backward
        c_parents = sorted(node.parents, key=lambda n: n.priority)
        parents_voice = compute_next_voice(c_parents, voices, current_node_voice)
        for parent in c_parents:
            if parent not in voices:
                voices[parent] = parents_voice
                q.put((parents_voice, id(parent), parent))
                operations.append((
                    f"Assign {parent} -> voice {voices[parent]}",
                    voices.copy(),
                    (parent, node),
                    "blue"
                ))
                parents_voice += 1
    
    if output_file is None:
        voices.pop(start_node)
        return voices
    
    # visualization part
    import networkx as nx
    from io import BytesIO
    import matplotlib.pyplot as plt
    import imageio

    G = nx.DiGraph()
    for node in new_graph:
        G.add_node(node)
        for neigh in node.children:
            G.add_edge(node, neigh)

    layers = new_graph.dag_layers()
    num_layers = len(layers)
    max_height = max(len(x) for x in layers)

    pos: dict["WrapperNode", np.ndarray] = {}
    
    for l, layer in enumerate(layers):
        layer = sorted(layer, key=lambda n: voices[n])
        for n, node in enumerate(layer):
            
            pos[node] = np.array([l / num_layers, - n / max_height]) # - len(layer) / max_height / 2])

    frames: list[bytes] = []

    default_color = "#0065bf"
    colors: defaultdict[int, str] = defaultdict(lambda: default_color)
    colors[1] = default_color
    colors[2] = "#007f00"
    colors[3] = "#c53f00"
    colors[4] = "#c31989"


    def make_frame(
            step_desc: str,
            voices: dict[WrapperNode, int],
            highlight_edge: Optional[tuple] = None,
            highlight_color: str = "red"
        ):
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.set_title(step_desc)

        # draw all edges in gray
        nx.draw_networkx_edges(G, pos, edgelist=G.edges(), ax=ax,
                               arrowstyle="->", arrowsize=15, width=1.5, edge_color="gray",
                               min_source_margin=10, min_target_margin=10)

        # highlight a specific edge if provided
        if highlight_edge:
            nx.draw_networkx_edges(G, pos, edgelist=[highlight_edge], ax=ax,
                                   edge_color=highlight_color, width=2.5, arrowstyle="->", arrowsize=20)

        # draw nodes
        assigned = [n for n in G.nodes if n in voices]
        unassigned = [n for n in G.nodes if n not in voices]

        for node in assigned:
            nx.draw_networkx_nodes(G, pos, nodelist=[node], node_color=colors[voices[node]],
                               edgecolors="black", node_size=800, ax=ax)
        nx.draw_networkx_nodes(G, pos, nodelist=unassigned, node_color="white",
                               edgecolors="black", node_size=800, ax=ax)

        labels = {n: f"{n}\n({voices[n]})" for n in assigned}
        nx.draw_networkx_labels(G, pos, labels=labels, font_size=8, ax=ax)
        labels_unassigned = {n: str(n) for n in unassigned}
        nx.draw_networkx_labels(G, pos, labels=labels_unassigned, font_size=8, ax=ax)

        ax.axis("off")
        buf = BytesIO()
        plt.savefig(buf, format="png")
        plt.close(fig)
        frames.append(buf.getvalue())
    
    for desc, c_voices, edge, color in operations:
        make_frame(desc, c_voices, edge, color)

    if isinstance(output_file, str):
        output_file = Path(output_file)
    
    output_file.parent.mkdir(parents=True, exist_ok=True)

    imageio.mimsave(output_file, [imageio.v2.imread(f) for f in frames], fps=fps)
    voices.pop(start_node)
    
    return voices


def build_large_graph():
    durations = {
        "A": 2, "B": 2, "C": 3, "D": 2, "E": 1,
        "F": 2, "G": 2, "H": 3
    }
    priorities = {k: i for i, k in enumerate(durations.keys(), start=1)}
    edges = [
        ("A", "B"), ("A", "C"),
        ("B", "D"), ("B", "E"),
        ("C", "F"),
        ("D", "G"), ("E", "G"),
        ("F", "H"), ("G", "H")
    ]

    def get_neighbors(x): return [v for u, v in edges if u == x]
    def get_duration(x): return durations[x]
    def get_priority(x): return priorities[x]

    nodes = WrapperGraph.build_graph(list(durations.keys()), get_neighbors, get_duration)
    for n in nodes:
        n.priority = get_priority(n.obj)
    return WrapperGraph(nodes)

if __name__ == "__main__":

    durations = {"A": 2, "B": 3, "C": 1}
    priorities = {"A": 1, "B": 2, "C": 3}
    edges = [("A", "B"), ("B", "C")]

    def get_neighbors(x): return [v for u, v in edges if u == x]
    def get_duration(x): return durations[x]
    def get_priority(x): return priorities[x]

    nodes = WrapperGraph.build_graph(list(durations.keys()), get_neighbors, get_duration)
    for n in nodes:
        n.priority = get_priority(n.obj)

    g = build_large_graph()
    # Nodes
    A = WrapperNode("A", priority=1)
    B = WrapperNode("B", priority=2)
    C = WrapperNode("C", priority=3)
    D = WrapperNode("D", priority=4)
    E = WrapperNode("E", priority=5)
    F = WrapperNode("F", priority=6)
    G = WrapperNode("G", priority=7)

    # Edges (A splits into B and C, which join into D, then split again)
    A.children = [B, C]
    B.children = [D]
    C.children = [D]
    D.children = [E, F]
    E.children = [G]
    F.children = [G]

    graph1 = [A, B, C, D, E, F, G]
    widest_nodes1 = [D]  # the widest layer in this DAG
    # g = WrapperGraph(graph1)

    U = WrapperNode("U", priority=1)
    V = WrapperNode("V", priority=2)
    W = WrapperNode("W", priority=3)
    X = WrapperNode("X", priority=4)
    Y = WrapperNode("Y", priority=5)
    Z = WrapperNode("Z", priority=6)
    AA = WrapperNode("AA", priority=7)
    BB = WrapperNode("BB", priority=8)

    U.children = [V, W]
    V.children = [X, Y]
    W.children = [Y, Z]
    X.children = [AA]
    Y.children = [AA, BB]
    Z.children = [BB]

    graph4 = [U, V, W, X, Y, Z, AA, BB]
    widest_nodes4 = [Y]  # widest layer

    U = WrapperNode("U", priority=1)
    V = WrapperNode("V", priority=2)
    W = WrapperNode("W", priority=3)
    X = WrapperNode("X", priority=4)
    Y = WrapperNode("Y", priority=5)
    Z = WrapperNode("Z", priority=6)
    AA = WrapperNode("AA", priority=7)
    BB = WrapperNode("BB", priority=8)

    U.children = [V, W]
    V.children = [X, Y]
    W.children = [Y, Z]
    X.children = [AA]
    Y.children = [AA, BB]
    Z.children = [BB]

    graph4 = [U, V, W, X, Y, Z, AA, BB]
    widest_nodes4 = [Y]  # widest layer

    M = WrapperNode("M", priority=1, duration=1)
    N = WrapperNode("N", priority=2, duration=1)
    O = WrapperNode("O", priority=3, duration=1)
    P = WrapperNode("P", priority=4, duration=2)
    Q = WrapperNode("Q", priority=5, duration=1)
    R = WrapperNode("R", priority=6, duration=1)
    S = WrapperNode("S", priority=7, duration=1)
    T = WrapperNode("T", priority=8, duration=1)
    U = WrapperNode("U", priority=9, duration=1)
    V = WrapperNode("V", priority=10, duration=1)
    W = WrapperNode("W", priority=11, duration=1)
    X = WrapperNode("X", priority=12, duration=2)

    M.children = [N, O]
    N.children = [P, Q]
    O.children = [Q ,V, X]
    # P.neighbors = [S]
    Q.children = [S]
    # R.neighbors = [T]
    U.children = [O]
    V.children = [R]
    W.children = [T]
    # R.neighbors = [W]
    # X.neighbors = [T]


    graph3 = [M, N, O,P, Q, R, S, T, U, V, W, X]

    g = WrapperGraph(graph3)

    width, times, widest = g.schedule_and_find_width()
    voices = assign_voices(g, output_file="schedule.gif")
