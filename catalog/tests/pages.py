"""화면 표 읽기 함수 (강사 제공).

상품 목록 HTML에서 표의 행을 읽어 dict 목록으로 돌려준다. 회귀 테스트는 화면에 보이는 값으로 검사한다.

    from catalog.tests.pages import read_rows
    rows = read_rows(self.client.get("/products/").content)
    rows[0] == {"slug": "p-1", "name": "호두 파운드", "href": "/products/p-1/", "category": "케이크",
                "price": "4,350원", "ingredients": "밀가루, 버터, 호두", "stock": "3개", "rating": "4.5 (2)"}

각 칸은 화면에 보이는 글자 그대로(앞뒤 공백 제거)다.
"""

from html.parser import HTMLParser


class _RowParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self._row = None
        self._col = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "tr" and "data-product" in attrs:
            self._row = {"slug": attrs["data-product"]}
        elif self._row is not None and tag == "td" and "data-col" in attrs:
            self._col = attrs["data-col"]
            self._buf = []
        elif self._row is not None and self._col == "name" and tag == "a":
            self._row["href"] = attrs.get("href")

    def handle_endtag(self, tag):
        if tag == "td" and self._row is not None and self._col:
            self._row[self._col] = " ".join("".join(self._buf).split())
            self._col = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._col:
            self._buf.append(data)


def read_rows(html):
    """상품 목록 화면(HTML 문자열 또는 bytes)의 표 행 목록."""
    if isinstance(html, bytes):
        html = html.decode("utf-8")
    parser = _RowParser()
    parser.feed(html)
    return parser.rows


def names(rows):
    """행 목록에서 상품명만 순서대로."""
    return [row["name"] for row in rows]


def by_name(rows):
    """{상품명: 행} 사전."""
    return {row["name"]: row for row in rows}
