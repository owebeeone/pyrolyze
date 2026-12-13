"""Labels for a workbench's tab chooser."""

from collections import Counter

from ._workbench import Tab


def tab_choice_labels(tabs: tuple[Tab, ...]) -> tuple[str, ...]:
    """Give equally titled tabs distinct labels, using context where available."""
    labels = tuple(f"{tab.title} — {tab.context_label}" if tab.context_label else tab.title for tab in tabs)
    counts = Counter(labels)
    return tuple(f"{label} ({tab.id})" if counts[label] > 1 else label for tab, label in zip(tabs, labels, strict=True))
