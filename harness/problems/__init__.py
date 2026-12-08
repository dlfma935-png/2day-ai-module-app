"""문제별 정의 — 문제 하나가 파일 하나다.

    p1_product_list.py   문제 1 상품 목록이 느리다
    p2_member_price.py   문제 2 골드 회원 금액이 화면마다 다르다
    p3_pickup.py         문제 3 받으면 안 되는 픽업 예약이 들어온다

세 파일은 같은 이름의 값을 같은 순서로 갖는다. 문제 2 · 3을 볼 때도 같은 자리를 읽으면 된다.

    NAME            문제 한 줄 이름
    APP_CODE        이 문제에서 고치는 앱 파일(뮤테이션이 「고치기 전인가 뒤인가」를 가릴 때 본다)
    DEFAULT_TESTS   뮤테이션이 기본으로 돌리는 테스트(회귀 테스트)
    measure()       고치기 전후에 같은 방법으로 재는 숫자 → (지표, 원자료, 측정 조건)
    row_tails(m)    재현 테스트 줄 끝에 붙일 「지금 숫자」 → {검증 기준 번호: 글}
    MUTATIONS       일부러 넣는 버그 목록 → {이름: {what, caught_by, edits, …}}
"""

from importlib import import_module

MODULES = {1: "p1_product_list", 2: "p2_member_price", 3: "p3_pickup"}
NUMBERS = tuple(MODULES)


def get(problem):
    """문제 번호 → 그 문제의 모듈."""
    return import_module(f"harness.problems.{MODULES[int(problem)]}")


def all_mutations():
    """{뮤테이션 이름: (문제 번호, 뮤테이션)} — 문제 번호 순, 파일에 적힌 순서."""
    found = {}
    for number in NUMBERS:
        for name, mutation in get(number).MUTATIONS.items():
            found[name] = (number, mutation)
    return found
