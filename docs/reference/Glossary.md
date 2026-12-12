# Glossary

- boundary
  - a rerunnable execution unit managed by `RenderContext`
- committed UI
  - the last successfully committed tuple of `UIElement` values for a context
- component ref
  - a callable with `_pyrolyze_meta`, typed as `ComponentRef[...]`
- container
  - a component that accepts child content in a `with` block. An
    [authored container](../guide/composite-panels.md) can emit several
    sibling widgets and direct its caller's children to different regions.
- keyed loop
  - a structural looping context that manages keyed item identity
- mount point
  - a named backend attachment site that can receive emitted native children
- mount selector
  - a runtime selector value consumed by `mount(...)` to choose a mount point
- mount advertisement
  - a key declared by `advertise_mount(...)` for a destination. It is local
    to the native container unless the component sets `expose=True`.
- forwarded mount
  - a name an outer component explicitly publishes for a destination
    exposed by one particular nested component call
- default advert
  - a mount advertisement marked with `default=True`, used when resolving
    `with mount(default):` for children on that surface. An exposed default
    also receives ordinary children from the caller.
- loop item
  - a child context for one keyed loop item
- render owner
  - the context that receives emitted UI at commit time
- slotted helper
  - a helper whose calls lower through `ctx.slot_expr(...)` so they rerun only
    when their inputs change, usually marked with `@pyrolyze_slotted`
- slot
  - a runtime-owned identity point represented by `SlotId`
- structural owner
  - the context that owns child contexts, visitation, and teardown
