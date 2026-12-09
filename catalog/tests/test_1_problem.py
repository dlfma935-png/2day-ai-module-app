"""문제 1 상품 목록 — 재현 테스트. 고치기 전에는 실패가 맞고, 고친 뒤 통과해야 한다."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store

MAX_QUERIES = 8


class ProductListQueryTest(TestCase):
    def count_queries(self, url="/products/"):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return len(captured.captured_queries), response.content.count(b"data-product=")

    # 문제: 목록을 여는 쿼리 수가 상품 수와 무관하다 (G1)
    def test_g1_query_count_independent_of_product_count(self):
        category = make_category("대량", "bulk", display_order=1)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category, stores)
        small, small_rows = self.count_queries()
        make_products(20, category, stores)
        large, large_rows = self.count_queries()
        self.assertEqual((small_rows, large_rows), (5, 25))
        message = (f"상품 {small_rows}개 → 쿼리 {small}개, 상품 {large_rows}개 → 쿼리 {large}개"
                   f"({large - small}개 증가) — 증가 0개 · {MAX_QUERIES}개 이하여야 한다")
        self.assertEqual(large, small, message)
        self.assertLessEqual(large, MAX_QUERIES, message)
