"""문제 3 — 받으면 안 되는 픽업 예약이 들어온다.

무엇을 재나(measure): 운영팀 요청의 경우 다섯을 화면으로 다시 해 보고, 결과가 업무 규칙과 같은지 센다.
    규칙과 같은 경우 N/5     고치기 전에는 2, 고친 뒤 5여야 한다
    휴무 요일 경우 중 맞음    C1: 월요일(휴무)은 거절, 일요일은 접수
    하루 한도 경우 중 맞음    C2: 같은 날이면 시각이 달라도 합계로 센다

어떻게 재나: 화면용 DB의 본점(08:00~20:00, 월요일 휴무)과 호두 깜빠뉴(본점 하루 한도 12개)를 쓴다.
    - 지금 시각을 2026-12-01(화) 14:00으로 고정한다 — 수업 시각과 상관없이 같은 결과가 나오게.
    - 트랜잭션 안에서 기존 예약을 비우고 경우마다 「먼저 있던 예약」을 넣은 뒤 화면에 예약을 보낸다.
    - 끝나면 모두 되돌린다(화면에서 만든 내 예약은 그대로 남는다).
"""

NAME = "받으면 안 되는 픽업 예약이 들어온다"
APP_CODE = ["reservations/views.py"]
DEFAULT_TESTS = ["reservations.tests.test_3_features"]

NOW = "2026-12-01 14:00"  # 화요일
STORE = "본점"
PRODUCT = "walnut-campagne"
DONE = "예약 완료"  # 접수되면 결과 문구가 이 말로 시작한다
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."

# (검증 기준 번호, 무엇을 보나, 먼저 있던 예약 [(픽업 일시, 수량)], 이번 예약 (픽업 일시, 수량), 규칙으로 정한 결과)
CASES = [
    ("C1", "휴무 요일인 월요일 픽업", [], ("2026-12-07 11:00", 2), MSG_CLOSED),
    ("C1", "휴무가 아닌 일요일 픽업", [], ("2026-12-06 11:00", 2), DONE),
    ("C2", "같은 날 다른 시각 — 한도를 넘는 수량(10 + 3 > 12)", [("2026-12-02 11:00", 10)], ("2026-12-02 12:00", 3), MSG_OVER),
    ("C2", "같은 날 다른 시각 — 한도를 딱 채우는 수량(10 + 2 = 12)", [("2026-12-02 11:00", 10)], ("2026-12-02 12:00", 2), DONE),
    ("C2", "다른 날의 예약은 세지 않는다", [("2026-12-03 11:00", 10)], ("2026-12-02 12:00", 10), DONE),
]
GROUPS = {"C1": "휴무 요일", "C2": "하루 한도"}


def _matches(expected, shown):
    """접수는 확인 번호가 붙으므로 앞부분만, 거절 안내는 글자 그대로 비교한다."""
    return shown.startswith(DONE) if expected == DONE else shown == expected


def measure():
    from django.db import transaction
    from django.test import Client

    from catalog.models import Product, Store
    from reservations.models import Reservation
    from reservations.tests.flow import at, frozen_now, reserve

    store = Store.objects.get(name=STORE)
    product = Product.objects.get(slug=PRODUCT)
    results = []
    for group, what, prior, (pickup, quantity), expected in CASES:
        with transaction.atomic():
            Reservation.objects.all().delete()  # 화면에서 만든 예약이 결과에 섞이지 않게(아래에서 되돌린다)
            for prior_pickup, prior_quantity in prior:
                Reservation.objects.create(store=store, product=product, quantity=prior_quantity,
                                           pickup_at=at(prior_pickup), created_at=at(NOW))
            pickup_date, pickup_time = pickup.split(" ")
            with frozen_now(NOW):
                shown = reserve(Client(), store, PRODUCT, quantity, pickup_date, pickup_time)["message"]
            transaction.set_rollback(True)
        ok = _matches(expected, shown)
        results.append({"group": group, "what": what, "pickup": pickup, "quantity": quantity,
                        "expected": expected, "shown": shown, "ok": ok})
        print(f"  {'같음' if ok else '다름'}  {group} {what}: 규칙 「{expected}」 / 화면 「{shown}」")

    right = sum(r["ok"] for r in results)
    metrics = {"확인한 경우": len(results), "규칙과 같은 경우": right}
    for group, label in GROUPS.items():
        mine = [r for r in results if r["group"] == group]
        metrics[f"{label} 경우"] = len(mine)
        metrics[f"{label} 경우 중 맞음"] = sum(r["ok"] for r in mine)
    print(f"규칙과 같은 경우 {right}/{len(results)} (요청의 경우를 화면으로 다시 해 본 결과)")

    conditions = {"store": "본점 08:00~20:00 월요일 휴무", "product": "walnut-campagne (본점 하루 한도 12개)", "now": NOW,
                  "cases": "docs/request-3.md의 경우 + 경계(한도를 딱 채움 · 다른 날)"}
    return metrics, {"cases": results}, conditions


def row_tails(m):
    return {group: f"{label} 경우 {m[f'{label} 경우']}건 중 {m[f'{label} 경우 중 맞음']}건이 규칙과 같음"
            for group, label in GROUPS.items()}


# 일부러 넣는 버그(형식은 p1_product_list.py의 MUTATIONS 위 주석을 본다).
# 모두 회귀 테스트가 잡아야 하는 버그다: 이번에 고치지 않는 규칙(RP2~RP6 · 저장)을 테스트가 정말 지키는지 확인한다.
# 고친 뒤 그 줄의 모양이 바뀌었으면 「적용할 수 없음」으로 나오고 세지 않는다.
_VIEW = "reservations/views.py"
MUTATIONS = {
    "no-lead-time": {
        "what": "2시간 규칙(RP3)을 빼먹는다",
        "caught_by": "RP3",
        "edits": [{"files": _VIEW,
                   "find": "elif pickup_at < now + datetime.timedelta(hours=settings.RESERVATION_LEAD_HOURS):",
                   "replace": "elif False:"}],
    },
    "closing-boundary": {
        "what": "마감 30분 전 시각(19:30)을 받지 않는다(조건이 한 칸 어긋남: 「19:30까지」를 「19:30 전」으로)",
        "caught_by": "RP2",
        "edits": [{"files": _VIEW, "find": "pickup_time > last_pickup", "replace": "pickup_time >= last_pickup"}],
    },
    "max-days-boundary": {
        "what": "7일째 날도 받지 않는다(조건이 한 칸 어긋남: 「7일 이내」를 「7일 미만」으로)",
        "caught_by": "RP4",
        "edits": [{"files": _VIEW,
                   "find": "pickup_date > now.date() + datetime.timedelta(days=settings.RESERVATION_MAX_DAYS)",
                   "replace": "pickup_date >= now.date() + datetime.timedelta(days=settings.RESERVATION_MAX_DAYS)"}],
    },
    "quantity-max-boundary": {
        "what": "10개를 받지 않는다(조건이 한 칸 어긋남: 「10개까지」를 「10개 미만」으로)",
        "caught_by": "RP5",
        "edits": [{"files": _VIEW, "find": "quantity > settings.RESERVATION_MAX_QUANTITY",
                   "replace": "quantity >= settings.RESERVATION_MAX_QUANTITY"}],
    },
    "capacity-exact-boundary": {
        "what": "남은 수량을 딱 맞게 채우는 예약을 받지 않는다(조건이 한 칸 어긋남: 「한도까지」를 「한도 미만」으로)",
        "caught_by": "RP6",
        "edits": [{"files": _VIEW, "find": "if already + quantity > daily_limit:",
                   "replace": "if already + quantity >= daily_limit:"}],
    },
    "no-notification": {
        "what": "예약에 성공해도 매장 알림을 저장하지 않는다",
        "caught_by": "OK",
        "edits": [{"files": _VIEW, "find": "Notification.objects.create(", "replace": "(lambda **kw: None)("}],
    },
}
