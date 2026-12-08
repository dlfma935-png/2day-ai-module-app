"""화면 아래 디버그 바 (강사 제공, 참고용 - 측정값 아님).

DEBUG=True로 runserver를 켰을 때만 동작한다.
- HTML 화면 맨 아래에 '이 화면을 한 번 열 때 나간 쿼리 수 · 서버 처리 시간 · 이 화면을 만든 뷰 함수'를 붙인다.
- 주소에 ?sql=1 을 붙이면 쿼리를 패턴별로 묶어 반복 횟수 순으로 보여 준다(N+1 쿼리 찾기).
- 서버 콘솔(서버 창)에도 요청마다 [디버그] 한 줄을 출력한다: 방법 · 주소 · 뷰 함수 · 쿼리 수 · 서버 처리 시간.
  뷰 함수(예: catalog.views.product_list)는 화면에서 코드로 찾아 들어가는 첫 단서다.

테스트(DEBUG=False)와 측정 스크립트(BAKERY_DIAGNOSTICS=False)에서는 꺼진다.
디버그 바의 시간에는 디버그 바 자신의 부하가 섞여 있으므로 개선 전후 비교에는 쓰지 않는다.
"""

import html
import re
import sys
import time
from collections import Counter

from django.conf import settings
from django.db import connection

_IN_LIST = re.compile(r"IN \((?:%s, )*%s\)")


def enabled():
    flag = getattr(settings, "BAKERY_DIAGNOSTICS", None)
    return settings.DEBUG if flag is None else bool(flag)


def shape(sql):
    """값 자리(%s)는 이미 비어 있으므로 IN (...) 길이만 맞춰 같은 패턴끼리 묶는다."""
    return _IN_LIST.sub("IN (…)", " ".join(sql.split()))


def view_name(request):
    """이 요청을 처리한 뷰 함수의 이름(모듈.함수). 주소가 뷰에 연결되지 않았으면 '-'."""
    match = getattr(request, "resolver_match", None)
    func = getattr(match, "func", None)
    if func is None:
        return "-"
    return f"{func.__module__}.{getattr(func, '__name__', type(func).__name__)}"


class DiagnosticsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not enabled():
            return self.get_response(request)
        statements = []

        def record(execute, sql, params, many, context):
            statements.append(sql)
            return execute(sql, params, many, context)

        started = time.perf_counter()
        with connection.execute_wrapper(record):
            response = self.get_response(request)
        elapsed_ms = (time.perf_counter() - started) * 1000
        view = view_name(request)
        self._console(request, view, len(statements), elapsed_ms)
        content_type = response.get("Content-Type", "")
        if content_type.startswith("text/html") and not response.streaming and response.status_code == 200:
            show_sql = request.GET.get("sql") == "1"
            bar = self._bar(request, view, statements, elapsed_ms, show_sql)
            body = response.content.decode(response.charset or "utf-8")
            if "</body>" in body:
                body = body.replace("</body>", bar + "</body>", 1)
                response.content = body.encode(response.charset or "utf-8")
                if response.has_header("Content-Length"):
                    response["Content-Length"] = str(len(response.content))
        return response

    @staticmethod
    def _console(request, view, count, elapsed_ms):
        line = f"[디버그] {request.method} {request.get_full_path()}  뷰 {view}  쿼리 {count:,}개  서버 처리 시간 {elapsed_ms:,.0f}ms"
        try:
            print(line, flush=True)
        except UnicodeEncodeError:
            sys.stdout.buffer.write((line + "\n").encode("utf-8", "replace"))
            sys.stdout.flush()

    @staticmethod
    def _bar(request, view, statements, elapsed_ms, show_sql):
        params = request.GET.copy()
        if show_sql:
            params.pop("sql", None)
            toggle_label = "쿼리 패턴 닫기"
        else:
            params["sql"] = "1"
            toggle_label = "쿼리 패턴별로 보기"
        query = params.urlencode()
        toggle = f"{request.path}?{query}" if query else request.path
        panel = ""
        if show_sql:
            groups = Counter(shape(s) for s in statements).most_common()
            rows = "".join(
                f"<tr><td class='n'>{n:,}개</td><td><code>{html.escape(sql[:220])}{'…' if len(sql) > 220 else ''}</code></td></tr>"
                for sql, n in groups[:12]
            )
            more = f"<p>그 밖의 패턴 {len(groups) - 12}가지</p>" if len(groups) > 12 else ""
            panel = (
                f"<div class='diag-panel'><p>이 요청의 쿼리 {len(statements):,}개 = 서로 다른 패턴 {len(groups)}가지. "
                f"같은 패턴이 목록의 행 수만큼 반복되면 N+1 쿼리(목록 1번 + 행마다 추가 쿼리)다.</p>"
                f"<table>{rows}</table>{more}</div>"
            )
        return (
            "<div id='diag' class='diag' data-queries='%d' data-ms='%.0f'>%s"
            "<div class='diag-line'><b>디버그 바(참고용 · 측정값 아님)</b>"
            "<span>쿼리 <strong id='diag-queries'>%s개</strong></span>"
            "<span>서버 처리 시간 <strong id='diag-ms'>%sms</strong></span>"
            "<span>뷰 <code id='diag-view'>%s</code></span>"
            "<a href='%s'>%s</a></div></div>"
        ) % (len(statements), elapsed_ms, panel, f"{len(statements):,}", f"{elapsed_ms:,.0f}", html.escape(view),
             html.escape(toggle), toggle_label)
