"""문제 1 — 상품 목록이 점점 느려진다.

무엇을 재나(measure): 목록 세 화면(케이크 · 식빵·하드빵 · 전체)을 한 번 열 때의
    쿼리 수 · 행 수     문제의 크기. 고친 뒤 쿼리 수가 상품 수와 무관해져야 한다
    시간 중앙값(ms)     참고용. PC마다 달라서 통과 기준으로 쓰지 않는다
    표 해시             화면에 보이는 글자를 줄여 계산한 값. 고치기 전후에 같아야 한다(화면이 그대로라는 증거)

전제: manage.py seed --size large 로 만든 데이터(판매 중 상품 600개). 화면용 DB를 읽기만 한다.
"""

import hashlib
import json
import re
import statistics
import time

NAME = "상품 목록이 느리다"
APP_CODE = ["catalog/views.py", "catalog/models.py", "templates/catalog/product_list.html"]
DEFAULT_TESTS = ["catalog.tests.test_1_features"]

LISTS = {"케이크": "/products/?category=cake", "식빵·하드빵": "/products/?category=bread", "전체": "/products/"}
WARMUP = 1  # 시간을 재기 전에 버리는 요청 수(첫 요청은 템플릿을 읽느라 느리다)
REPEAT = 5  # 시간을 재는 요청 수(중앙값을 쓴다)
DETAIL_CATEGORY = "cake"  # 표 해시에 넣을 상품 상세 화면의 종류(상세의 별점은 목록과 같은 계산을 쓴다)
RATING_HEAD = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def text_hash(value):
    """화면 글자(행 목록 · 문구 목록)의 sha256 앞 12자. 같은 데이터에서 글자 하나라도 바뀌면 달라진다."""
    data = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(data).hexdigest()[:12]


def measure():
    from django.db import connection
    from django.test import Client
    from django.test.utils import CaptureQueriesContext

    from catalog.models import Product
    from catalog.seeding import data_fingerprint
    from catalog.tests.pages import read_rows

    if data_fingerprint()["products_active"] != 600:
        raise SystemExit("[중단] 판매 중 상품이 600개가 아닙니다. 서버를 끄고 .\\.venv\\Scripts\\python.exe manage.py seed --size large 를 실행한 뒤 다시 측정하세요.")
    client = Client()
    metrics, raw = {}, {}

    # 1) 쿼리 수: 목록을 한 번 열 때 DB로 나간 쿼리를 센다
    for name, url in LISTS.items():
        with CaptureQueriesContext(connection) as captured:
            response = client.get(url)
        metrics[f"{name} 쿼리 수"] = len(captured.captured_queries)
        metrics[f"{name} 행 수"] = response.content.count(b"data-product=")
        print(f"쿼리 수  {url:28s} 행 {metrics[f'{name} 행 수']:4d}개  쿼리 {metrics[f'{name} 쿼리 수']:,}개")

    # 2) 시간: 쿼리를 세는 부하가 섞이지 않게 따로 반복해서 잰다
    for name, url in LISTS.items():
        for _ in range(WARMUP):
            client.get(url)
        samples = []
        for _ in range(REPEAT):
            started = time.perf_counter()
            client.get(url)
            samples.append(round((time.perf_counter() - started) * 1000, 1))
        raw[f"{name} 시간(ms)"] = samples
        metrics[f"{name} 시간 중앙값(ms)"] = round(statistics.median(samples), 1)
        print(f"시간     {url:28s} 중앙값 {metrics[f'{name} 시간 중앙값(ms)']:,.1f}ms  개별 측정값 {samples}")

    # 3) 표 해시: 실제 데이터 화면에 보이는 글자가 고치기 전후에 그대로인가
    for name, url in LISTS.items():
        metrics[f"{name} 표 해시"] = text_hash(read_rows(client.get(url).content))
    heads = []
    slugs = Product.objects.filter(is_active=True, category__slug=DETAIL_CATEGORY).order_by("slug").values_list("slug", flat=True)
    for slug in slugs:
        found = RATING_HEAD.search(client.get(f"/products/{slug}/").content.decode("utf-8"))
        heads.append([slug, " ".join(found.group(1).split()) if found else None])
    metrics["상세 별점 표 해시"] = text_hash(heads)
    raw["상세 별점"] = heads
    print(f"표 해시 세 목록 {' · '.join(metrics[f'{n} 표 해시'] for n in LISTS)} · 상세 별점({len(heads)}개) "
          f"{metrics['상세 별점 표 해시']}")

    conditions = {"client": "Django 테스트 클라이언트(같은 프로세스), 로그인·세션 없음, DEBUG=False, 디버그 바 꺼짐",
                  "urls": LISTS, "warmup": WARMUP, "repeat": REPEAT,
                  "table_hash": f"세 목록의 read_rows 글자 + 상품 상세(종류 {DETAIL_CATEGORY}) 별점 글자, sha256 앞 12자"}
    return metrics, raw, conditions


def row_tails(m):
    return {"G1": f"쿼리 수 케이크 {m['케이크 쿼리 수']:,} · 식빵·하드빵 {m['식빵·하드빵 쿼리 수']:,} · 전체 {m['전체 쿼리 수']:,}개"}


# 일부러 넣는 버그. 형식:
#   what       무슨 버그인가(사람이 읽는 한 줄)
#   caught_by  이 버그를 잡아야 할 검증 기준 번호
#   edits      [{files: 앱 폴더 기준 경로 패턴, find: 찾을 글, replace: 바꿀 글}] — 앱의 임시 복사본에만 적용한다
#   when       "before" = 고치기 전 코드에서만, "after" = 고친 뒤 코드에서만, 없으면 전후 모두
#   kind/tests 재현 테스트로 잡는 버그면 kind="재현"과 돌릴 테스트를 적는다(기본은 회귀 테스트)
MUTATIONS = {
    "show-inactive": {
        "what": "판매 중지 상품도 목록에 보인다",
        "caught_by": "R1",
        "edits": [{"files": "catalog/views.py", "find": "is_active=True", "replace": "is_active__in=[True, False]"}],
    },
    "closed-store-stock": {
        "what": "휴업 매장 재고까지 더한다",
        "caught_by": "R4",
        "edits": [{"files": "catalog/models.py", "find": "store__is_open=True", "replace": "store__is_open__in=[True, False]"}],
    },
    "python-round": {
        "what": "별점을 Python round 방식(짝수 쪽 맞춤)으로 반올림한다 (4.25 -> 4.2)",
        "caught_by": "R5",
        "edits": [{"files": "catalog/models.py", "find": "ROUND_HALF_UP", "replace": "ROUND_HALF_EVEN"}],
    },
    "inflated-aggregate": {
        "what": "재고와 리뷰를 한 쿼리에서 JOIN해 재고 합계가 리뷰 수만큼 부풀려진다",
        "caught_by": "R4",
        "when": "before",
        "edits": [
            {
                "files": "catalog/models.py",
                "find": 'total = self.stocks.filter(store__is_open=True).aggregate(total=Sum("quantity"))["total"]',
                "replace": (
                    "total = Product.objects.filter(pk=self.pk).aggregate("
                    'total=Sum("stocks__quantity", filter=models.Q(stocks__store__is_open=True)), n=Count("reviews"))["total"]'
                ),
            }
        ],
    },
    "page-cache": {
        "what": "상품 목록 화면을 60초 동안 캐시한다(재고가 바뀌어도 예전 화면)",
        "caught_by": "R7",
        "edits": [
            {
                "files": "catalog/views.py",
                "find": "from django.shortcuts import get_object_or_404, render",
                "replace": "from django.shortcuts import get_object_or_404, render\nfrom django.views.decorators.cache import cache_page",
            },
            {"files": "catalog/views.py", "find": "def product_list(request):", "replace": "@cache_page(60)\ndef product_list(request):"},
        ],
    },
    "ingredients-unsorted": {
        "what": "재료를 가나다순이 아니라 넣은 순서대로 보인다 — 쿼리를 줄이려고 재료를 한꺼번에 미리 읽어 오다가 정렬을 빠뜨린 실수",
        "caught_by": "R3",
        "when": "before",
        "edits": [{"files": "catalog/models.py", "find": 'self.ingredients.order_by("name")', "replace": 'self.ingredients.order_by("id")'}],
    },
    "ingredients-limit-boundary": {
        "what": "재료가 딱 3개여도 「외 0개」를 붙인다(조건이 한 칸 어긋남: 「3개 이하」를 「3개 미만」으로)",
        "caught_by": "R3",
        "edits": [{"files": "catalog/models.py", "find": "if len(names) <= 3:", "replace": "if len(names) < 3:"}],
    },
    "extra-query-per-row": {
        "what": "목록 한 줄마다 리뷰 수를 세는 쿼리를 하나 더 실행한다 — N+1 쿼리(목록 1번 + 상품마다 추가 쿼리)",
        "caught_by": "G1",
        "kind": "재현",
        "when": "after",
        "tests": ["catalog.tests.test_1_problem"],
        "edits": [
            {
                "files": "templates/catalog/product_list.html",
                "find": '<tr data-product="{{ product.slug }}">',
                "replace": '<tr data-product="{{ product.slug }}" data-reviews="{{ product.reviews.count }}">',
            }
        ],
    },
}
