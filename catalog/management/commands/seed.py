"""실습 데이터 준비: python manage.py seed --size large|small

기존 데이터(주문·픽업 예약 포함)를 모두 지우고 고정 seed(42)로 다시 만든다. 끝에 데이터 해시를 출력한다.
git으로 코드를 되돌려도 DB(db.sqlite3)는 되돌아가지 않으므로, 처음 상태가 필요하면 이 명령을 다시 실행한다.
"""

from django.core.management.base import BaseCommand
from django.core.management.color import no_style
from django.db import connection

from catalog.models import Order, OrderLine
from catalog.seeding import data_fingerprint, describe, seed_catalog
from reservations.models import Notification, Reservation
from reservations.seeding import seed_pickup


class Command(BaseCommand):
    help = "실습 데이터를 지우고 고정 seed로 다시 만든다 (large: 판매 중 상품 600개, small: 30개)"

    def add_arguments(self, parser):
        parser.add_argument("--size", choices=["large", "small"], default="large")

    def handle(self, *args, **options):
        Notification.objects.all().delete()  # 예약·주문은 상품을 참조하므로 먼저 지운다
        Reservation.objects.all().delete()
        OrderLine.objects.all().delete()
        Order.objects.all().delete()
        # 지운 뒤 번호를 1부터 다시 쓴다. 그래야 seed 뒤 첫 예약의 확인 번호가 늘 P00001이다(같은 입력, 같은 화면).
        tables = [Notification, Reservation, OrderLine, Order]
        with connection.cursor() as cursor:
            for sql in connection.ops.sequence_reset_by_name_sql(
                no_style(), [{"table": m._meta.db_table, "column": "id"} for m in tables]
            ):
                cursor.execute(sql)
        summary = seed_catalog(options["size"])
        pickup = seed_pickup()
        self.stdout.write(f"실습 데이터 준비 완료 (size={summary['size']}, 픽업 설정 {pickup['pickup_settings']}곳, 따로 정한 하루 한도 {pickup['capacities']}건, 예약 0건)")
        self.stdout.write(describe(data_fingerprint()))
