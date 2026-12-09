"""회원가 규칙(업무 규칙 docs/rules-2.md P1 · P2).

할인율 설정 MEMBER_DISCOUNT_RATES를 읽고 회원가를 계산하는 곳은 이 파일 하나다(제약 1 · 2).
목록 필터 · 상품 상세 · 장바구니 · 주문 · 헤더 배너가 모두 여기를 부른다.
"""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%). 운영 설정에서만 읽는다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def member_price(price, tier):
    """등급에 맞는 단가(원). 할인이 없으면 정가(P1), 있으면 정가 × (100 − 할인율) ÷ 100에서 10원 미만을 버린다(P2)."""
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10
