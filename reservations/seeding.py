"""픽업 설정 데이터 (모듈 3). 날짜에 따라 달라지는 예약은 만들지 않는다(언제 실행해도 같은 데이터)."""

import datetime

from django.db import transaction

from catalog.models import Product, Store

from .models import DailyCapacity, Notification, PickupSetting, Reservation

# (매장 이름, 여는 시각, 닫는 시각, 휴무 요일 0=월)
HOURS = {
    "본점": (8, 20, 0),
    "강남점": (9, 21, 6),
    "서초점": (8, 20, 0),
    "판교점": (10, 20, 1),
    "분당점": (8, 20, 0),
    "일산점": (9, 19, 2),
    "수원점": (8, 20, 0),
    "인천점": (8, 20, 0),
}
# 하루 한도를 따로 정한 상품(나머지는 설정 RESERVATION_DEFAULT_DAILY_LIMIT)
CAPACITY = [("본점", "walnut-campagne", 12), ("본점", "milk-loaf", 30), ("강남점", "walnut-campagne", 8)]


@transaction.atomic
def seed_pickup():
    Notification.objects.all().delete()
    Reservation.objects.all().delete()
    DailyCapacity.objects.all().delete()
    PickupSetting.objects.all().delete()
    stores = {s.name: s for s in Store.objects.all()}
    for name, (opens, closes, closed) in HOURS.items():
        PickupSetting.objects.create(store=stores[name], opens=datetime.time(opens), closes=datetime.time(closes), closed_weekday=closed)
    for store, slug, limit in CAPACITY:
        DailyCapacity.objects.create(store=stores[store], product=Product.objects.get(slug=slug), daily_limit=limit)
    return {"pickup_settings": len(HOURS), "capacities": len(CAPACITY)}


def pickup_fingerprint():
    """픽업 설정의 내용(날짜 값 없음)."""
    rows = sorted(
        (p.store.name, f"{p.opens:%H:%M}", f"{p.closes:%H:%M}", p.closed_weekday)
        for p in PickupSetting.objects.select_related("store")
    )
    caps = sorted(DailyCapacity.objects.values_list("store__name", "product__slug", "daily_limit"))
    return {"pickup_settings": rows, "capacities": caps}
