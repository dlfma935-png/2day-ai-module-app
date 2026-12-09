"""문제 2 회원가 — 회귀 테스트(지킬 기능). 고치기 전후 모두 통과해야 한다.

데이터는 notes/keep-2.md 「정답 데이터셋」이고, 맞다고 볼 금액은 docs/rules-2.md(P1~P4)로 계산한 값이다.
화면에 보이는 글자(catalog/tests/pricing_flow.py의 screen_prices)로 확인한다.
장바구니 단가는 지금 틀린 알려진 버그(C1)라 여기서는 정답으로 쓰지 않는다 — 재현 테스트가 맡는다.
"""

from django.conf import settings
from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import screen_prices, set_tier


def won(text):
    return int(text.replace(",", "").replace("원", ""))


def table_rows(html):
    """장바구니 · 주문 표(data-line 행)를 read_rows 형식으로 읽는다."""
    return read_rows(html.replace("<tr data-line=", "<tr data-product="))


class MemberPriceFeatureTest(TestCase):
    def setUp(self):
        self.bread = make_category("식빵·하드빵", "bread", display_order=1)

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1)
    def test_p1_basic_tier_sees_list_price_everywhere(self):
        make_product("호두 깜빠뉴", self.bread, price=4350, slug="walnut")
        seen = screen_prices(self.client, "walnut", quantity=2, tier="basic")
        for key in ("list", "detail", "cart_unit", "order_unit"):
            self.assertEqual(seen[key], "4,350원", f"일반 등급 {key}: 정가 4,350원이어야 하는데 {seen[key]}")
        self.assertEqual(seen["order_total"], "8,700원")  # 4,350 × 2
        self.assertEqual(seen["banner"], "", "일반 등급에는 헤더 배너가 없어야 한다")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1)
    def test_p1_basic_tier_cart_and_order_use_list_price(self):
        make_product("버터 롤", self.bread, price=2995, slug="butter")  # 끝자리 5 — 버림이 끼면 2,990원이 된다
        seen = screen_prices(self.client, "butter", quantity=3, tier="basic")
        self.assertEqual(seen["cart_unit"], "2,995원")
        self.assertEqual(seen["cart_line"], "8,985원")  # 2,995 × 3
        self.assertEqual(seen["order_unit"], "2,995원")
        self.assertEqual(seen["order_total"], "8,985원")
        self.assertEqual(seen["banner"], "")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2)
    def test_p2_gold_price_floors_to_ten_won(self):
        cases = [
            ("walnut", 4350, "3,910원"),  # 4,350 × 90 ÷ 100 = 3,915 → 버림 3,910 (반올림이면 3,920)
            ("plain", 5000, "4,500원"),  # 5,000 × 90 ÷ 100 = 4,500 — 버릴 끝자리 없음
            ("milk", 2990, "2,690원"),  # 2,990 × 90 ÷ 100 = 2,691 → 버림 2,690
        ]
        for slug, price, expected in cases:
            make_product(f"상품 {slug}", self.bread, price=price, slug=slug)
        for slug, price, expected in cases:
            with self.subTest(price=price):
                seen = screen_prices(self.client, slug, quantity=1, tier="gold")
                self.assertEqual(seen["list"], expected, f"정가 {price:,}원 목록")
                self.assertEqual(seen["detail"], expected, f"정가 {price:,}원 상세")
                self.assertEqual(seen["order_unit"], expected, f"정가 {price:,}원 주문 단가")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3)
    def test_p3_line_total_and_sum(self):
        make_product("호두 깜빠뉴", self.bread, price=4350, slug="walnut")
        make_product("플레인 바게트", self.bread, price=5000, slug="plain")
        set_tier(self.client, "gold")
        self.client.post("/cart/clear/")
        self.client.post("/cart/add/walnut/", {"quantity": 2})
        self.client.post("/cart/add/plain/", {"quantity": 1})

        cart_html = self.client.get("/cart/").content.decode("utf-8")
        cart_lines = table_rows(cart_html)
        self.assertEqual(len(cart_lines), 2)
        for line in cart_lines:  # 장바구니: 보이는 단가 × 수량 = 줄 금액, 합계 = 줄 금액의 합
            self.assertEqual(won(line["line_total"]), won(line["unit_price"]) * int(line["quantity"]), line)
        cart_total = sum(won(line["line_total"]) for line in cart_lines)
        self.assertIn(f'id="cart-total">{cart_total:,}원<', cart_html)

        order_html = self.client.post("/order/", follow=True).content.decode("utf-8")
        order_lines = {row["slug"]: row for row in table_rows(order_html)}
        self.assertEqual(order_lines["walnut"]["line_total"], "7,820원")  # 3,910 × 2
        self.assertEqual(order_lines["plain"]["line_total"], "4,500원")  # 4,500 × 1
        self.assertIn('id="order-total">12,320원<', order_html)  # 7,820 + 4,500

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4)
    def test_p4_banner_shows_applied_rate(self):
        make_product("호두 깜빠뉴", self.bread, price=4350, slug="walnut")
        rate = settings.MEMBER_DISCOUNT_RATES["gold"]  # 지금 설정 10
        seen = screen_prices(self.client, "walnut", quantity=1, tier="gold")
        self.assertEqual(seen["banner"], f"골드 회원 {rate}% 할인")
        self.assertEqual(seen["detail"], "3,910원")  # 배너의 할인율(10%)로 계산한 회원가와 같다
