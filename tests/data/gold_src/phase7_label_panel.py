#@pyrolyte
#@pyrolyze
from pyrolyze.api import UIElement, call_native, pyrolyze


def Label(*, text: str) -> UIElement:
    return UIElement(kind="Label", props={"text": text})


@pyrolyze
def label_panel(text: str) -> None:
    call_native(Label)(text=text)
