# 문제 2 코드 리뷰 — 골드 회원 금액이 화면마다 다르다

리뷰: `review-diff`(이 대화를 모르는 서브에이전트, Explore) · 근거: `git status` · `git diff baseline-2` · 새 파일 `catalog/pricing.py` · 직접 돌린 `harness\check.py 2 --label after` 출력.

## 결론

**필수 수정: 없음.** 범위 · 기능 유지 · 완료 조건 · 일반성 네 가지를 모두 채운다.

## 확인한 결과

| 확인 | 결과 | 근거 |
|---|---|---|
| 1. 약속한 범위 | 지켰다 | 바뀐 파일 = 「바꿀 파일」 5개(`catalog/pricing.py` 새로 · `shop_views.py` · `templatetags/member.py` · `context_processors.py` · `templates/partials/header_extra.html`). `git diff --stat baseline-2 -- catalog/tests reservations/tests harness bakery` 비어 있음. `[범위] 통과 — baseline-2 뒤 바꿀 파일 5개 중 5개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로` |
| 2. 기능 유지 | 그대로다 | `[영향 범위] 바꿀 코드 8곳 → 영향을 받는 기능 7개 · 그중 테스트가 없는 기능 0개` · `[회귀 테스트] 4개 중 4개 통과`. 제약 1 · 2: 설정 참조는 `catalog/pricing.py:12` 한 곳, 하드코딩 0곳, 버림 규칙은 `pricing.py:20-21`에만. 제약 3: `bakery/settings.py:69` 그대로. 제약 4: `templates/catalog/*.html` · `bakery_format.py` 변경 없음, 배너 문구 「골드 회원 10% 할인」 그대로 |
| 3. 요청 완료 | 끝냈다 | `[재현 테스트] 3개 중 3개 통과` — C1 장바구니 단가 3,910원 = 상세 3,910원 · G1 설정 반영 화면 5/5 · G2 설정 참조 1곳 · 하드코딩 0곳. 15%로 바꿀 곳 4 → 1. 일반 등급은 할인율 0이라 `pricing.py:18-19`가 버림을 건너뛰어 2,995원이 그대로다(P1 테스트 통과) |
| 4. 일반적인 수정 | 그렇다 | 테스트 데이터 값(4,350 · 2,995 · 15)이나 특정 상품 · 등급 분기가 없다. 모든 단가가 `member_price(price, tier)` 한 함수를 지난다 |

## 지적

| 구분 | 파일:줄 | 내용 | 고칠 방법 |
|---|---|---|---|
| 참고 | catalog/context_processors.py:13 · catalog/pricing.py:12 | 컨텍스트 프로세서가 모든 화면에서 `MEMBER_DISCOUNT_RATES[tier]`를 읽으므로, 세션 등급이 설정 키에 없으면 모든 화면에서 KeyError가 난다. 지금은 `shop_views.py`의 `if tier in TIERS`가 걸러 일어나지 않는다 | 지금은 고치지 않는다. 운영팀이 등급 키를 바꿀 때 `TIERS`와 함께 맞춘다 |
| 참고 | templates/partials/header_extra.html:11 | 배너 조건이 「등급이 골드」에서 「적용 할인율이 0이 아님」으로 바뀌었다 — 골드 할인율을 0으로 두면 배너가 사라진다. P4(배너 할인율 = 실제 할인율)와는 맞다 | 고치지 않는다. 운영팀이 이 동작을 받아들이는지만 확인한다 |
