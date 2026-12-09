# 문제 1 상품 목록 검증 기준 — 지킬 기능과 재현 테스트

- 검증 기준 = 고치기 전후에 바뀌면 안 되는 기능(회귀 테스트)과, 1단계(문제 재현)에서 본 문제를 재현하는 조건(재현 테스트)의 목록이다. 회귀 테스트가 「지킬 기능」 표를, 재현 테스트가 「재현 테스트」 표를 검사한다.
- 개선 요청서: `docs/request-1.md` · 업무 규칙: `docs/rules-1.md`(R1~R7 · 제약 사항)
- 테스트가 「맞다」고 볼 값은 **업무 규칙으로 계산한 값**이다. 지금 화면에 나오는 값을 베끼지 않는다(베끼면 버그까지 정답이 된다).
- 표의 번호(R4 · C1 …)는 「기능 한 줄 → 테스트(`test_r4_…`) → 검사 출력에서 그 기능의 한 줄」을 잇는 고리다. 사람은 기능 이름으로 읽는다.

| 이 문서의 절 | 채우는 때 | 채우는 사람 |
|---|---|---|
| 문제 기록 · 재현 | 1단계 문제 재현 | Claude(재서 채우고 내가 승인) |
| 문제 기록 · 원인 분석 추천안, 영향 범위 표의 앞 세 칸 | 2단계 원인 · 범위 | Claude(내가 읽고 판단) |
| 지킬 기능 · 재현 테스트 표의 비어 있는 칸, 영향 범위 표의 마지막 칸, 비교표 | 3단계 기능 중심 테스트 | Claude(내가 쓰기 확인 창에서 확인) |

## 문제 기록

### 재현 — 1단계에 Claude가 재서 채운다(쓰기 확인 창에서 내가 보고 승인한다)

보낼 말: 교안 「1단계 문제 재현」 장의 측정 프롬프트를 내가 Claude 창에 보낸다.

| 화면 | 상품 수 | 쿼리 수 | 쿼리 ÷ 상품 | 시간(ms, 참고) |
|---|---|---|---|---|
| 케이크 `/products/?category=cake` | 20 | 103 | 5.15 | 65.2 |
| 식빵·하드빵 `/products/?category=bread` | 120 | 603 | 5.03 | 401.5 |
| 전체 `/products/` | 600 | 3,002 | 5.00 | 2,008.0 |

- 쿼리 수는 무엇에 비례하나: 화면에 나오는 상품 수에 비례한다 — 상품 1개당 5개 + 고정 2~3개(103 = 5×20+3 · 603 = 5×120+3 · 3,002 = 5×600+2). 측정: `harness\measure.py 1 --label repro`(`harness/results/1/measure-repro.json`), 시간은 5회 측정의 중앙값이며 PC마다 달라 참고용이다.

### 원인 분석 추천안 — 2단계(원인 · 범위)에 분석이 끝나면 Claude가 채운다(내가 쓰기 확인 창에서 읽고 판단한다)

「함께 영향받는 화면」 = 바꿀 코드를 함께 쓰는 다른 화면이다(예: 공용 함수나 공용 템플릿을 바꾸면 그것을 쓰는 다른 화면).

- 원인: 목록 템플릿(`templates/catalog/product_list.html:17-28`)이 상품 한 줄마다 종류(`:20`) · 재료(`:23` → `catalog/models.py:54`) · 재고(`:24` → `models.py:62`) · 별점 두 번(`:27` → `models.py:68`)을 따로 읽어, 쿼리가 상품마다 5번 나간다. 뷰(`catalog/views.py:29`)는 관련 데이터를 미리 읽지 않는다. 케이크 3 + 5 × 20 = 103 · 식빵·하드빵 3 + 5 × 120 = 603 · 전체 2 + 5 × 600 = 3,002 — 잰 숫자와 같다.
- 추천 방법과 이유: 방법 A — 뷰의 쿼리셋에서 종류(`select_related`) · 재료(이름순 `Prefetch`) · 재고 합계와 보이는 리뷰의 합계 · 수(각각 `Subquery` — 한 쿼리에서 같이 `Sum`하면 조인이 곱해져 값이 부푼다)를 미리 읽고, 모델 속성은 미리 읽은 값이 있으면 그것을 쓴다. 방법 B(뷰가 행마다 값을 계산해 넘김)와 바꾸는 파일 수는 같지만, A는 R3 · R4 · R5 계산이 모델 한 곳에 남아 목록과 상세가 같은 계산을 쓰고 쿼리도 3~4개로 더 적다. 페이지 나누기 · 캐시는 제약 1 · 2로 뺐다. 화면 값은 그대로다.
- 바꿀 파일(이 파일만 수정 스킬이 고친다 — 경로만): catalog/views.py · catalog/models.py
- 건드리지 않을 파일: templates/catalog/product_list.html · templates/catalog/product_detail.html · catalog/shop_views.py · catalog/templatetags/member.py(문제 2) · reservations/(문제 3) · catalog/seeding.py · bakery/diagnostics.py · bakery/settings.py(캐시를 두지 않는다 — 제약 2)
- 함께 영향받는 화면: 상품 상세 `/products/<slug>/` — 리뷰 머리의 별점이 같은 `Product.rating_summary`를 쓴다(`templates/catalog/product_detail.html:21`)
- 영향 요약(한 문장 — 기능마다의 근거는 아래 「영향 범위」 표): 파일 2개를 바꾸면 상품 목록의 나열 · 종류 · 재료 · 재고 · 별점 칸과 상품명 링크, 상품 상세의 별점이 영향을 받는다.
- 자세한 분석: `notes/analysis-1.md`

## 지킬 기능 (회귀 테스트: 고치기 전후 모두 통과)

데이터 · 값 칸은 3단계(기능 중심 테스트)에 테스트 스킬이 채운다. 값은 업무 규칙으로 계산한 값과 그 식이다.

| 번호 | 지킬 기능 (사람이 읽는 이름) | 테스트 데이터 | 규칙으로 계산한 화면 값 (식) |
|---|---|---|---|
| R1 | 판매 중인 상품만 목록에 보인다 | 판매 중 5개 + 판매 중지 1개 | 5줄, 판매 중지 상품 없음 (판매 중만 센다: 6 − 1 = 5) |
| R2 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | 식빵(순서 2) 「우유 식빵」을 먼저, 케이크(순서 1) 「호두 롤」 → 「녹차 롤」 순으로 등록 | 녹차 롤, 호두 롤, 우유 식빵 · 종류 칸 케이크, 케이크, 식빵 (종류 순서 1 → 2, 그 안에서 ㄴ < ㅎ) |
| R3 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | 재료 3개(버터, 밀가루, 달걀) · 4개(설탕, 버터, 밀가루, 달걀) · 5개(호두, 버터, 밀가루, 설탕, 달걀) — 모두 이름순과 다르게 넣음 | 「달걀, 밀가루, 버터」 · 「달걀, 밀가루, 버터 외 1개」 · 「달걀, 밀가루, 버터 외 2개」 (가나다순 앞 3개 + 외 (N − 3)개, N ≤ 3이면 「외」 없음) |
| R4 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | 영업 3 · 4 + 휴업 10(리뷰 3개 함께) · 휴업에만 5 · 영업 0 · 영업 1 | 「7개」 · 「품절」 · 「품절」 · 「1개」 (3 + 4 = 7, 휴업 제외, 합 0이면 품절) |
| R5 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | 보이는 4 · 4 · 5 · 4 + 숨김 1 (목록과 상세) · 리뷰 0개 · 숨김 3점만 · 보이는 5점 1개 | 「4.3 (4)」 목록 · 상세 모두 · 「리뷰 없음」 · 「리뷰 없음」 · 「5.0 (1)」 (17 ÷ 4 = 4.25 → 5 이상 올림 4.3) |
| R6 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | slug `cake-001`인 「링크 상품」 | 링크 `/products/cake-001/`, 그 화면 제목 「링크 상품」 |
| R7 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | 본점 3 + 강남점 4 → 본점을 8로 · 보이는 5점 1개 → 3점 리뷰 추가 | 「7개」 → 「12개」 (8 + 4) · 「5.0 (1)」 → 「4.0 (2)」 ((5 + 3) ÷ 2) |

## 재현 테스트 (1단계의 문제를 재현: 고치기 전에는 실패가 정상, 고친 뒤 통과)

| 번호 | 문제 (한 줄) | 테스트 데이터 | 통과 조건 |
|---|---|---|---|
| G1 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | `make_products`로 상품 5개(재료 4 · 재고 3행(휴업 1) · 리뷰 3개(숨김 1)) → 20개 더해 25개 | 상품 5개일 때와 25개일 때 `/products/`를 한 번 열 때의 쿼리 수가 같고(증가 0) 8개 이하 |

## 영향 범위 — 바꿀 코드가 영향을 주는 기능과 그 기능을 지키는 테스트

이번 수정이 어디까지 영향을 주는지를 **기능의 말로** 적는 표다. 왼쪽에서 오른쪽으로 읽는다: 무엇을 바꾸나 → 어느 기능이 영향을 받나 → 근거 → 그 기능을 어느 테스트가 지키나.

- 2단계(원인 · 범위): 원인 분석이 앞의 세 칸을 채운다. 바꿀 함수 · 템플릿마다 그것을 쓰는 곳을 검색해, 영향을 받는 기능을 화면의 말로 적는다. 「지킬 기능」 표에 있는 기능이면 번호를 괄호에 적고, 없으면 「새 기능」이라고 적는다.
- 3단계(기능 중심 테스트): 테스트 스킬이 마지막 칸을 채운다. 영향을 받는 기능마다 그 코드를 실행하는 테스트 번호를 적고, 테스트가 없는 기능은 이유를 적는다.
- 영향을 받는 기능이 내 체크리스트(`notes/keep-1.md`)에 없으면 ★ 줄로 더한다. 검사 출력은 이 표의 기능에 ★를 붙이고, 테스트가 없는 기능을 `[영향 범위]` 줄로 알린다.

| 바꿀 코드 (파일:함수) | 영향을 받는 기능 (어느 화면의 무엇) | 근거 (쓰는 곳 파일:줄) | 실행하는 테스트 |
|---|---|---|---|
| catalog/views.py:product_list | 상품 목록에 판매 중인 상품만 보인다 (R1) | catalog/views.py:29 | R1 (test_r1_only_active_products_listed) |
| catalog/views.py:product_list | 상품 목록의 나열 순서 — 종류 순서, 같은 종류는 이름 가나다순 (R2) | catalog/views.py:29 · templates/catalog/product_list.html:17 | R2 (test_r2_order_by_category_then_name) |
| catalog/views.py:product_list | 상품 목록의 종류 칸 (새 기능) | templates/catalog/product_list.html:20 | R2 (test_r2_order_by_category_then_name이 종류 칸도 확인 — 지킬 기능 표에 따로 번호가 없다) |
| catalog/views.py:product_list | 상품 목록에서 상품명을 누르면 그 상품의 상세 화면으로 간다 (R6) | templates/catalog/product_list.html:19 | R6 (test_r6_name_links_to_detail) |
| catalog/models.py:Product.ingredient_names | 상품 목록의 주요 재료 칸 (R3) | templates/catalog/product_list.html:23 | R3 (test_r3_three_ingredients_all_shown · test_r3_four_ingredients_one_more · test_r3_ingredients_sorted_by_name) |
| catalog/models.py:Product.stock_total | 상품 목록의 재고 칸과 「품절」 (R4) | templates/catalog/product_list.html:24-25 | R4 (test_r4_open_stores_only · test_r4_closed_store_only_is_soldout · test_r4_soldout_boundary) |
| catalog/models.py:Product.stock_total | 상품 목록에서 바뀐 재고가 다음 요청에 바로 보인다 (R7) | templates/catalog/product_list.html:24-25 | R7 (test_r7_stock_change_visible_next_request) |
| catalog/models.py:Product.rating_summary | 상품 목록의 별점 칸과 「리뷰 없음」 (R5) | templates/catalog/product_list.html:27 | R5 (test_r5_hidden_excluded_and_half_up · test_r5_no_visible_reviews) |
| catalog/models.py:Product.rating_summary | 상품 목록에서 바뀐 리뷰가 다음 요청에 바로 보인다 (R7) | templates/catalog/product_list.html:27 | R7 (test_r7_review_change_visible_next_request) |
| catalog/models.py:Product.rating_summary | 상품 상세의 리뷰 머리에 보이는 별점 (R5) | templates/catalog/product_detail.html:21 | R5 (test_r5_rating_in_detail) |

## 비교표 — 규칙으로 계산한 값과 지금 코드가 낸 값 (3단계에 테스트를 돌린 뒤 Claude가 채운다)

회귀는 같아야 하고(지금 코드도 규칙을 지킨다), 재현은 지금 달라야 한다(4단계 수정에서 고칠 이번 문제다). 회귀인데 다르면 Claude가 멈추고 묻는다.

| 번호 | 규칙으로 계산한 값 | 지금 코드가 낸 값 | 같나 | 뜻 |
|---|---|---|---|---|
| R1 | 5줄, 판매 중지 상품 없음 | 5줄, 판매 중지 상품 없음 | 같다 | 지금 코드도 규칙을 지킨다 |
| R2 | 녹차 롤, 호두 롤, 우유 식빵 · 종류 케이크, 케이크, 식빵 | 같은 순서 · 같은 종류 | 같다 | 〃 |
| R3 | 「달걀, 밀가루, 버터」 · 「… 외 1개」 · 「… 외 2개」 | 같은 글자 | 같다 | 〃 |
| R4 | 「7개」 · 「품절」 · 「품절」 · 「1개」 | 같은 글자 | 같다 | 〃 |
| R5 | 「4.3 (4)」(목록 · 상세) · 「리뷰 없음」 · 「리뷰 없음」 · 「5.0 (1)」 | 같은 글자 | 같다 | 〃 |
| R6 | `/products/cake-001/` → 제목 「링크 상품」 | 같다 | 같다 | 〃 |
| R7 | 「7개」 → 「12개」 · 「5.0 (1)」 → 「4.0 (2)」 | 같다 | 같다 | 〃 |
| G1 | 상품 5개와 25개에서 쿼리 수 같음(증가 0) · 8개 이하 | 상품 5개 → 쿼리 27개, 25개 → 127개(100개 증가) | 다르다 | 이번 문제 — 4단계 수정에서 고친다 |

## 테스트 작성 규칙

- 테스트 파일: `catalog/tests/test_1_features.py`(회귀) · `catalog/tests/test_1_problem.py`(재현). 테스트 이름은 이 문서의 번호로 시작한다(`test_r4_…` · `test_g1_…`).
- 실패 메시지는 숫자마다 단위를 붙인다. 예: 「상품 5개 → 쿼리 27개, 상품 25개 → 쿼리 127개(100개 증가)」.
- 제공 도구(고치지 않는다):
  - `catalog/tests/factories.py`: `make_category` · `make_store` · `make_product`(재료, 재고, 리뷰 포함) · `make_products(n)`(쿼리 수 확인용 대량 상품)
  - `catalog/tests/pages.py`: `read_rows(html)` — 목록 표를 화면에 보이는 글자 그대로 행 목록으로 읽는다

## 하지 말 것

- 베이스라인 커밋(`baseline-1` 태그) 뒤 테스트 · 검증 기준(「문제 기록」 절은 빼고) · 검증 도구 · seed 수정
