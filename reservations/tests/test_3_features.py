"""문제 3 픽업 예약 — 회귀 테스트(지킬 기능). 고치기 전후 모두 통과해야 한다.

데이터는 notes/keep-3.md 「정답 데이터셋」이고, 맞다고 볼 결과는 docs/rules-3.md(RP2~RP6 · 제약 1 · 2)로 정한 결과다.
지금 = 2026-12-01(화) 14:00 서울 시각으로 고정한다. 픽업 날짜는 화~토요일만 쓴다 —
월요일 · 일요일은 이번에 고칠 휴무 요일 판단(재현 테스트 C1)이 걸려 있다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
DONE = "예약 완료"
MSG_TIME = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_OVER_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class PickupFeatureTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)  # 08:00~20:00, 월요일 휴무
        self.product = make_product("호두 깜빠뉴", make_category("식빵·하드빵", "bread"), slug="walnut-campagne")
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    def ask(self, quantity, pickup_date, pickup_time):
        with frozen_now(NOW):
            return reserve(self.client, self.store, "walnut-campagne", quantity, pickup_date, pickup_time)["message"]

    def assertDone(self, message):
        self.assertTrue(message.startswith(DONE), f"예약 완료여야 하는데 「{message}」")

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK)
    def test_ok_valid_reservation_saved_with_notification(self):
        message = self.ask(2, "2026-12-02", "11:00")  # 수요일
        self.assertEqual(message, "예약 완료: 확인 번호 P%05d" % Reservation.objects.get().id)
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK)
    def test_ok_rejected_reservation_saves_nothing(self):
        self.assertEqual(self.ask(11, "2026-12-02", "11:00"), MSG_QTY)
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2)
    def test_rp2_opening_and_last_pickup_boundaries(self):
        self.assertDone(self.ask(2, "2026-12-02", "19:30"))  # 마감 20:00 − 30분, 포함
        self.assertEqual(self.ask(2, "2026-12-02", "19:31"), MSG_TIME)
        self.assertDone(self.ask(2, "2026-12-02", "08:00"))  # 여는 시각, 포함
        self.assertEqual(self.ask(2, "2026-12-02", "07:59"), MSG_TIME)

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3)
    def test_rp3_two_hours_lead_boundary(self):
        self.assertDone(self.ask(2, "2026-12-01", "16:00"))  # 14:00 + 2시간, 포함
        self.assertEqual(self.ask(2, "2026-12-01", "15:59"), MSG_LEAD)

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4)
    def test_rp4_seven_days_boundary(self):
        self.assertDone(self.ask(2, "2026-12-08", "11:00"))  # 7일째(화), 포함
        self.assertEqual(self.ask(2, "2026-12-09", "11:00"), MSG_DAYS)  # 8일째(수)

    # 기능: 한 번에 1~10개만 받는다 (RP5)
    def test_rp5_quantity_boundaries(self):
        self.assertDone(self.ask(1, "2026-12-02", "11:00"))
        self.assertDone(self.ask(10, "2026-12-03", "11:00"))  # 다른 날 — 하루 한도와 섞이지 않게
        self.assertEqual(self.ask(0, "2026-12-04", "11:00"), MSG_QTY)
        self.assertEqual(self.ask(11, "2026-12-04", "11:00"), MSG_QTY)

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6)
    def test_rp6_same_time_capacity_boundary(self):
        Reservation.objects.create(store=self.store, product=self.product, quantity=10,
                                   pickup_at=at("2026-12-02 11:00"), created_at=at(NOW))
        self.assertEqual(self.ask(3, "2026-12-02", "11:00"), MSG_OVER_2)  # 10 + 3 > 12
        self.assertEqual(saved_counts()["reservations"], 1)  # 거절은 저장하지 않는다
        self.assertDone(self.ask(2, "2026-12-02", "11:00"))  # 10 + 2 = 12, 한도를 딱 채운다

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO)
    def test_prio_single_highest_priority_message(self):
        self.assertEqual(self.ask(11, "2026-12-09", "07:59"), MSG_QTY)  # 수량 → 날짜 → … 순서
        self.assertEqual(self.ask(2, "2026-12-09", "07:59"), MSG_DAYS)  # 날짜 범위가 영업시간보다 먼저
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})
