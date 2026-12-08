"""「예약 현황」 표 — 저장된 예약을 픽업 날짜 · 매장 · 상품별로 더해 보여 준다.

화면 표시용이다. 예약을 받을지 말지는 여기서 판단하지 않는다(판단은 views.reservation_new).
운영자가 한 화면에서 「그날 그 매장 그 상품에 예약이 몇 개 잡혔고 한도는 몇 개인지」를 보려고 만든 표다.
"""

from django.conf import settings
from django.utils import timezone

from .models import DailyCapacity, Reservation

WEEKDAYS = "월화수목금토일"


def daily_status():
    """표의 행 목록. 한 행 = 픽업 날짜 · 매장 · 상품 한 묶음의 예약 합계와 하루 한도.

    예약 수가 많지 않은 실습 앱이라 DB에서 묶지 않고 파이썬에서 더한다.
    날짜는 서울 시각 기준이다(저장은 UTC라서, 08:00 서울 예약은 UTC로는 전날이다).
    """
    limits = {(c.store_id, c.product_id): c.daily_limit for c in DailyCapacity.objects.all()}
    groups = {}
    reservations = Reservation.objects.select_related("store__pickup_setting", "product").order_by("pickup_at")
    for reservation in reservations:
        pickup_date = timezone.localtime(reservation.pickup_at).date()
        key = (pickup_date, reservation.store_id, reservation.product_id)
        row = groups.get(key)
        if row is None:
            row = groups[key] = {
                "date_label": f"{pickup_date:%m-%d}({WEEKDAYS[pickup_date.weekday()]})",
                "store_label": f"{reservation.store.name} ({reservation.store.pickup_setting.label})",
                "product": reservation.product.name,
                "total": 0,
                "limit": limits.get((reservation.store_id, reservation.product_id), settings.RESERVATION_DEFAULT_DAILY_LIMIT),
            }
        row["total"] += reservation.quantity
    rows = list(groups.values())
    for row in rows:
        row["over"] = row["total"] > row["limit"]
    return rows
