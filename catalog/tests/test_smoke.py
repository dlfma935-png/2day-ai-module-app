"""기존 테스트: 화면이 열리는지만 확인한다. 화면에 나오는 값(재고 합계, 별점 ...)이 맞는지는 보지 않는다."""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product


class SmokeTest(TestCase):
    def test_pages_open(self):
        cake = make_category("케이크", "cake")
        product = make_product("시험 상품", cake)
        for url in ["/", "/products/", "/products/?category=cake", f"/products/{product.slug}/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
