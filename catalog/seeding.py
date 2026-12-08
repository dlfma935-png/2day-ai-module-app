"""실습 데이터 생성과 데이터 해시 (강사 제공, 세 모듈 공통).

- 같은 size면 언제 실행해도 같은 데이터가 만들어진다(random.Random(42)).
- data_fingerprint()는 데이터 내용(이름·가격·재고·리뷰 ...)으로 계산한 SHA-256 해시다(화면에는 앞 12자리).
  측정 결과 JSON에 함께 저장해서 '개선 전후가 같은 데이터였는지'를 확인하는 데 쓴다.
  DB의 id 값은 해시에 넣지 않는다(다시 만들면 id가 바뀌어도 내용이 같으면 해시가 같다).
"""

import hashlib
import json
import random

from django.db import transaction

from .models import Category, Ingredient, Product, Review, Stock, Store

SEED = 42

# (표시 순서, 이름, slug, large 개수, small 개수, 가격 범위(원), 기본 이름들)
CATEGORIES = [
    (1, "케이크", "cake", 20, 2, (18000, 36000), ["생크림 케이크", "시폰 케이크", "롤케이크", "파운드 케이크"]),
    (2, "샌드위치", "sandwich", 40, 3, (5500, 9500), ["샌드위치", "베이글 샌드", "크루아상 샌드", "치아바타 샌드"]),
    (3, "식빵·하드빵", "bread", 120, 6, (2900, 7500), ["식빵", "깜빠뉴", "바게트", "치아바타", "사워도우", "브리오슈"]),
    (4, "페이스트리", "pastry", 180, 9, (3000, 6500), ["크루아상", "데니시", "파이", "스콘", "머핀", "타르트", "브레첼"]),
    (5, "쿠키·구움과자", "cookie", 240, 10, (1500, 4500), ["쿠키", "마들렌", "휘낭시에", "브라우니", "비스코티", "다쿠아즈", "마카롱", "갈레트", "스노우볼"]),
]
FLAVORS = [
    "호두", "무화과", "우유", "버터", "초코", "녹차", "쑥", "단호박", "고구마", "크랜베리",
    "블루베리", "치즈", "옥수수", "감자", "올리브", "바질", "흑임자", "밤", "유자", "레몬",
    "딸기", "바나나", "커피", "시나몬", "캐러멜", "메이플", "피칸", "아몬드", "코코넛", "홍차",
]
SANDWICH_FILLINGS = ["햄치즈", "에그마요", "참치", "불고기", "닭가슴살", "베이컨", "연어", "감자", "단호박", "리코타", "토마토", "바질페스토"]
# 모듈 2(회원가)에서 예시로 쓰는 상품. 이름·가격·slug를 고정한다.
SPECIAL = [
    ("bread", "호두 깜빠뉴", "walnut-campagne", 4350),
    ("bread", "우유 식빵", "milk-loaf", 2990),
    ("pastry", "치즈 타르트", "cheese-tart", 5000),
]
INGREDIENTS = [
    "밀가루", "통밀가루", "호밀가루", "버터", "우유", "생크림", "설탕", "흑설탕", "소금", "효모",
    "달걀", "꿀", "호두", "아몬드", "피칸", "크랜베리", "무화과", "블루베리", "딸기", "바나나",
    "초콜릿", "코코아", "녹차가루", "쑥", "단호박", "고구마", "치즈", "옥수수", "감자", "올리브",
    "바질", "흑임자", "밤", "유자", "레몬", "커피", "시나몬", "캐러멜", "메이플시럽", "코코넛",
]
STORES = [("본점", True), ("강남점", True), ("서초점", True), ("판교점", True), ("분당점", True), ("일산점", True), ("수원점", False), ("인천점", False)]
REVIEW_BODIES = ["또 살게요", "겉바속촉", "조금 달아요", "향이 좋아요", "아이가 좋아해요", "선물용으로 좋아요", "식감이 좋아요", "가격이 아쉬워요", "따뜻할 때 최고", "재구매 의사 있어요"]
INACTIVE_PER_CATEGORY = {"large": 3, "small": 1}


def _names(rng, slug, bases, count):
    """종류별 상품 이름 후보를 만들고 고정 seed로 섞는다."""
    if slug == "sandwich":
        combos = [f"{f} {b}" for b in bases for f in SANDWICH_FILLINGS]
    else:
        combos = [f"{f} {b}" for b in bases for f in FLAVORS]
    reserved = {name for cat, name, _, _ in SPECIAL if cat == slug}
    combos = [c for c in combos if c not in reserved]
    rng.shuffle(combos)
    if len(combos) < count:
        raise ValueError(f"{slug}: 이름 후보 {len(combos)}개 < 필요 {count}개")
    return combos[:count]


@transaction.atomic
def seed_catalog(size="large"):
    """카탈로그 데이터를 모두 지우고 다시 만든다. 만든 개수를 돌려준다."""
    if size not in ("large", "small"):
        raise ValueError("size는 large 또는 small")
    rng = random.Random(SEED)
    Review.objects.all().delete()
    Stock.objects.all().delete()
    Product.ingredients.through.objects.all().delete()
    Product.objects.all().delete()
    Ingredient.objects.all().delete()
    Store.objects.all().delete()
    Category.objects.all().delete()

    ingredients = {name: Ingredient.objects.create(name=name) for name in INGREDIENTS}
    stores = [Store.objects.create(name=name, is_open=is_open) for name, is_open in STORES]
    categories = {}
    plan = []  # (category, name, slug, price, is_active)
    for order, name, slug, n_large, n_small, (lo, hi), bases in CATEGORIES:
        category = Category.objects.create(name=name, slug=slug, display_order=order)
        categories[slug] = category
        count = n_large if size == "large" else n_small
        specials = [s for s in SPECIAL if s[0] == slug]
        inactive = INACTIVE_PER_CATEGORY[size]
        names = _names(rng, slug, bases, count - len(specials) + inactive)
        for _, sname, sslug, sprice in specials:
            plan.append((category, sname, sslug, sprice, True))
        for i, pname in enumerate(names):
            price = rng.randrange(lo // 50, hi // 50 + 1) * 50
            is_active = i < len(names) - inactive
            plan.append((category, pname, f"{slug}-{i + 1:03d}", price, is_active))

    products = Product.objects.bulk_create(
        [Product(category=c, name=n, slug=s, price=p, is_active=a) for c, n, s, p, a in plan]
    )
    through = Product.ingredients.through
    links, stocks, reviews = [], [], []
    base_ingredients = ["밀가루", "버터", "우유", "설탕", "소금", "효모", "달걀", "생크림"]
    for product in products:
        flavor = product.name.split(" ")[0]
        chosen = set(rng.sample(base_ingredients, rng.randint(2, 5)))
        for ing in INGREDIENTS:
            if ing.startswith(flavor) or flavor.startswith(ing):
                chosen.add(ing)
                break
        if rng.random() < 0.3:
            chosen.add(rng.choice(INGREDIENTS))
        for ing in sorted(chosen):
            links.append(through(product_id=product.id, ingredient_id=ingredients[ing].id))
        sold_out = rng.random() < 0.06
        for store in rng.sample(stores, rng.randint(3, 6)):
            quantity = 0 if (sold_out and store.is_open) else rng.randint(0, 20)
            stocks.append(Stock(store=store, product=product, quantity=quantity))
        for _ in range(rng.choices([0, 1, 2, 3, 4, 5, 6], weights=[8, 10, 14, 18, 18, 16, 16])[0]):
            rating = rng.choices([1, 2, 3, 4, 5], weights=[1, 2, 6, 14, 12])[0]
            reviews.append(
                Review(product=product, rating=rating, body=rng.choice(REVIEW_BODIES), is_hidden=rng.random() < 0.1)
            )
    through.objects.bulk_create(links)
    Stock.objects.bulk_create(stocks)
    Review.objects.bulk_create(reviews)
    return {
        "size": size,
        "products_active": sum(1 for p in plan if p[4]),
        "products_inactive": sum(1 for p in plan if not p[4]),
        "stores": len(stores),
        "reviews": len(reviews),
    }


def data_fingerprint():
    """현재 DB 카탈로그 데이터의 해시와 규모."""
    rows = {
        "categories": sorted(Category.objects.values_list("slug", "name", "display_order")),
        "stores": sorted(Store.objects.values_list("name", "is_open")),
        "ingredients": sorted(Ingredient.objects.values_list("name", flat=True)),
        "products": sorted(Product.objects.values_list("slug", "name", "category__slug", "price", "is_active")),
        "product_ingredients": sorted(Product.ingredients.through.objects.values_list("product__slug", "ingredient__name")),
        "stocks": sorted(Stock.objects.values_list("product__slug", "store__name", "quantity")),
        "reviews": sorted(Review.objects.values_list("product__slug", "rating", "is_hidden", "body")),
    }
    digest = hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    active = Product.objects.filter(is_active=True)
    return {
        "sha256": digest,
        "products_active": active.count(),
        "products_inactive": Product.objects.filter(is_active=False).count(),
        "by_category": {c.slug: active.filter(category=c).count() for c in Category.objects.all()},
        "stores": len(rows["stores"]),
        "stores_open": sum(1 for _, is_open in rows["stores"] if is_open),
        "reviews": len(rows["reviews"]),
        "reviews_hidden": sum(1 for r in rows["reviews"] if r[2]),
        "stocks": len(rows["stocks"]),
    }


def describe(fp):
    """사람이 읽는 한 줄 요약."""
    return (
        f"데이터 해시 {fp['sha256'][:12]} (판매 중 상품 {fp['products_active']}개, 판매 중지 {fp['products_inactive']}개, "
        f"매장 {fp['stores']}곳(영업 {fp['stores_open']}), 리뷰 {fp['reviews']}개(숨김 {fp['reviews_hidden']}))"
    )
