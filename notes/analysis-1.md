# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

읽은 것: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` 「요청 1」 · `harness/CONTRACT-1.md` 「문제 기록」.
이번에는 코드를 고치지 않았다.

## 1. 코드를 따라간 길 — 요청 주소 → 뷰 → 템플릿 → 모델

| 차례 | 곳 | 본 것 |
|---|---|---|
| 요청 주소 | `catalog/urls.py:9` | `products/` → `views.product_list` |
| 뷰 | `catalog/views.py:27-40` | 판매 중 상품을 `category__display_order`, `name` 순으로 거르는 쿼리셋 하나를 그대로 넘긴다. 관련 데이터를 미리 읽는 것(`select_related` · `prefetch_related` · `annotate`)이 없다. `?category=`가 있으면 종류를 slug로 한 번 더 읽는다(`:33`). 종류 메뉴는 `category_nav()`(`:9-13`, 쿼리 1번) |
| 템플릿 | `templates/catalog/product_list.html:17-28` | 상품 한 줄마다 `product.category.name`(`:20`) · `product.ingredient_names`(`:23`) · `product.stock_total`(`:24`) · `product.rating_summary` **두 번**(`:27` — 회색 글씨 조건 한 번, 표시 한 번)을 부른다 |
| 모델 | `catalog/models.py:51-72` | 세 속성이 부를 때마다 쿼리를 보낸다: `ingredient_names`는 `self.ingredients.order_by("name")`(`:54`), `stock_total`은 `self.stocks.filter(...).aggregate(...)`(`:62`), `rating_summary`는 `self.reviews.filter(...).aggregate(...)`(`:68`). `rating_summary`는 결과를 기억하지 않아 두 번 부르면 두 번 읽는다 |

## 2. 원인 — 잰 숫자를 계산으로 설명한다

상품 한 줄마다 쿼리 5번(N+1 쿼리):

| 쿼리 | 곳 | 상품마다 |
|---|---|---|
| 종류 이름 | `product_list.html:20` → 외래 키 지연 읽기 | 1 |
| 재료 목록 | `product_list.html:23` → `models.py:54` | 1 |
| 재고 합계 | `product_list.html:24` → `models.py:62` | 1 |
| 별점 집계 | `product_list.html:27` → `models.py:68` (두 번 부름) | 2 |

고정 쿼리: 상품 목록 1 + 종류 메뉴 1 + (종류를 골랐을 때) slug로 종류 읽기 1.

| 목록 | 계산 | 잰 값(`harness/results/1/measure-repro.json`) |
|---|---|---|
| 케이크 | 3 + 5 × 20 = 103 | 103 |
| 식빵·하드빵 | 3 + 5 × 120 = 603 | 603 |
| 전체 | 2 + 5 × 600 = 3,002 | 3,002 |

세 목록 모두 계산과 잰 값이 같다. 디버그 바 「쿼리 패턴별로 보기」(케이크)도 같다 — 별점 40번, 종류 · 재료 · 재고 20번씩, 고정 3개.
→ 원인: **목록이 상품마다 종류 · 재료 · 재고 · 별점(두 번)을 따로 읽는다.** 쿼리 수가 상품 수에 비례하므로 상품이 늘면 함께 느려진다.

## 3. 고칠 방법 두 가지를 견준다

제약 1(페이지 나누기 금지) · 제약 2(화면 결과 저장 금지)로 페이지 나누기와 캐시는 후보에서 뺐다.

| | 방법 A — 쿼리셋에서 미리 읽고, 모델 속성이 그 값을 쓴다 | 방법 B — 뷰가 행마다 값을 계산해 넘긴다 |
|---|---|---|
| 하는 일 | 뷰: `select_related("category")` · 재료를 이름순 `Prefetch` · 재고 합계와 보이는 리뷰의 합계·수를 `Subquery`로 `annotate`. 모델: 세 속성이 미리 읽은 값이 있으면 그것을 쓰고, 없으면 지금처럼 읽는다 | 뷰: 재고 · 리뷰를 상품별로 한 번에 집계(`values().annotate()`)해 사전으로 만들고, 행마다 재료 문자열 · 재고 · 별점 문자열을 계산해 넘긴다. 템플릿: 그 값을 읽게 바꾼다 |
| 바꾸는 파일 | `catalog/views.py` · `catalog/models.py` (2개, 템플릿은 그대로) | `catalog/views.py` · `templates/catalog/product_list.html` (2개) |
| 고친 뒤 쿼리 | 상품 수와 무관: 목록 1 + 재료 1 + 종류 메뉴 1 (+ 종류 slug 1) = 3~4개 | 상품 수와 무관: 목록 1 + 재료 1 + 재고 1 + 리뷰 1 + 종류 메뉴 1 (+1) = 5~6개 |
| 화면 값(R1~R7) | 규칙 계산(가나다순 3개 · 영업 매장만 · 숨김 제외 · 5 이상 올림 반올림)이 모델 한 곳에 그대로 남는다 | R3 · R4 · R5 계산을 뷰에 다시 써야 한다 — 상품 상세의 별점(`rating_summary`)과 계산이 두 곳으로 갈라진다 |
| 위험 | 재고와 리뷰를 한 쿼리에서 `Sum`으로 같이 묶으면 조인이 곱해져 값이 부푼다 → 각각 `Subquery`로 따로 집계해야 한다 | 규칙이 두 곳에 복사되어, 나중에 한쪽만 고치면 화면마다 값이 달라진다(문제 2와 같은 꼴) |

**추천: 방법 A.** 바꾸는 파일 수는 같지만(2개), 화면 값을 만드는 규칙이 모델 한 곳에 그대로 남아 목록과 상세가 같은 계산을 쓰고, 쿼리도 더 적다. 템플릿은 고치지 않는다.

## 4. 범위

- 바꿀 파일: `catalog/views.py`(`product_list`의 쿼리셋) · `catalog/models.py`(`Product.ingredient_names` · `stock_total` · `rating_summary`가 미리 읽은 값을 쓰게)
- 건드리지 않을 파일: `templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `catalog/shop_views.py` · `catalog/templatetags/member.py`(회원가 — 문제 2) · `reservations/`(문제 3) · `catalog/seeding.py` · `bakery/diagnostics.py` · `bakery/settings.py`(캐시를 두지 않는다 — 제약 2)
- 함께 영향받는 화면: **상품 상세** `/products/<slug>/` — 리뷰 머리의 별점이 같은 `Product.rating_summary`를 쓴다(`templates/catalog/product_detail.html:21`). 상세는 미리 읽은 값이 없으므로 지금처럼 직접 읽는 길을 탄다.
- 영향을 받지 않는 것(검색으로 확인): 홈의 종류 메뉴와 목록의 종류 필터는 `category_nav()`(`views.py:9`)를 쓰고 이번에 바꾸지 않는다. 상품 상세의 재료 · 재고 카드는 `shop_views.py:24-25`의 자체 쿼리를 쓴다. 픽업 예약 화면의 상품 선택(`templates/reservations/new.html:15`)은 `product.category.name`을 쓰지만 다른 뷰다.

## 5. 영향을 받는 기능 (검증 기준 「영향 범위」 표와 같다)

| 바꿀 코드 | 영향을 받는 기능 | 근거 |
|---|---|---|
| `views.py:product_list` | 상품 목록에 판매 중인 상품만 보인다 (R1) | `views.py:29` |
| `views.py:product_list` | 상품 목록의 나열 순서 — 종류 순서, 같은 종류는 이름 가나다순 (R2) | `views.py:29` · `product_list.html:17` |
| `views.py:product_list` | 상품 목록의 종류 칸 (새 기능 — 「지킬 기능」 표에 없다) | `product_list.html:20` |
| `views.py:product_list` | 상품 목록에서 상품명을 누르면 그 상품의 상세 화면 (R6) | `product_list.html:19` |
| `models.py:Product.ingredient_names` | 상품 목록의 주요 재료 칸 (R3) | `product_list.html:23` |
| `models.py:Product.stock_total` | 상품 목록의 재고 칸과 「품절」 (R4) · 바뀐 재고가 다음 요청에 바로 보인다 (R7) | `product_list.html:24-25` |
| `models.py:Product.rating_summary` | 상품 목록의 별점 칸과 「리뷰 없음」 (R5) · 바뀐 리뷰가 다음 요청에 바로 보인다 (R7) | `product_list.html:27` |
| `models.py:Product.rating_summary` | 상품 상세의 리뷰 머리에 보이는 별점 (R5) | `product_detail.html:21` |

## 6. 체크리스트와 견줌

`notes/keep-1.md`에는 지금 예시 한 줄(「★ 재고가 없으면 「품절」로 보인다」)뿐이다. 위 표의 기능 가운데 R1 · R2 · R3 · R5(목록과 상세) · R6 · R7 · 종류 칸이 체크리스트에 없다 — 3단계 전에 ★ 줄로 더해야 테스트로 지킬 수 있다.
