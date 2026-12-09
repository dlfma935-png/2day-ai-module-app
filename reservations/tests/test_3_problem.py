"""문제 3 픽업 예약 — 재현 테스트. 고치기 전에는 실패가 맞고, 고친 뒤 통과해야 한다.

지금 = 2026-12-01(화) 14:00 서울 시각으로 고정한다. 본점 08:00~20:00, 월요일 휴무, 호두 깜빠뉴 하루 한도 12개.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_OVER_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class PickupProblemTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("식빵·하드빵", "bread"), slug="walnut-campagne")
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    def ask(self, quantity, pickup_date, pickup_time):
        with frozen_now(NOW):
            return reserve(self.client, self.store, "walnut-campagne", quantity, pickup_date, pickup_time)["message"]

    def prior(self, pickup, quantity):
        Reservation.objects.create(store=self.store, product=self.product, quantity=quantity,
                                   pickup_at=at(pickup), created_at=at(NOW))

    # 문제: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1)
    def test_c1_closed_monday_rejected(self):
        message = self.ask(2, "2026-12-07", "11:00")  # 월요일 — 본점 휴무
        self.assertEqual(message, MSG_CLOSED, f"월요일(휴무) 픽업: 규칙 「{MSG_CLOSED}」 / 화면 「{message}」")
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

    # 문제: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1)
    def test_c1_open_sunday_accepted(self):
        message = self.ask(2, "2026-12-06", "11:00")  # 일요일 — 본점 영업일
        self.assertTrue(message.startswith(DONE), f"일요일(영업) 픽업: 규칙 「예약 완료」 / 화면 「{message}」")

    # 문제: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2)
    def test_c2_same_day_other_time_over_limit(self):
        self.prior("2026-12-02 11:00", 10)
        message = self.ask(3, "2026-12-02", "12:00")  # 10 + 3 > 12
        self.assertEqual(message, MSG_OVER_2, f"같은 날 11:00에 10개 + 12:00에 3개: 규칙 「{MSG_OVER_2}」 / 화면 「{message}」")
        self.assertEqual(saved_counts()["reservations"], 1)

    # 문제: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2)
    def test_c2_same_day_exact_fill_and_other_day_not_counted(self):
        self.prior("2026-12-02 11:00", 10)
        message = self.ask(2, "2026-12-02", "12:00")  # 10 + 2 = 12, 한도를 딱 채운다
        self.assertTrue(message.startswith(DONE), f"같은 날 10 + 2 = 12: 규칙 「예약 완료」 / 화면 「{message}」")
        self.prior("2026-12-04 11:00", 10)
        message = self.ask(10, "2026-12-03", "12:00")  # 다른 날(12-04)의 예약은 세지 않는다
        self.assertTrue(message.startswith(DONE), f"다른 날 예약은 세지 않음: 규칙 「예약 완료」 / 화면 「{message}」")
