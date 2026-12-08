"""상품 목록 표의 회원가 칸에 쓰는 템플릿 필터.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
"""

from django import template
from django.conf import settings

register = template.Library()


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 목록에 보일 회원가(원)를 계산한다."""
    rate = settings.MEMBER_DISCOUNT_RATES[tier]
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10  # 10원 미만 버림
