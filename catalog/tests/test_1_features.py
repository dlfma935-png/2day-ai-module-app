"""문제 1 상품 목록 — 회귀 테스트(지킬 기능). 고치기 전후 모두 통과해야 한다.

데이터는 notes/keep-1.md 「정답 데이터셋」이고, 맞다고 볼 값은 docs/rules-1.md(R1~R7)로 계산한 값이다.
화면에 보이는 글자(catalog/tests/pages.py의 read_rows)로 확인한다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

RATING_HEAD = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


class ProductListFeatureTest(TestCase):
    def rows(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return read_rows(response.content)

    def row(self, name):
        found = by_name(self.rows())
        self.assertIn(name, found, f"목록에 「{name}」이 없다")
        return found[name]

    # 기능: 판매 중인 상품만 목록에 보인다 (R1)
    def test_r1_only_active_products_listed(self):
        cake = make_category("케이크", "cake")
        for i in range(1, 6):
            make_product(f"판매 상품 {i}", cake)
        make_product("판매 중지 상품", cake, is_active=False)
        rows = self.rows()
        self.assertEqual(len(rows), 5, f"판매 중 5개 + 판매 중지 1개 → 5줄이어야 하는데 {len(rows)}줄")
        self.assertNotIn("판매 중지 상품", names(rows))

    # 기능: 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 (R2)
    def test_r2_order_by_category_then_name(self):
        bread = make_category("식빵", "bread", display_order=2)  # 순서 2를 먼저 등록
        cake = make_category("케이크", "cake", display_order=1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)  # 이름순과 반대로 등록
        make_product("녹차 롤", cake)
        rows = self.rows()
        self.assertEqual(names(rows), ["녹차 롤", "호두 롤", "우유 식빵"])
        # 영향 범위의 「종류 칸」(새 기능): 줄마다 그 상품의 종류 이름이 보인다
        self.assertEqual([row["category"] for row in rows], ["케이크", "케이크", "식빵"])

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3)
    def test_r3_three_ingredients_all_shown(self):
        cake = make_category("케이크", "cake")
        make_product("재료 셋", cake, ingredients=["버터", "밀가루", "달걀"])  # 경계: 딱 3개, 이름순과 다르게
        self.assertEqual(self.row("재료 셋")["ingredients"], "달걀, 밀가루, 버터")

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3)
    def test_r3_four_ingredients_one_more(self):
        cake = make_category("케이크", "cake")
        make_product("재료 넷", cake, ingredients=["설탕", "버터", "밀가루", "달걀"])  # 경계 한 칸 넘음: 4개
        self.assertEqual(self.row("재료 넷")["ingredients"], "달걀, 밀가루, 버터 외 1개")

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3)
    def test_r3_ingredients_sorted_by_name(self):
        cake = make_category("케이크", "cake")
        make_product("재료 다섯", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])  # 넣은 순서 ≠ 이름순
        self.assertEqual(self.row("재료 다섯")["ingredients"], "달걀, 밀가루, 버터 외 2개")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4)
    def test_r4_open_stores_only(self):
        cake = make_category("케이크", "cake")
        main, gangnam, suwon = make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)
        # 리뷰도 함께 둔다: 재고와 리뷰를 한 쿼리에서 묶으면 합계가 부푸는 실수를 잡는다
        make_product("호두 롤", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 5, (1, True)])
        self.assertEqual(self.row("호두 롤")["stock"], "7개")  # 3 + 4 (휴업 10 제외)

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4)
    def test_r4_closed_store_only_is_soldout(self):
        cake = make_category("케이크", "cake")
        make_product("휴업 재고만", cake, stocks=[(make_store("수원점", is_open=False), 5)])
        self.assertEqual(self.row("휴업 재고만")["stock"], "품절")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4)
    def test_r4_soldout_boundary(self):
        cake = make_category("케이크", "cake")
        make_product("재고 0", cake, stocks=[(make_store("본점"), 0)])
        make_product("재고 1", cake, stocks=[(make_store("강남점"), 1)])
        self.assertEqual(self.row("재고 0")["stock"], "품절")
        self.assertEqual(self.row("재고 1")["stock"], "1개")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5)
    def test_r5_hidden_excluded_and_half_up(self):
        cake = make_category("케이크", "cake")
        make_product("별점 상품", cake, reviews=[4, 4, 5, 4, (1, True)])
        self.assertEqual(self.row("별점 상품")["rating"], "4.3 (4)")  # (4+4+5+4)/4 = 4.25 → 5 이상 올림 4.3

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5)
    def test_r5_no_visible_reviews(self):
        cake = make_category("케이크", "cake")
        make_product("리뷰 0개", cake)
        make_product("숨김 리뷰만", cake, reviews=[(3, True)])
        make_product("리뷰 1개", cake, reviews=[5])
        self.assertEqual(self.row("리뷰 0개")["rating"], "리뷰 없음")
        self.assertEqual(self.row("숨김 리뷰만")["rating"], "리뷰 없음")
        self.assertEqual(self.row("리뷰 1개")["rating"], "5.0 (1)")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5)
    def test_r5_rating_in_detail(self):
        cake = make_category("케이크", "cake")
        product = make_product("별점 상품", cake, reviews=[4, 4, 5, 4, (1, True)])
        html = self.client.get(f"/products/{product.slug}/").content.decode("utf-8")
        found = RATING_HEAD.search(html)
        self.assertIsNotNone(found, "상품 상세에 리뷰 머리의 별점이 없다")
        self.assertEqual(" ".join(found.group(1).split()), "4.3 (4)")  # 목록과 같은 값
        self.assertEqual(self.row("별점 상품")["rating"], "4.3 (4)")

    # 기능: 상품명을 누르면 그 상품의 상세 화면으로 간다 (R6)
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake")
        make_product("링크 상품", cake, slug="cake-001")
        href = self.row("링크 상품")["href"]
        self.assertEqual(href, "/products/cake-001/")
        detail = self.client.get(href)
        self.assertEqual(detail.status_code, 200)
        self.assertIn('<h1 id="product-name">링크 상품</h1>', detail.content.decode("utf-8"))

    # 기능: 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7)
    def test_r7_stock_change_visible_next_request(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("재고 변경", cake, stocks=[(main, 3), (gangnam, 4)])
        self.assertEqual(self.row("재고 변경")["stock"], "7개")
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        self.assertEqual(self.row("재고 변경")["stock"], "12개")  # 8 + 4

    # 기능: 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7)
    def test_r7_review_change_visible_next_request(self):
        cake = make_category("케이크", "cake")
        product = make_product("리뷰 변경", cake, reviews=[5])
        self.assertEqual(self.row("리뷰 변경")["rating"], "5.0 (1)")
        Review.objects.create(product=product, rating=3)
        self.assertEqual(self.row("리뷰 변경")["rating"], "4.0 (2)")  # (5+3)/2
