from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest


def test_completion_lookup_uses_declared_context_fields(monkeypatch: Any) -> None:
    from pyrolyze.runtime import context_lifecycle as runtime
    from pyrolyze.runtime.context_state_lcm import completion_lookup

    root = runtime.RenderContext()
    completion = root._field_only_completion

    def reject_lookup(*args: Any) -> Any:
        raise AssertionError("completion lookup must not probe attribute names")

    monkeypatch.setattr(completion_lookup, "getattr", reject_lookup, raising=False)
    assert completion_lookup._completion_of(None) is None
    assert completion_lookup._completion_of(root) is completion


def test_mount_collectors_share_one_local_graph_walk(monkeypatch: Any) -> None:
    from pyrolyze.runtime import context_lifecycle as runtime
    from pyrolyze.runtime.context_state_lcm import render_completion

    root = runtime.RenderContext()
    original = render_completion._graph_states
    walks: list[object] = []

    def walk(render: Any, **kwargs: Any) -> Any:
        walks.append(render)
        return original(render, **kwargs)

    monkeypatch.setattr(render_completion, "_graph_states", walk)
    root._field_only_completion._advertisements_for(
        root, current=False
    )
    assert len(walks) == 1


@dataclass
class GraphNode:
    children: dict[int, GraphNode] = field(default_factory=dict)
    reads: int = 0
    committed: GraphNode | None = None

    @property
    def children_state(self) -> dict[int, GraphNode]:
        self.reads += 1
        return self.children

    @property
    def current(self) -> GraphNode:
        return self if self.committed is None else self.committed


@pytest.mark.parametrize("count", [10, 100, 1000])
def test_overlapping_completion_roots_are_walked_once(
    monkeypatch: Any, count: int
) -> None:
    from pyrolyze.runtime.context_state_lcm import render_completion

    monkeypatch.setattr(render_completion, "ContextBaseStateMgr", GraphNode)
    leaves = [GraphNode() for _ in range(count)]
    root = GraphNode(dict(enumerate(leaves)))
    detached = GraphNode()
    states = render_completion._graph_states_many(
        (root, *leaves, detached), current=False
    )
    assert states == (root, *leaves, detached)
    assert all(node.reads == 1 for node in states)


def test_graph_walk_views_and_later_mutations_are_independent(monkeypatch: Any) -> None:
    from pyrolyze.runtime.context_state_lcm import render_completion

    monkeypatch.setattr(render_completion, "ContextBaseStateMgr", GraphNode)
    accepted = GraphNode()
    candidate = GraphNode()
    root = GraphNode({0: candidate}, committed=GraphNode({0: accepted}))
    assert render_completion._graph_states_many((root,), current=True)[1] is accepted
    assert render_completion._graph_states_many((root,), current=False)[1] is candidate
    replacement = GraphNode()
    root.children = {0: replacement}
    assert render_completion._graph_states_many((root,), current=False)[1] is replacement


def test_nested_completion_roots_do_not_repeat_descendant_walks(
    monkeypatch: Any,
) -> None:
    from pyrolyze.runtime.context_state_lcm import render_completion

    monkeypatch.setattr(render_completion, "ContextBaseStateMgr", GraphNode)
    roots = [GraphNode() for _ in range(40)]
    for parent, child in zip(roots, roots[1:]):
        parent.children[0] = child
    render_completion._graph_states_many(roots, current=False)
    assert all(node.reads == 1 for node in roots)


def test_render_local_walk_excludes_nested_render_subtrees(monkeypatch: Any) -> None:
    from pyrolyze.runtime.context_state_lcm import render_completion

    @dataclass
    class RenderNode(GraphNode):
        pass

    monkeypatch.setattr(render_completion, "ContextBaseStateMgr", GraphNode)
    monkeypatch.setattr(render_completion, "RenderContextStateMgr", RenderNode)
    nested_leaf = GraphNode()
    nested = RenderNode({0: nested_leaf})
    local_leaf = GraphNode()
    root = RenderNode({0: local_leaf, 1: nested})
    states = render_completion._graph_states(root, current=False, render_local=True)
    assert len(states) == 2
    assert states[0] is root and states[1] is local_leaf
    assert nested.reads == nested_leaf.reads == 0
