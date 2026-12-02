"""Parse explicit HTML table cells, retaining rowspan/colspan positions."""
import re
from html.parser import HTMLParser


class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.depth = 0
        self.rows = None
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table":
            self.depth += 1
            if self.depth == 1:
                self.rows = []
        elif self.depth == 1 and tag == "tr":
            self.row = []
        elif self.depth == 1 and tag in ("td", "th"):
            self.cell = {"text": "", "rowspan": int(attrs.get("rowspan", 1)), "colspan": int(attrs.get("colspan", 1))}
        elif self.cell is not None and tag == "br":
            self.cell["text"] += " "

    def handle_data(self, data):
        if self.cell is not None:
            self.cell["text"] += data

    def handle_endtag(self, tag):
        if self.depth == 1 and tag in ("td", "th") and self.cell is not None:
            self.cell["text"] = re.sub(r"\s+", " ", self.cell["text"]).strip()
            if self.row is not None:
                self.row.append(self.cell)
            self.cell = None
        elif self.depth == 1 and tag == "tr":
            if self.row:
                self.rows.append(self.row)
            self.row = None
        elif tag == "table":
            if self.depth == 1:
                self.tables.append(expand(self.rows or []))
                self.rows = None
            self.depth -= 1


def expand(rows):
    matrix, spans = [], {}
    for row_index, source in enumerate(rows):
        row, column = [], 0

        def fill_pending():
            nonlocal column
            while (row_index, column) in spans:
                row.append(spans[(row_index, column)])
                column += 1

        for cell in source:
            fill_pending()
            for dx in range(cell["colspan"]):
                row.append(cell["text"])
                for dy in range(1, cell["rowspan"]):
                    spans[(row_index+dy, column)] = cell["text"]
                column += 1
        fill_pending()
        matrix.append(row)
    return matrix


def parse_tables(text):
    parser = Tables()
    parser.feed(text)
    return parser.tables
