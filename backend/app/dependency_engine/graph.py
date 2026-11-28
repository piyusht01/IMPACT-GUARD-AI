"""NetworkX-backed directed dependency graph engine with cycle-safe impact traversal."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Sequence, Set, Tuple

import networkx as nx

from app.models.entities import Component, DependencyEdge


@dataclass
class TraversalHit:
    component: Component
    depth: int
    path_ids: List[str]
    path_names: List[str]
    edge_confidences: List[str]
    edge_reasons: List[str]
    weakest_confidence: str
    evidence_source: str


_CONFIDENCE_RANK = {"UNKNOWN": 0, "INFERRED": 1, "CONFIRMED": 2}


def weakest_confidence(confidences: Sequence[str]) -> str:
    """Return the lowest confidence level along a dependency path."""
    if not confidences:
        return "UNKNOWN"
    return min(confidences, key=lambda c: _CONFIDENCE_RANK.get(c, 0))


class DependencyGraphEngine:
    """Directed dependency graph where edge (A -> B) means A depends on B."""

    def __init__(
        self,
        components: Sequence[Component],
        edges: Sequence[DependencyEdge],
    ) -> None:
        self.graph = nx.DiGraph()
        self.components_by_id: Dict[str, Component] = {}
        self.edges_by_pair: Dict[Tuple[str, str], DependencyEdge] = {}

        for comp in components:
            self.components_by_id[comp.id] = comp
            self.graph.add_node(
                comp.id,
                name=comp.name,
                qualified_name=comp.qualified_name,
                component_type=comp.component_type,
                file_path=comp.file_path,
            )

        for edge in edges:
            if edge.source_id in self.components_by_id and edge.target_id in self.components_by_id:
                self.graph.add_edge(
                    edge.source_id,
                    edge.target_id,
                    id=edge.id,
                    relationship_type=edge.relationship_type,
                    evidence_source=edge.evidence_source,
                    confidence=edge.confidence,
                )
                self.edges_by_pair[(edge.source_id, edge.target_id)] = edge

    def detect_cycles(self, limit: int = 25) -> List[List[str]]:
        """Detect directed cycles without hanging on dense graphs."""
        cycles: List[List[str]] = []
        for idx, cycle in enumerate(nx.simple_cycles(self.graph)):
            if idx >= limit:
                break
            cycles.append(
                [self.components_by_id[nid].qualified_name for nid in cycle if nid in self.components_by_id]
            )
        return cycles

    def disconnected_component_ids(self) -> List[str]:
        """Return IDs of modules/components with zero cross-component dependency edges."""
        dep_graph = nx.DiGraph()
        for nid, data in self.graph.nodes(data=True):
            dep_graph.add_node(nid, **data)
        for u, v, data in self.graph.edges(data=True):
            if data.get("relationship_type") != "CONTAINS":
                dep_graph.add_edge(u, v)

        isolated: List[str] = []
        for nid, data in dep_graph.nodes(data=True):
            if data.get("component_type") == "MODULE":
                # A module is disconnected if neither it nor its contained symbols connect outside its file
                file_path = data.get("file_path")
                file_node_ids = [
                    cid for cid, c in self.components_by_id.items() if c.file_path == file_path
                ]
                has_external_dep = any(
                    dep_graph.in_degree(fid) > 0 or dep_graph.out_degree(fid) > 0
                    for fid in file_node_ids
                )
                if not has_external_dep:
                    isolated.append(nid)
            elif self.graph.in_degree(nid) == 0 and self.graph.out_degree(nid) == 0:
                isolated.append(nid)
        return isolated

    def reverse_impact_traversal(
        self,
        target_ids: Sequence[str],
        max_depth: int = 12,
    ) -> List[TraversalHit]:
        """Traverse reverse dependencies (who depends on target_ids) safely even with cycles."""
        seeds = [tid for tid in target_ids if tid in self.graph]
        if not seeds:
            return []

        visited: Set[str] = set(seeds)
        # Queue stores: (current_node_id, depth, path_ids_from_affected_to_target, confidences, reasons)
        queue: deque[Tuple[str, int, List[str], List[str], List[str]]] = deque()

        for seed in seeds:
            queue.append((seed, 0, [seed], [], []))

        hits: List[TraversalHit] = []

        while queue:
            current_id, depth, path_ids, confs, reasons = queue.popleft()
            if depth >= max_depth:
                continue

            # Predecessors are nodes u such that edge (u -> current_id) exists (u depends on current_id)
            for dep_id in self.graph.predecessors(current_id):
                if dep_id in visited:
                    continue
                visited.add(dep_id)
                edge_data = self.graph.get_edge_data(dep_id, current_id) or {}
                rel_type = edge_data.get("relationship_type", "DEPENDS_ON")
                conf = edge_data.get("confidence", "INFERRED")
                ev = edge_data.get("evidence_source", "graph")

                new_path_ids = [dep_id] + path_ids
                new_confs = [conf] + confs
                new_reasons = [f"{rel_type} ({ev})"] + reasons

                comp = self.components_by_id[dep_id]
                hits.append(
                    TraversalHit(
                        component=comp,
                        depth=depth + 1,
                        path_ids=new_path_ids,
                        path_names=[
                            self.components_by_id[nid].qualified_name for nid in new_path_ids
                        ],
                        edge_confidences=new_confs,
                        edge_reasons=new_reasons,
                        weakest_confidence=weakest_confidence(new_confs),
                        evidence_source=ev,
                    )
                )
                queue.append((dep_id, depth + 1, new_path_ids, new_confs, new_reasons))

        return hits

    def extract_subgraph(
        self, node_ids: Sequence[str]
    ) -> Tuple[List[Component], List[DependencyEdge]]:
        """Extract induced subgraph components and edges for visualization."""
        id_set = {nid for nid in node_ids if nid in self.components_by_id}
        nodes = [self.components_by_id[nid] for nid in id_set]
        edges: List[DependencyEdge] = []
        for u, v in self.graph.edges():
            if u in id_set and v in id_set:
                edge = self.edges_by_pair.get((u, v))
                if edge:
                    edges.append(edge)
        return nodes, edges
