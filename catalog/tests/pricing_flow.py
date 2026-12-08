"""가격 화면 흐름 도우미 (강사 제공).

교안 1단계 문제 재현의 브라우저 흐름(회원 등급 선택 → 목록 → 상세 → 장바구니 담기 → 주문)을 테스트 클라이언트로 따라 하고,
각 화면에 **보이는 금액 문자열**을 돌려준다. 회귀 테스트와 재현 테스트가 이 값을 업무 규칙으로 계산한 값과 비교한다.

    from catalog.tests.pricing_flow import screen_prices
    seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
    seen == {"list": "3,910원", "detail": "3,910원", "cart_unit": "3,920원", "cart_line": "7,840원",
             "cart_total": "7,840원", "order_unit": "3,910원", "order_total": "7,820원", "banner": "골드 회원 10% 할인"}

- 일반 등급이면 회원가 칸이 없으므로 list·detail에는 정가 칸의 글자를 넣는다. 배너가 없으면 banner는 "".
- 흐름은 장바구니를 비우고 시작하며, 끝에 실제로 주문을 하나 만든다(테스트 DB 안에서).
"""

import re

from catalog.tests.pages import read_rows


def set_tier(client, tier):
    response = client.post("/member/tier/", {"tier": tier, "next": "/"})
    assert response.status_code == 302, f"회원 등급 변경 실패: {response.status_code}"


def _text(html, element_id):
    m = re.search(rf'id="{element_id}"[^>]*>(.*?)</', html, flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", "", m.group(1)).split()) if m else ""


def _rows(html, attr):
    """data-line 행(장바구니·주문 표)을 read_rows와 같은 형식으로 읽는다."""
    return read_rows(html.replace(f"<tr {attr}=", "<tr data-product="))


def screen_prices(client, slug, quantity=2, tier="gold"):
    set_tier(client, tier)
    client.post("/cart/clear/")
    detail = client.get(f"/products/{slug}/").content.decode("utf-8")
    category = re.search(r'href="/products/\?category=([\w-]+)"', detail).group(1)
    listing = client.get(f"/products/?category={category}").content.decode("utf-8")
    row = next(r for r in read_rows(listing) if r["slug"] == slug)
    client.post(f"/cart/add/{slug}/", {"quantity": quantity})
    cart = client.get("/cart/").content.decode("utf-8")
    cart_row = next(r for r in _rows(cart, "data-line") if r["slug"] == slug)
    order_page = client.post("/order/", follow=True).content.decode("utf-8")
    order_row = next(r for r in _rows(order_page, "data-line") if r["slug"] == slug)
    return {
        "list": row.get("member_price") or row["price"],
        "detail": _text(detail, "member-price") or _text(detail, "list-price"),
        "cart_unit": cart_row["unit_price"],
        "cart_line": cart_row["line_total"],
        "cart_total": _text(cart, "cart-total"),
        "order_unit": order_row["unit_price"],
        "order_total": _text(order_page, "order-total"),
        "banner": _text(detail, "member-banner"),
    }
