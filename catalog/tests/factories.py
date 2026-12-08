"""테스트 데이터 생성 함수 (강사 제공).

회귀 테스트와 재현 테스트에서 import해서 쓴다. 테스트 DB는 테스트마다 비어 있으므로 필요한 데이터를 직접 만든다.

    from catalog.tests.factories import make_category, make_store, make_product, make_products

예)
    cake = make_category("케이크", "cake", display_order=1)
    open1, closed = make_store("본점"), make_store("수원점", is_open=False)
    make_product("호두 파운드", cake, price=4350,
                 ingredients=["호두", "밀가루", "버터"],
                 stocks=[(open1, 3), (closed, 10)],
                 reviews=[4, 5, (1, True)])        # (별점, 숨김 여부). 숫자만 쓰면 숨기지 않은 리뷰
"""

from catalog.models import Category, Ingredient, Product, Review, Stock, Store

_counter = {"n": 0}


def _next():
    _counter["n"] += 1
    return _counter["n"]


def make_category(name="케이크", slug=None, display_order=1):
    return Category.objects.create(name=name, slug=slug or f"cat-{_next()}", display_order=display_order)


def make_store(name=None, is_open=True):
    return Store.objects.create(name=name or f"매장{_next()}", is_open=is_open)


def make_ingredient(name):
    return Ingredient.objects.get_or_create(name=name)[0]


def make_product(name, category, *, price=4000, is_active=True, ingredients=(), stocks=(), reviews=(), slug=None):
    """상품 하나와 재료·재고·리뷰를 만든다.

    ingredients: 재료 이름 목록
    stocks: [(매장, 수량), ...]
    reviews: [별점, ...] 또는 [(별점, 숨김 여부), ...]
    """
    product = Product.objects.create(
        name=name, slug=slug or f"p-{_next()}", category=category, price=price, is_active=is_active
    )
    product.ingredients.set([make_ingredient(n) for n in ingredients])
    for store, quantity in stocks:
        Stock.objects.create(store=store, product=product, quantity=quantity)
    for review in reviews:
        rating, hidden = review if isinstance(review, tuple) else (review, False)
        Review.objects.create(product=product, rating=rating, is_hidden=hidden)
    return product


def make_products(n, category=None, stores=None):
    """재현 테스트·측정용: 재료 4개, 재고 3행(영업 2 + 휴업 1), 리뷰 3개(숨김 1)를 가진 상품 n개를 만든다."""
    category = category or make_category("대량", f"bulk-{_next()}", display_order=99)
    if stores is None:
        stores = [make_store(), make_store(), make_store(is_open=False)]
    made = []
    for _ in range(n):
        i = _next()
        made.append(
            make_product(
                f"대량 상품 {i:04d}", category, price=3000 + i % 7 * 50,
                ingredients=["밀가루", "버터", "설탕", f"재료{i % 5}"],
                stocks=[(store, 5) for store in stores],
                reviews=[4, 5, (1, True)],
            )
        )
    return made
