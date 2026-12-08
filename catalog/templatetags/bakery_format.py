"""화면 표시 형식(강사 제공): 금액은 '4,350원'처럼 세 자리마다 쉼표를 찍는다."""

from django import template

register = template.Library()


@register.filter
def won(value):
    if value is None or value == "":
        return ""
    return f"{int(value):,}원"
