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


def test_completion_reachable_memoizes_ancestor_chains_per_publication_phase() -> None:
    from pyrolyze.compiler import load_transformed_namespace
    from pyrolyze.runtime import RenderContext, dirtyof
    from tests.external_store_test_utils import StoreProbe

    store = StoreProbe("show", True, [])
    post_commit_reachable: list[bool] = []
    namespace = load_transformed_namespace(
        """
from pyrolyze.api import UIElement, call_native, pyrolyze, use_grip

@pyrolyze
def leaf(depth: int) -> None:
    if depth > 0:
        leaf(depth - 1)
    else:
        call_native(UIElement)(kind="label", props={"text": "deep"})

@pyrolyze
def panel() -> None:
    show = use_grip(source)
    if show:
        leaf(6)
""",
        module_name="tests.reachable_phase_memo",
        globals_dict={"source": store.ref()},
    )
    root = RenderContext()
    panel = namespace["panel"]
    try:
        root.mount(lambda: panel._pyrolyze_meta._func(root, dirtyof()))
        completion = root._field_only_completion
        # Locate deepest nested RenderContext
        deep_states = [
            s
            for s in completion._published_states()
            if type(s) is type(root) and s is not root
        ]
        assert len(deep_states) == 7
        deepest = deep_states[-1]

        # Count parent children_state reads during repeated _reachable queries in an active completion snapshot
        reads = 0
        orig_children = type(root).children_state.fget  # type: ignore[attr-defined]
        assert orig_children is not None

        completion._in_completion = True
        try:
            assert completion._reachable(deepest, current=True) is True
            cached = completion._snapshots.reachable
            assert len(cached) >= 7
        finally:
            completion._in_completion = False

        # Verify retirement transitions current=True from True (pre-commit) to False (post-commit callback)
        def record_post_commit() -> None:
            post_commit_reachable.append(completion._reachable(deepest, current=True))

        completion._callbacks.append((root, record_post_commit))
        store.notify(False)
        root.run_pending_invalidations()
        assert post_commit_reachable == [False]
    finally:
        root.unmount()
