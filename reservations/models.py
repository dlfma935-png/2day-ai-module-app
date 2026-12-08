"""픽업 예약: 매장 영업시간·휴무 요일, 매장·상품별 하루 한도, 예약, 알림."""

from django.db import models

from catalog.models import Product, Store


class PickupSetting(models.Model):
    """매장의 픽업 영업시간과 휴무 요일(0=월요일 ... 6=일요일)."""

    store = models.OneToOneField(Store, on_delete=models.CASCADE, related_name="pickup_setting")
    opens = models.TimeField()
    closes = models.TimeField()
    closed_weekday = models.PositiveSmallIntegerField(help_text="0=월 ... 6=일")

    @property
    def label(self):
        return f"{self.opens:%H:%M}~{self.closes:%H:%M}, {'월화수목금토일'[self.closed_weekday]}요일 휴무"


class DailyCapacity(models.Model):
    """매장·상품별 하루 예약 한도. 행이 없으면 설정 RESERVATION_DEFAULT_DAILY_LIMIT를 쓴다."""

    store = models.ForeignKey(Store, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    daily_limit = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["store", "product"], name="unique_capacity")]


class Reservation(models.Model):
    store = models.ForeignKey(Store, on_delete=models.PROTECT)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    pickup_at = models.DateTimeField()
    created_at = models.DateTimeField()

    @property
    def confirmation_code(self):
        return f"P{self.id:05d}"


class Notification(models.Model):
    """매장에 보내는 알림(실습에서는 DB에 기록만 한다)."""

    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=200)
    created_at = models.DateTimeField()
