"""픽업 예약 테스트 도우미 (강사 제공).

    from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

    store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)   # 08:00~20:00, 월요일 휴무
    with frozen_now("2026-12-01 14:00"):                                       # 지금 = 2026-12-01(화) 14:00 (서울 시각)
        result = reserve(self.client, store, "walnut-campagne", 2, "2026-12-02", "11:00")
    result == {"status": 200, "message": "예약 완료: 확인 번호 P00001", "ok": True}
    saved_counts() == {"reservations": 1, "notifications": 1}

- frozen_now는 django.utils.timezone.now를 바꿔 끼운다. 앱이 timezone.now()나 timezone.localtime()으로
  시각을 읽으면 고정된 시각을 보게 된다(datetime.now()를 직접 부르는 코드는 고정되지 않는다).
- reserve는 /reservations/new/ 에 화면과 같은 값을 POST하고, 화면의 결과 문구(#result-message)를 돌려준다.
"""

import datetime
import re
from contextlib import contextmanager
from unittest import mock
from zoneinfo import ZoneInfo

from catalog.models import Product, Store
from reservations.models import Notification, PickupSetting, Reservation

SEOUL = ZoneInfo("Asia/Seoul")


def at(text):
    """'2026-12-01 14:00' -> 서울 시각의 aware datetime"""
    return datetime.datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=SEOUL)


@contextmanager
def frozen_now(text):
    fixed = at(text)
    with mock.patch("django.utils.timezone.now", return_value=fixed):
        yield fixed


def make_pickup_store(name="본점", opens=8, closes=20, closed_weekday=0):
    store = Store.objects.create(name=name, is_open=True)
    PickupSetting.objects.create(store=store, opens=datetime.time(opens), closes=datetime.time(closes), closed_weekday=closed_weekday)
    return store


def reserve(client, store, product_slug, quantity, pickup_date, pickup_time):
    response = client.post(
        "/reservations/new/",
        {"store": store.pk, "product": product_slug, "quantity": quantity, "pickup_date": pickup_date, "pickup_time": pickup_time},
    )
    html = response.content.decode("utf-8")
    m = re.search(r'id="result-message"[^>]*>(.*?)</p>', html, flags=re.S)
    message = " ".join(m.group(1).split()) if m else ""
    return {"status": response.status_code, "message": message, "ok": message.startswith("예약 완료")}


def saved_counts():
    return {"reservations": Reservation.objects.count(), "notifications": Notification.objects.count()}


def product(slug):
    return Product.objects.get(slug=slug)
