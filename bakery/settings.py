"""오늘의 빵 - 실습용 Django 설정.

실습 PC 한 대에서만 쓰는 개발 설정이다. 운영 배포용이 아니다.
- DB: 이 폴더의 db.sqlite3 (테스트는 Django가 만드는 별도 테스트 DB를 쓰므로 db.sqlite3를 건드리지 않는다)
- DEBUG=True일 때만 화면 아래 디버그 바가 켜진다(bakery/diagnostics.py). 테스트 실행 중에는 DEBUG=False라 꺼진다.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "practice-only-not-a-secret"  # 실습용 고정값. 운영에 쓰지 않는다.
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "catalog",
    "reservations",
]

MIDDLEWARE = [
    "bakery.diagnostics.DiagnosticsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]

# 세션(회원 등급·장바구니)은 서명한 쿠키에 담는다. 실습 앱이라 로그인과 세션 표를 쓰지 않는다.
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"

ROOT_URLCONF = "bakery.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "catalog.context_processors.member",
            ],
        },
    },
]

WSGI_APPLICATION = "bakery.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "ko-kr"
TIME_ZONE = "Asia/Seoul"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# 디버그 바(참고용). None이면 DEBUG를 따른다. 측정 스크립트는 False로 꺼서 디버그 바의 부하가 시간에 섞이지 않게 한다.
BAKERY_DIAGNOSTICS = None

# 회원 등급별 할인율(%). 운영팀이 정하는 값이다(업무 규칙 docs/rules-2.md).
MEMBER_DISCOUNT_RATES = {"basic": 0, "gold": 10}

# 픽업 예약 규칙의 숫자(업무 규칙 docs/rules-3.md RP2~RP6)
RESERVATION_LEAD_HOURS = 2  # RP3: 지금부터 2시간 뒤부터
RESERVATION_MAX_DAYS = 7  # RP4: 오늘부터 7일 이내
RESERVATION_MAX_QUANTITY = 10  # RP5: 1회 10개 이하
RESERVATION_LAST_PICKUP_MINUTES = 30  # RP2: 마감 30분 전까지
RESERVATION_DEFAULT_DAILY_LIMIT = 20  # RP6: 한도 행이 없을 때 매장·상품별 하루 한도
