from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.graphics import Color, Rectangle


class Table(ScrollView):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.body = BoxLayout(orientation="vertical", size_hint=(None,None))
        self.body.bind(minimum_height=self.body.setter("height"))
        self.add_widget(self.body)
        self.bind(width=self.resize)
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
            self.minimum = dp(max(500, len(header)*74 + 70))
            self.resize()
            self.body.clear_widgets()
            self.cells.clear()
            for i, fields in enumerate(lines):
                row = BoxLayout(size_hint_y=None, height=dp(33 if i else 40))
                with row.canvas.before:
                    row.tint = Color(1,1,1,1)
                    row.bg = Rectangle(pos=row.pos, size=row.size)
                row.bind(pos=self.paint, size=self.paint)
                self.paint(row)
                self.body.add_widget(row)
                self.cells.append((row, []))
                for j in range(len(fields)):
                    label = Label(font_size=dp(14), size_hint_x=2 if j == 1 else 1,
                                  shorten=True, shorten_from="right", halign="center")
                    label.bind(size=lambda w,v: setattr(w,"text_size",v))
                    self.cells[-1][1].append(label)
                    row.add_widget(label)
            self.scroll_y = 1
        for i, ((row, labels), fields) in enumerate(zip(self.cells, lines)):
            me = len(fields)>1 and fields[1]=="You"
            row.tint.rgb = ((.04,.32,.27) if me else (.08,.18,.24) if i<2 else
                            (.075,.12,.16) if i%2 else (.10,.15,.20))
            for label, value in zip(labels, fields):
                label.text = value
                label.bold = me or i<2
                label.color = (.55,.91,.83,1) if i==1 else (1,1,1,1)
