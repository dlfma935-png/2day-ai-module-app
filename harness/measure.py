"""[명령 2] 측정 — 고치기 전후에 같은 방법으로 숫자를 재어 저장한다.

    .\\.venv\\Scripts\\python.exe harness\\measure.py 1 --label before

보통은 check.py N --label before|after 가 이 명령을 부른다. 측정만 다시 하고 싶을 때 직접 쓴다.

무엇을 재는지는 문제마다 다르고, 그 정의는 problems/pN_*.py의 measure()에 있다.
    문제 1  목록을 한 번 열 때의 쿼리 수 · 시간 · 표 해시
    문제 2  화면마다의 회원가, 할인율을 바꿨을 때 따라오는 화면 수
    문제 3  요청의 경우가 업무 규칙대로 판단되는 수
결과는 harness/results/<문제 번호>/measure-<이름>.json 에 측정 조건과 함께 남는다(core/results.py).
"""

import argparse
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

from harness import require_venv, utf8_stdout  # noqa: E402
from harness import problems as problem_defs  # noqa: E402
from harness.core import results  # noqa: E402

utf8_stdout()


def main():
    parser = argparse.ArgumentParser(description="문제별 측정")
    parser.add_argument("problem", type=int, choices=problem_defs.NUMBERS)
    parser.add_argument("--label", required=True, help="저장 이름(예: before, after)")
    args = parser.parse_args()
    require_venv()
    results.setup_django()

    problem = problem_defs.get(args.problem)
    metrics, raw, conditions = problem.measure()
    # 도구 파일의 해시를 함께 남긴다 — 전후 측정 사이에 재는 방법이 바뀌지 않았다는 근거가 된다
    results.save(args.problem, args.label, metrics, raw, conditions, tools=[__file__, problem.__file__])
    return 0


if __name__ == "__main__":
    sys.exit(main())
