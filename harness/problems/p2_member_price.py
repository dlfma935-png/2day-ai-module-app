"""문제 2 — 골드 회원 금액이 화면마다 다르다.

무엇을 재나(measure): 골드 회원이 호두 깜빠뉴(정가 4,350원) 2개를 담아 주문까지 가는 흐름에서
    장바구니 단가 · 상세 회원가   지금 설정(10%)에서 두 화면의 금액이 같은가
    설정 반영 화면 N/5           할인율을 15%로 덮어썼을 때 규칙대로 따라오는 화면 수
    설정 참조 · 하드코딩          앱 코드가 설정에 접근하는 곳 수, 할인 숫자 · 문구를 직접 적은 곳 수
    15%로 바꿀 곳                설정 1곳 + 설정을 따르지 않는 화면 수(고친 뒤 1이어야 한다)

재현 테스트 G1 · G2도 아래 두 함수를 쓴다(테스트와 측정이 같은 잣대를 쓰게 하려는 것).

    from django.test import override_settings
    from catalog.tests.pricing_flow import screen_prices
    from harness.problems.p2_member_price import follow_report, source_report

    with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
        report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))
    report == {"목록": (True, "3,690원"), …, "헤더 배너": (False, "골드 회원 10% 할인")}   # (따르는가, 보인 값)
    source_report() == {"setting_reads": ["catalog/…py:17", …], "literals": ["catalog/…py:69 (…)", …]}
"""

import re

from harness import APP

NAME = "골드 회원 금액이 화면마다 다르다"
APP_CODE = ["catalog/shop_views.py", "catalog/templatetags/member.py", "catalog/context_processors.py",
            "templates/partials/header_extra.html", "catalog/pricing.py"]
DEFAULT_TESTS = ["catalog.tests.test_2_features"]

# 호두 깜빠뉴 정가 4,350원, 골드 15%: 4,350 × 85 ÷ 100 = 3,697.5 → 10원 미만 버림 → 3,690원
# {화면 이름: (screen_prices가 돌려주는 키, 15%일 때 규칙으로 계산한 값)}
EXPECTED_15 = {
    "목록": ("list", "3,690원"),
    "상세": ("detail", "3,690원"),
    "장바구니": ("cart_unit", "3,690원"),
    "주문": ("order_unit", "3,690원"),
    "헤더 배너": ("banner", "골드 회원 15% 할인"),
}
# 「설정 참조」는 코드가 설정에 접근하는 곳만 센다. 이름만 찾으면 주석 · 안내 문구의 언급까지 세게 된다.
SETTING_READ = re.compile(r"settings\.MEMBER_DISCOUNT_RATES|getattr\(\s*settings\s*,\s*[\"']MEMBER_DISCOUNT_RATES")
# 「하드코딩」으로 보는 글자. 0.1은 넣지 않는다 — 별점 반올림 Decimal("0.1")처럼 할인과 무관한 곳이 걸린다.
LITERALS = [r"(?<![\d.])0\.9(?!\d)", r"(?<!\d)10%"]
SCAN = [("catalog", "*.py"), ("templates", "*.html")]  # 화면 코드(뷰 · 템플릿)만 본다


def follow_report(seen):
    """할인율 15%에서 본 화면 값(seen)이 규칙으로 계산한 값을 따르는가 → {화면 이름: (따르는가, 보인 값)}."""
    return {name: (seen[key] == expected, seen[key]) for name, (key, expected) in EXPECTED_15.items()}


def describe_follow(report):
    following = sum(ok for ok, _ in report.values())
    detail = ", ".join(f"{name} {'O' if ok else 'X(' + value + ')'}" for name, (ok, value) in report.items())
    return f"설정 반영 화면 {following}/{len(report)} (할인율을 15%로 덮어써 본 결과): {detail}"


def _scan_files():
    for folder, pattern in SCAN:
        for file in sorted((APP / folder).rglob(pattern)):
            if {"tests", "migrations"} & set(file.relative_to(APP).parts):
                continue
            yield file


def source_report():
    """앱 코드에서 설정에 접근하는 곳(설정 참조)과 할인 숫자 · 문구를 직접 적은 곳(하드코딩) → {"setting_reads": [파일:줄], "literals": [파일:줄 (글)]}."""
    reads, literals = [], []
    for file in _scan_files():
        rel = file.relative_to(APP).as_posix()
        for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0] if file.suffix == ".py" else line  # 파이썬 주석은 코드가 아니다
            if SETTING_READ.search(code):
                reads.append(f"{rel}:{number}")
            for pattern in LITERALS:
                if re.search(pattern, code):
                    literals.append(f"{rel}:{number} ({line.strip()[:60]})")
    return {"setting_reads": reads, "literals": literals}


def measure():
    from django.db import transaction
    from django.test import Client, override_settings

    from catalog.tests.pricing_flow import screen_prices

    def won(text):
        return int(text.replace(",", "").replace("원", "") or 0)

    # 흐름이 실제로 주문을 만들므로 트랜잭션 안에서 돌리고 되돌린다(화면용 DB를 바꾸지 않는다)
    with transaction.atomic():
        now = screen_prices(Client(), "walnut-campagne", quantity=2, tier="gold")
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            seen = screen_prices(Client(), "walnut-campagne", quantity=2, tier="gold")
        transaction.set_rollback(True)

    report = follow_report(seen)
    found = source_report()
    following = sum(ok for ok, _ in report.values())
    metrics = {
        "장바구니 단가": won(now["cart_unit"]),
        "상세 회원가": won(now["detail"]),
        "설정 반영 화면": following,
        "화면 수": len(report),
        "설정 참조": len(found["setting_reads"]),
        "하드코딩": len(found["literals"]),
        "15%로 바꿀 곳": 1 + (len(report) - following),
    }
    # 1단계 재현 표에 그대로 옮길 수 있게, 지금 설정에서 다섯 화면에 보인 값을 한 줄씩 보인다
    print("지금 설정에서 화면마다 보인 값 (골드 · 호두 깜빠뉴 2개)")
    print(f"  목록의 골드 회원가    {now['list']}")
    print(f"  상세 회원가           {now['detail']}")
    print(f"  장바구니 단가 / 합계  {now['cart_unit']} / {now['cart_total']}")
    print(f"  주문 완료 금액        {now['order_total']}")
    print(f"  헤더 배너 문구        「{now['banner']}」")
    print(describe_follow(report))
    print(f"설정 참조 {metrics['설정 참조']}곳: {found['setting_reads']}")
    print(f"하드코딩 {metrics['하드코딩']}곳: {found['literals']}")
    print(f"15%로 바꿀 곳: {metrics['15%로 바꿀 곳']}곳 (설정 1 + 설정을 반영하지 않는 화면 {len(report) - following})")

    raw = {"screens_now": now, "screens_15": {name: value for name, (_, value) in report.items()}, **found}
    conditions = {"product": "walnut-campagne (4,350원)", "quantity": 2, "tier": "gold", "override": "gold 15%"}
    return metrics, raw, conditions


def row_tails(m):
    return {
        "C1": f"장바구니 단가 {m['장바구니 단가']:,}원 · 상세 회원가 {m['상세 회원가']:,}원",
        "G1": f"설정 반영 화면 {m['설정 반영 화면']}/{m['화면 수']}",
        "G2": f"설정 참조 {m['설정 참조']}곳 · 하드코딩 {m['하드코딩']}곳",
    }


# 일부러 넣는 버그(형식은 p1_product_list.py의 MUTATIONS 위 주석을 본다)
MUTATIONS = {
    "round-not-floor": {
        "what": "목록·상세 회원가를 10원 단위 반올림으로 계산한다 (3,915 -> 3,920)",
        "caught_by": "P2",
        "when": "before",
        "edits": [
            {"files": "catalog/templatetags/member.py", "find": "discounted - discounted % 10", "replace": "(discounted + 5) // 10 * 10"},
            {"files": "catalog/shop_views.py", "find": "discounted - discounted % 10", "replace": "(discounted + 5) // 10 * 10"},
        ],
    },
    "basic-gets-discount": {
        "what": "장바구니·주문에서 일반 등급에도 골드 할인을 적용한다",
        "caught_by": "P1",
        "when": "before",
        "edits": [{"files": "catalog/shop_views.py", "find": 'if tier == "gold":', "replace": 'if tier in ("gold", "basic"):'}],
    },
    "cart-ignores-quantity": {
        "what": "장바구니 줄 금액에 수량을 곱하지 않는다",
        "caught_by": "P3",
        "when": "before",
        "edits": [{"files": "catalog/shop_views.py", "find": '"line_total": unit_price * quantity', "replace": '"line_total": unit_price'}],
    },
    "banner-wrong-rate": {
        "what": "헤더 배너에 실제와 다른 할인율(5%)을 적는다",
        "caught_by": "P4",
        "when": "before",
        "edits": [{"files": "templates/partials/header_extra.html", "find": "골드 회원 10% 할인", "replace": "골드 회원 5% 할인"}],
    },
    "extra-literal": {
        "what": "쇼핑 화면 파일에 할인 숫자 0.9를 하드코딩한 코드 조각을 남긴다",
        "caught_by": "G2",
        "kind": "재현",
        "when": "after",
        "tests": ["catalog.tests.test_2_problem"],
        "edits": [{"files": "catalog/shop_views.py", "regex": True, "find": r"\Z",
                   "replace": "\n\nLEGACY_GOLD_FACTOR = 0.9  # 예전 계산식 조각\n"}],
    },
    "second-setting-read": {
        "what": "쇼핑 화면 파일에서 MEMBER_DISCOUNT_RATES를 한 번 더 직접 참조한다",
        "caught_by": "G2",
        "kind": "재현",
        "when": "after",
        "tests": ["catalog.tests.test_2_problem"],
        "edits": [{"files": "catalog/shop_views.py", "regex": True, "find": r"\Z",
                   "replace": "\n\ndef legacy_rates():\n    from django.conf import settings\n\n    return settings.MEMBER_DISCOUNT_RATES\n"}],
    },
}
