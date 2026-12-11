# Authored Container Mount Requirements

Status — draft for discussion.

The primary goal is to lift the single-root restriction on authored
`@pyrolyze` components used in `with` statements. These components can already
emit several sibling widgets when called normally. Supporting the same in a
`with` statement lets a composite act as one widget at the call site while
building its own widget hierarchy without requiring an extra native wrapper.

The composite can expose a default mount for unqualified caller children and
advertise named mounts for specific parts of its layout. A mount can be at a
root or deeper in the hierarchy, so callers can supply content without
depending on the layout.

For example, a workspace panel can emit a header, a main area, and a footer
as siblings. Its header can offer separate destinations for a title accessory
and actions. The caller supplies ordinary content to the main area and uses
named mounts for the other regions. The workspace owns the layout and can
rearrange it while preserving what those destinations mean to the caller.

Use this panel as the first example of an opt-in themeable widget family.
Grip supplies the active theme as live application state. The panel and its
theme-aware children use the same theme schema on every backend.

## Author-visible Behavior

- **Multiple roots.** An authored container may emit sibling roots. Those
  roots appear in emission order and follow the enclosing parent's normal
  attachment and cardinality rules. The container can work without an extra
  native wrapper. Both direct references and passed components must work.
  A `with` invocation requires at least one eligible root even with an empty
  caller body. Keep the existing eligibility rules for how authored calls
  produce roots, including rejection when roots are emitted only through
  structural slots such as keyed loops.
- **Named destinations.** The caller can select a named mount with
  `with mount(mount_key(key)):`. The selector identifies the advertised key,
  which can refer to a root or to a destination hosted inside a root. A caller
  using only named mounts can omit a default.
- **Explicit exposure.** Use `advertise_mount(..., expose=True)` to publish a
  mount to callers of the authored component. The default, `expose=False`,
  declares a native-local advertisement. A nested component's exposed mounts
  are visible to its direct caller. They are visible to callers of the outer
  component only when it explicitly forwards them. Forwarding identifies
  the specific child invocation and public mount key. The outer component
  chooses the name its own callers see.
- **Default destination.** An exposed advertisement with `default=True`
  takes precedence for unqualified caller children and caller-side
  `mount(default)`. For several emitted roots and no exposed default, infer
  the default only when exactly one root has a native default child mount.
  A sole root uses the native-local fallback described under compatibility.
- **Ambiguity and errors.** Before publishing or applying a candidate
  invocation's attachment changes, including root placement, resolve its
  caller routes and check known backend child type and capacity constraints.
  Count children sharing an attachment, including children arriving
  through different keys. For missing, ambiguous, or incompatible routes,
  report the container and the requested name or default. Reject the candidate
  and retain
  the last committed roots, routes, and caller state on update, including
  when another change in that candidate could have applied on its own.
  Unexpected failures during native operations follow the [runtime mode rules].
- **Instance scope.** Two invocations can expose the same mount name. The
  caller's children go to the destinations belonging to their invocation.
  Children routed to the same destination retain their relative order.

## Compatibility and State

- Existing single-root `with` calls preserve their attachments and ordering.
  Existing generated containers, local native-container advertisements,
  and native-local `mount(default)` retain their documented behavior.
  See the [component guide] and the [mount point reference].
- For a single-root invocation, give an applicable exposed route precedence
  for the requested name or default. Otherwise pass the caller's children
  and selectors to the sole root's existing native attachment path. Plain
  children use that root's ordinary attachment. A named selector can select
  a native-local advert on the root, and `mount(default)` can select its
  native-local default advert, including its attachment and anchor order.
  Only exposed or explicitly forwarded public routes participate in public
  lookup. The native-local fallback does not forward nested public routes.
- An author can evolve a component from one root to several without changing
  its callers when their existing destinations remain available and
  unambiguous. The same applies to moving a named destination within a
  component's layout.
- The caller's children retain their Pyrolyze identity and state when a
  surviving destination moves to another internal host. Removing a child
  follows the normal lifecycle. Whether a native widget instance can be reused
  during a move depends on the backend.
- Direct and Transactional Mode produce the same observable placement,
  ordering, state retention, and routing diagnostics for the same source.

## Cross-backend Theming

- **One theme schema.** Each supported backend consumes the same collection
  of appearance parameters for shared roles. Use the workspace panel,
  heading, text, and button as the initial widget set. The schema can
  describe colors and typography for stable roles such as the panel header,
  body, and footer. Applications use the same theme data and portable widget
  calls across backends.
- **Opt-in Grip integration.** Provide the first integration in
  `grip-pyrolyze`. Grip owns the active theme parameters. An application can
  update an individual parameter or replace the collection with a preset
  while the UI is mounted. The integration uses existing Grip subscriptions
  to propagate the changes. Applications can use composites with the
  toolkit's normal appearance when theming is disabled.
- **Theme-aware composition.** The panel and theme-aware children supplied by
  its caller use the same active theme, including children routed through
  named mounts. Changing the theme updates appearance while preserving
  caller-child identity, state, placement, and order. A live edit or preset
  change affects the widgets using that theme. Unthemed peers and widgets
  using another theme keep their own appearance within the same application.
- **Native rendering.** Each backend maps the same schema to its toolkit.
  Qt can use palettes or style sheets, and Tk can use ttk styles. A backend
  can skip a schema field it cannot represent and retain its normal
  appearance for that aspect. Each backend documents the fields it supports.

Applications edit or select theme values through Grip and use portable
widget calls to describe their UI. A backend-facing interface receives
resolved theme values and role information. Backend registration identifies
the widget and role support. Runtime code applies the mapping through native
widget properties where they suffice.

## Examples

The Tk examples make the attachment behavior concrete. Public composite
advertisements and the portable theme integration are proposed behavior.

### Single-root panel

The panel emits one frame. Its own header appears before the caller's label.

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk


@pyrolyze
def panel() -> None:
    with Tk.CTtkFrame(padding=8):
        Tk.CTtkLabel(text="Project settings")


@pyrolyze
def settings() -> None:
    with panel():
        Tk.CTtkLabel(text="No changes pending")
```

### Multi-level workspace panel

The enclosing frame receives the header, main area, and footer as siblings,
in that order. The header owns the title and has separate nested frames for
a title accessory and actions. The caller adds a badge beside the title, two
buttons to the actions area, and a timestamp to the footer. The unqualified
status label goes into the main area.

```python
#@pyrolyze
from pyrolyze.api import advertise_mount, mount, mount_key, pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk


@pyrolyze
def workspace(title: str) -> None:
    with Tk.CTtkFrame(padding=4):
        with mount(Tk.mounts.pack(side="left")):
            Tk.CTtkLabel(text=title)
            with Tk.CTtkFrame():
                advertise_mount(
                    "title_extra", target=Tk.mounts.pack, expose=True
                )
            with Tk.CTtkFrame():
                advertise_mount(
                    "actions", target=Tk.mounts.pack(side="left"), expose=True
                )

    with Tk.CTtkFrame(padding=8):
        advertise_mount(
            "body", target=Tk.mounts.pack, default=True, expose=True
        )

    with Tk.CTtkFrame(padding=4):
        advertise_mount("footer", target=Tk.mounts.pack, expose=True)


@pyrolyze
def dashboard() -> None:
    with Tk.CTtkFrame():
        with workspace("Workspace"):
            with mount(mount_key("title_extra")):
                Tk.CTtkLabel(text="Draft")
            with mount(mount_key("actions")):
                Tk.CTtkButton(text="Refresh")
                Tk.CTtkButton(text="Filter")
            Tk.CTtkLabel(text="Status: ready")
            with mount(mount_key("footer")):
                Tk.CTtkLabel(text="Last updated at 10:00")
```

### Forwarding a nested mount

If the workspace uses a separate authored header, it can forward that
invocation's public actions mount as `header_actions`. The workspace's
caller uses `with mount(mount_key("header_actions")):`.

```python
with header():
    advertise_mount("header_actions", target=mount_key("actions"), expose=True)
```

### Composite with an unambiguous default

The heading and content frame are siblings. The heading is a leaf, so the
frame is the only possible destination for the caller's label. This is the
intended inference case without an explicit advertisement.

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk


@pyrolyze
def section(title: str) -> None:
    Tk.CTtkLabel(text=title)
    Tk.CTtkFrame(padding=8)


@pyrolyze
def overview() -> None:
    with Tk.CTtkFrame():
        with section("Overview"):
            Tk.CTtkLabel(text="No items yet")
```

### Applying a live Grip theme to the portable panel

This sketch reads appearance parameters from an app-owned Grip. The
illustrative portable widgets are selected by each backend's registration.
`column` supplies one application root with a sibling-capable layout.
`workspace_panel` supplies the theme-aware header and title, body, and
footer, with the same mount keys as the Tk attachment example. Qt and Tk
use the same sketch, including the stateful action button supplied by the
caller. An app can mount `portable_dashboard` for normal toolkit styling.
The comparison puts two copies under one root, with Grip driving one of
them through the app's `APP_THEME` value.

```python
# Illustrative authoring API
from grip_pyrolyze import use_grip
from pyrolyze.api import mount, mount_key, pyrolyze, use_state

from portable_widgets import button, column, text, theme_scope, workspace_panel


@pyrolyze
def action_counter() -> None:
    clicks, set_clicks = use_state(0)
    button(f"Refresh ({clicks})", on_click=lambda: set_clicks(clicks + 1))


@pyrolyze
def dashboard_content() -> None:
    with workspace_panel("Workspace"):
        with mount(mount_key("actions")):
            action_counter()
        text("Status: ready")
        with mount(mount_key("footer")):
            text("Last updated at 10:00")


@pyrolyze
def portable_dashboard() -> None:
    with column():
        dashboard_content()


@pyrolyze
def theme_comparison() -> None:
    active_theme = use_grip(APP_THEME)
    with column():
        with column():
            with theme_scope(active_theme):
                dashboard_content()
        portable_dashboard()
```

## Acceptance Scenarios

Run the same mount scenarios in Direct and Transactional Mode using the
existing [paired-mode tests] as a model. Verify the active mode and compare
effective attachments in both runs. Confirm native attachment with Qt 6 or
Tk and run the theming scenario on both.

1. A single-root panel still puts its own header before the caller's children.
   Give the root a native-local default advert targeting a different
   attachment from its ordinary default. From the authored caller, check
   the attachment and order for a named selector, `mount(default)`, and an
   unqualified child relative to the content at the advert's anchor.
2. A workspace emits header, main-area, and footer roots in order under a
   parent that accepts siblings. Title accessories and actions reach their
   separate nested hosts, default content goes into the main area, and footer
   content reaches the footer. Both action buttons retain their order.
3. A multi-root component with exactly one native root default accepts
   unqualified content without a separate declaration. An exposed default
   takes precedence for unqualified content and caller-side `mount(default)`.
   A component receiving only named content works without a default. The
   existing authored-root rejection still applies to zero roots and to
   roots supplied only through structural slots.
4. Two instances expose the same names. Each receives only its own content.
   The result is the same when the caller supplies the component as a function
   argument.
5. A stateful child keeps its state when its named host moves within the
   component. Unaffected children remain mounted and correctly ordered.
6. A missing or ambiguous destination produces a routing diagnostic.
   On update, combine a valid host move with a uniquely resolved route
   that cannot accept its child type. Repeat with different public keys
   exceeding capacity at one attachment. Each failed update preserves
   the previously committed roots, placement, order, and caller state.
   A later valid update recovers.
7. An outer component forwards one named mount from a specific nested
   invocation. Callers can use the forwarded name, and a request for an
   unforwarded name produces a routing diagnostic.
8. On Qt 6 and Tk, mount themed and unthemed peers together using the same
   portable widget source and theme data across backends. Change the routed
   button's local state, edit one supported theme parameter through Grip,
   and then select a distinct preset while mounted. Verify visible style
   updates for themed panel regions and routed children. Verify the
   unthemed peer's appearance and the caller children's Pyrolyze identity,
   edited state, placement, and order. A backend can ignore an unsupported
   field while applying the supported fields from the same theme.

## Open Decisions

- Specify the first version of the shared theme schema, including the
  fields, role definitions, value types, and defaults.
- Define how `grip-pyrolyze` supplies resolved theme values to portable
  widgets, where the shared schema lives, and what registration each
  backend needs to apply it.

[component guide]: ../docs/guide/components.md#your-own-with-containers
[mount point reference]: ../docs/user/Mount_And_Mount_Points.md#advertising-mount-points-advertise_mount
[runtime mode rules]: ../docs/user/Runtime_Modes.md
[paired-mode tests]: ../tests/test_direct_mode_parity.py
