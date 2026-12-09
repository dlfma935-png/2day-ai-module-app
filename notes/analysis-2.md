# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

읽은 것: `docs/request-2.md` · `docs/rules-2.md` · `notes/problems.md` 「요청 2」 · `harness/CONTRACT-2.md` 「문제 기록」.
이번에는 코드를 고치지 않았다.

## 1. 코드를 따라간 길 — 화면 다섯 곳마다 회원가를 누가 계산하나

| 화면 | 요청 주소 → 뷰 | 회원가 · 할인율을 만드는 곳 | 계산 |
|---|---|---|---|
| 목록 회원가 칸 | `/products/` → `catalog.views.product_list` | `templates/catalog/product_list.html:22` → 필터 `catalog/templatetags/member.py:14-18` | 설정 `MEMBER_DISCOUNT_RATES[tier]`(`:16`) · `price × (100 − rate) // 100` · 10원 미만 버림 |
| 상세 회원가 | `/products/<slug>/` → `catalog.shop_views.product_detail` | `catalog/shop_views.py:16-19` | 설정(`:17`) · 같은 식 · 10원 미만 버림 — **목록과 같은 계산을 따로 한 번 더 적었다** |
| 장바구니 단가 · 줄 금액 · 합계 | `/cart/` → `catalog.shop_views.cart_view` | `catalog/shop_views.py:68-73` | `if tier == "gold"` · **`product.price * 0.9`를 `Decimal("1E1")`로 `ROUND_HALF_UP`(10원 단위 반올림)** (`:70`) |
| 주문 완료 단가 · 금액 | `POST /order/` → `catalog.shop_views.order_create` | `catalog/shop_views.py:91-97` | `if tier == "gold"` · **`int(product.price * 0.9) // 10 * 10`**(버림) (`:92`) |
| 헤더 배너 | 모든 화면 → `templates/base.html:57` → `templates/partials/header_extra.html:11` | 템플릿 글자 | **「골드 회원 10% 할인」을 그대로 적음** |

## 2. 원인 — 잰 금액을 계산으로 설명한다

호두 깜빠뉴 정가 4,350원, 골드, 2개:

| 화면 | 코드대로 계산 | 잰 값 |
|---|---|---|
| 목록 · 상세 | 4,350 × 90 // 100 = 3,915 → 3,915 − 5 = **3,910** | 3,910원 |
| 장바구니 단가 | 4,350 × 0.9 = 3,915 → 10원 단위 반올림 → **3,920**, 합계 3,920 × 2 = **7,840** | 3,920원 / 7,840원 |
| 주문 단가 · 금액 | int(3,915.0) // 10 × 10 = **3,910**, 3,910 × 2 = **7,820** | 7,820원 |
| 헤더 배너 | 글자 그대로 | 「골드 회원 10% 할인」 |

원인은 둘이다.
1. **같은 회원가 규칙이 네 곳에 따로 적혀 있고, 장바구니만 끝자리를 반올림한다**(`shop_views.py:70`). 그래서 상세 3,910원과 장바구니 3,920원이 갈린다(C1).
2. **장바구니 · 주문 · 배너는 설정을 읽지 않고 0.9 · 「10%」를 직접 적었다**(`shop_views.py:70` · `:92` · `header_extra.html:11`). 할인율을 15%로 바꾸면 설정 반영 화면이 2/5에 머문다(G1), 설정 참조 2곳 · 하드코딩 3곳(G2).

## 3. 15%로 바꾸려면 지금 코드로 몇 곳을 고쳐야 하나 — 4곳

| 곳 | 까닭 |
|---|---|
| `bakery/settings.py:69` 설정 | 운영팀이 바꾸는 한 줄 |
| `catalog/shop_views.py:70` 장바구니 | `0.9` 직접 적음 |
| `catalog/shop_views.py:92` 주문 | `0.9` 직접 적음 |
| `templates/partials/header_extra.html:11` 배너 | 「10%」 직접 적음 |

회원가를 계산하거나 할인율을 쓰는 곳은 모두 다섯이다: 목록 필터(`member.py:16-18`) · 상세(`shop_views.py:17-19`) · 장바구니(`:68-72`) · 주문(`:91-94`) · 배너(`header_extra.html:11`). 목록 · 상세는 설정을 따르지만 계산식이 둘로 복사돼 있다. 측정(`measure.py 2 --label repro`)의 「15%로 바꿀 곳 4곳」과 같다.

## 4. 고칠 방법 두 가지를 견준다

제약 1 · 2(설정 한 곳, 화면 코드에 숫자 · 문구 · 끝자리 규칙 금지) · 제약 3(설정값은 바꾸지 않음) · 제약 4(표시 형식 · 화면 그대로)를 지킨다.

| | 방법 A — 회원가 규칙을 새 모듈 `catalog/pricing.py` 한 곳에 모은다 | 방법 B — 규칙을 템플릿 필터 모듈 `member.py`에 두고 뷰가 그것을 가져다 쓴다 |
|---|---|---|
| 하는 일 | `pricing.py`: 할인율(설정을 읽는 유일한 곳)과 회원가(정가 × (100 − 할인율) ÷ 100, 10원 미만 버림, 할인율 0이면 정가) 함수. 필터 · 상세 · 장바구니 · 주문이 이 함수를 부르고, 컨텍스트 프로세서가 할인율을 넘겨 배너가 그 값을 쓴다 | `member.py`의 필터 함수를 뷰 · 컨텍스트 프로세서가 import해 쓰고, 배너는 컨텍스트 프로세서가 넘긴 할인율을 쓴다 |
| 바꾸는 파일 | `catalog/pricing.py`(새로) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` (5개) | `catalog/templatetags/member.py` · `catalog/shop_views.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` (4개) |
| 고친 뒤 | 설정 참조 1곳(`pricing.py`) · 하드코딩 0곳 · 설정 반영 5/5 · 15%로 바꿀 곳 1곳 | 같다 |
| 위험 | 새 파일 하나가 는다 | 뷰가 화면 표시용 템플릿 필터 모듈에 기대게 된다 — 업무 규칙(가격)이 표시 계층에 남아, 다음에 누가 필터만 고치면 장바구니 · 주문 금액까지 바뀐다 |

**추천: 방법 A.** 파일이 하나 더 많지만, 회원가 규칙이 화면과 무관한 한 곳(`pricing.py`)에만 있고 필터 · 뷰 · 배너가 모두 그것을 부른다. 제약 1 · 2의 「한 곳」을 가장 곧게 지킨다. 장바구니도 같은 함수를 쓰므로 반올림 차이가 사라진다.

## 5. 범위

- 바꿀 파일: `catalog/pricing.py`(새로) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html`
- 건드리지 않을 파일: `bakery/settings.py`(할인율 값은 운영팀이 바꾼다 — 제약 3) · `catalog/templatetags/bakery_format.py`(금액 표시 형식 — 제약 4) · `templates/catalog/*.html`(화면 구성 — 제약 4) · `catalog/views.py` · `catalog/models.py`(요청 1) · `reservations/`(요청 3) · seed · `bakery/diagnostics.py`
- 함께 영향받는 화면: 회원가를 보이는 네 화면(목록 · 상세 · 장바구니 · 주문 완료)과, 모든 화면 머리글에 들어가는 헤더 배너(`base.html:57` → `header_extra.html`). 일반 등급에서도 같은 코드를 지나므로 정가 표시(P1)도 영향을 받는다.

## 6. 영향을 받는 기능 (검증 기준 「영향 범위」 표와 같다)

| 바꿀 코드 | 영향을 받는 기능 | 근거 |
|---|---|---|
| `catalog/templatetags/member.py:member_price` | 상품 목록의 골드 회원가 칸 (P2) · 할인율 설정을 따르는가 (G1) | `templates/catalog/product_list.html:22` |
| `catalog/shop_views.py:product_detail` | 상품 상세의 골드 회원가 (P2) · 일반 등급 상세의 정가 (P1) | `templates/catalog/product_detail.html:8-9` |
| `catalog/shop_views.py:cart_view` | 장바구니 단가가 상세 회원가와 같다 (C1) · 골드 회원가 (P2) · 일반 등급은 정가 (P1) | `templates/catalog/cart.html:13` |
| `catalog/shop_views.py:cart_view` | 장바구니 줄 금액 = 단가 × 수량, 합계 = 줄 금액의 합 (P3) | `templates/catalog/cart.html:15` · `:20` |
| `catalog/shop_views.py:order_create` | 주문 완료의 단가 · 줄 금액 · 주문 금액 (P2 · P3) · 일반 등급은 정가 (P1) | `templates/catalog/order_complete.html:12-19` |
| `catalog/context_processors.py:member` · `templates/partials/header_extra.html` | 헤더 배너의 할인율 = 실제 할인율 (P4) · 일반 등급에는 배너 없음 (P1) | `templates/base.html:57` · `header_extra.html:11` |
| `catalog/pricing.py`(새로) | 할인율 설정만 바꾸면 다섯 화면이 따라간다 (G1) | 위 다섯 곳이 모두 부른다 |
| `catalog/pricing.py`(새로) | 할인율은 설정 한 곳에서만 읽고 화면 코드에 숫자를 적지 않는다 (G2) | `source_report()` — 지금 `shop_views.py:17` · `member.py:16` 참조, `shop_views.py:70` · `:92` · `header_extra.html:11` 하드코딩 |

## 7. 체크리스트와 견줌

`notes/keep-2.md`에는 아직 예시만 있다. 위 표의 기능 — 일반 등급 정가(P1, 장바구니 · 주문 · 배너 포함) · 골드 회원가(P2) · 줄 금액과 합계(P3) · 배너 할인율(P4) — 을 ★ 줄로 적어야 테스트로 지킬 수 있다. C1 · G1 · G2는 고칠 문제라 재현 테스트가 맡는다.
