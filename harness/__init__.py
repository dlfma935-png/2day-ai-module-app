"""검증 도구 묶음 (강사 제공 — 고치지 않는다). 폴더 지도는 harness/README.md에 있다.

    check.py · measure.py · mutate.py   사람과 Claude가 실행하는 명령 셋
    core/                               명령이 함께 쓰는 부품(직접 실행하지 않는다)
    problems/                           문제마다 한 파일: 무엇을 재나 · 일부러 넣는 버그
    CONTRACT-N.md                       문제 N의 검증 기준(사람과 Claude가 채우는 기록 — 도구가 아니다)

이 파일에는 세 명령이 공통으로 쓰는 것만 둔다: 앱 폴더 위치, 출력 인코딩, 가상환경 확인.
"""

import importlib.util
import sys
from pathlib import Path

# 앱 폴더(manage.py가 있는 곳). 모든 도구가 경로를 이 값 기준으로 만든다.
APP = Path(__file__).resolve().parent.parent

# OS · 셸마다 다른 가상환경 Python 경로와 경로 구분 문자. 안내 문구와 하네스 점검이 같은 표를 쓴다.
VENV_PYTHON = {
    "Windows PowerShell": (r".\.venv\Scripts\python.exe", "\\"),
    "Windows Git Bash": (".venv/Scripts/python.exe", "/"),
    "macOS · Linux": (".venv/bin/python", "/"),
}


def utf8_stdout():
    """한글 출력이 깨져도 멈추지 않게 한다(Windows 콘솔의 cp949 대비). 줄 단위로 바로 내보낸다."""
    try:
        sys.stdout.reconfigure(errors="replace", line_buffering=True)
    except AttributeError:  # 표준 출력이 바꿔 끼워진 경우(테스트 러너 등)
        pass


def require_venv():
    """Django가 없는 Python(가상환경 밖)으로 실행했으면 OS별로 맞는 명령을 알려 주고 멈춘다.

    흔한 실수(전역 python으로 실행)를 Django의 긴 오류 대신 한눈에 읽히는 안내로 바꾸기 위한 것이다.
    """
    if importlib.util.find_spec("django") is not None:
        return
    script = Path(sys.argv[0]).name
    args = " ".join(sys.argv[1:])
    print(f"[중단] 이 Python에는 Django가 없습니다(가상환경 밖): {sys.executable}")
    print("  app 폴더에서 가상환경의 Python으로 다시 실행하세요.")
    for name, (python, sep) in VENV_PYTHON.items():
        print(f"  {name:20s} {python} harness{sep}{script} {args}".rstrip())
    sys.exit(2)
