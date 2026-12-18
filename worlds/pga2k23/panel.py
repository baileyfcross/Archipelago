from typing import Any, Protocol, cast

from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView


# Kivy installs widget properties and event bindings dynamically.
class Widget(Protocol):
    canvas: Any
    pos: Any
    size: Any
    width: float
    disabled: bool
    text: str
    tint: Any
    bg: Any

    def add_widget(self, widget: object, index: int = 0) -> None: ...
    def clear_widgets(self) -> None: ...
    def bind(self, **events: Any) -> None: ...
    def setter(self, name: str) -> Any: ...
    def dispatch(self, event: str) -> None: ...


def widget(factory: Any, **kwargs: Any) -> Widget:
    return cast(Widget, factory(**kwargs))


class Table(ScrollView):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.body = widget(BoxLayout, orientation="vertical", size_hint=(None, None))
        self.body.bind(minimum_height=self.body.setter("height"))
        self.add_widget(self.body)
        cast(Widget, self).bind(width=self.resize)
        self.minimum = dp(500)
        self.cells = []
        self.signature = None
        self.show(("Connect to a golf slot", [], []))

    def resize(self, *_):
        self.body.width = max(self.width, self.minimum)

    @staticmethod
    def paint(widget, *_):
        widget.bg.pos = widget.pos
        widget.bg.size = widget.size

    def show(self, data):
        title, header, rows = data
        lines = [[title]] + ([header] if header else []) + rows
        signature = (len(lines), tuple(header))
        if self.signature != signature:
            self.signature = signature
            self.minimum = dp(max(500, len(header) * 74 + 70))
            self.resize()
            self.body.clear_widgets()
            self.cells.clear()
            for i, fields in enumerate(lines):
                row = widget(BoxLayout, size_hint_y=None, height=dp(33 if i else 40))
                with row.canvas.before:
                    row.tint = Color(1, 1, 1, 1)
                    row.bg = Rectangle(pos=row.pos, size=row.size)
                row.bind(pos=self.paint, size=self.paint)
                self.paint(row)
                self.body.add_widget(row)
                self.cells.append((row, []))
                for j in range(len(fields)):
                    label = Label(
                        font_size=dp(14),
                        size_hint_x=2 if j == 1 else 1,
                        shorten=True,
                        shorten_from="right",
                        halign="center",
                    )
                    cast(Widget, label).bind(size=lambda w, v: setattr(w, "text_size", v))
                    self.cells[-1][1].append(label)
                    row.add_widget(label)
            self.scroll_y = 1
        for i, ((row, labels), fields) in enumerate(zip(self.cells, lines, strict=False)):
            me = len(fields) > 1 and fields[1] == "You"
            row.tint.rgb = (
                (0.04, 0.32, 0.27)
                if me
                else (0.08, 0.18, 0.24)
                if i < 2
                else (0.075, 0.12, 0.16)
                if i % 2
                else (0.10, 0.15, 0.20)
            )
            for label, value in zip(labels, fields, strict=False):
                label.text = value
                label.bold = me or i < 2
                label.color = (0.55, 0.91, 0.83, 1) if i == 1 else (1, 1, 1, 1)
