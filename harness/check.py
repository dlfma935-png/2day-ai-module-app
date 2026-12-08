"""[명령 1] 검사 — 테스트를 돌려 검증 기준의 번호마다 한 줄로 보여 준다.

    .\\.venv\\Scripts\\python.exe harness\\check.py 1                 # 문제 1의 회귀 테스트 + 재현 테스트
    .\\.venv\\Scripts\\python.exe harness\\check.py 1 --label before  # + 측정(고치기 전 숫자를 저장)
    .\\.venv\\Scripts\\python.exe harness\\check.py 1 --label after   # + 측정 + before와 비교 + [범위] 확인
    .\\.venv\\Scripts\\python.exe harness\\check.py all               # 완료 확인: 공통 테스트 + 문제마다 한 줄
    .\\.venv\\Scripts\\python.exe harness\\check.py harness           # 하네스 점검: 권한 · 계획 폴더 · 스킬

이 파일은 「무엇을 어떤 순서로 부르나」만 정한다. 실제 일은 부품이 한다.

    core/testrun.py         테스트 실행, 번호별 결과 출력
    core/contract.py        검증 기준(CONTRACT-N.md)에서 번호 · 문구 · 영향 범위 읽기
    core/results.py         측정 결과 저장 · 전후 비교
    core/scope.py           [범위] — 승인한 파일만 바뀌었나
    core/harness_check.py   하네스 점검
    problems/pN_*.py        문제마다 무엇을 재나

종료 코드: 0 = 지킬 기능이 모두 통과하고(측정 · 범위를 했다면 그것도) 문제없음, 1 = 그 밖.
재현 테스트의 실패는 종료 코드에 넣지 않는다 — 고치기 전에는 실패하는 것이 정상이기 때문이다.
"""

import argparse
import io
import json
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

from harness import require_venv, utf8_stdout  # noqa: E402
from harness import problems as problem_defs  # noqa: E402
from harness.core import contract, harness_check, results, scope, testrun  # noqa: E402

utf8_stdout()


def measure_and_tails(problem, label):
    """measure.py를 하위 프로세스로 돌려 저장하고, 재현 테스트 줄 끝에 붙일 측정값을 돌려준다.

    돌려주는 값: (측정 출력 글, {번호: 측정값 글} 또는 None, 종료 코드)
    하위 프로세스로 돌리는 이유: 측정은 Django를 띄우는데, 검사 도구 자신은 Django 없이도 떠야 한다.
    """
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        print(f"[측정] 문제 {problem}: harness\\measure.py {problem} --label {label}")
        r = subprocess.run([sys.executable, str(APP / "harness" / "measure.py"), str(problem), "--label", label],
                           cwd=APP, capture_output=True, text=True, encoding="utf-8", errors="replace")
        print((r.stdout or "").rstrip())
        if r.returncode != 0:
            print((r.stderr or "").rstrip()[-1500:])
    text = buffer.getvalue().rstrip()
    if r.returncode != 0:
        return text, None, r.returncode
    saved = json.loads(results.result_path(problem, label).read_text(encoding="utf-8"))
    return text, problem_defs.get(problem).row_tails(saved["metrics"]), 0


def explain_missing_before(problem, base):
    """after를 쟀는데 before 기록이 없을 때: 고치기 전 코드로 돌아가 before를 재는 순서를 알려 준다."""
    tag = base or f"baseline-{problem}"
    path_b_hint = (f"경로 B(설치한 오픈 소스 스킬로 푸는 길)면 이 명령에 --base oss-{problem} 옵션을 붙여 다시 실행합니다. 경로 A면 "
                   if not base and problem != 1 else "")
    print(f"[비교 없음] harness\\results\\{problem}\\measure-before.json 이 없어 비교하지 않았습니다. "
          f"{path_b_hint}고치기 전 코드(태그 {tag})에서 먼저 측정해야 비교합니다. 고친 코드를 커밋한 뒤 명령 창에서 차례로 실행합니다"
          f"(커밋하지 않은 변경은 git switch를 따라가서 고친 코드를 재게 됩니다).\n"
          f"  1) git switch --detach {tag}\n"
          f"  2) .\\.venv\\Scripts\\python.exe harness\\check.py {problem} --label before\n"
          f"  3) git switch main\n"
          f"  4) 이 명령을 다시 실행합니다")


def print_impact(problem, names, tested=None):
    """[영향 범위] 한 줄: 바꿀 코드가 몇 곳이고, 영향을 받는 기능이 몇 개이며, 그중 테스트가 없는 기능이 무엇인가.

    검증 기준 「영향 범위」 표를 읽는다. 2단계(원인 분석)가 끝나 표가 채워진 뒤부터 나온다.
    tested: {번호: [테스트 이름]} — 테스트를 돌린 뒤에만 준다(없으면 테스트 여부는 말하지 않는다).
    """
    rows = contract.impact_rows(problem)
    if not rows:
        return
    touched = [key for key in names if key in contract.touched_ids(problem)]  # 표에 적힌 순서(지킬 기능 → 재현)
    line = f"[영향 범위] 바꿀 코드 {len(rows)}곳 → 영향을 받는 기능 {len(touched)}개"
    if tested is not None:
        missing = [key for key in touched if not tested.get(key)]
        line += f" · 그중 테스트가 없는 기능 {len(missing)}개"
        if missing:
            line += ": " + " · ".join(f"「{names[key]}」" for key in missing) + " → 체크리스트와 테스트에 더한다"
    print(line)


def check_problem(problem, label=None, base=None):
    """문제 하나: 회귀 → 재현 → (그 밖의 테스트) → (측정 · 비교 · 범위) 순서로 출력한다."""
    found = testrun.find_tests(problem)
    make_tests = "3단계(기능 중심 테스트)에서 테스트 스킬로 만든다"
    features, reproductions = contract.items(problem)
    names = {**features, **reproductions}
    if not found["features"] and not found["problem"]:
        print_impact(problem, names)  # 테스트를 만들기 전에도, 분석이 알려 준 영향 범위는 보여 준다
        print(f"[문제 {problem}] 테스트 파일 없음 — {make_tests}")
        return 1
    touched = contract.touched_ids(problem)  # 이번 수정의 영향을 받는 기능(★) — 「영향 범위」 표를 채운 뒤부터 보인다

    # 1) 테스트를 먼저 모두 돌린다(측정 출력이 테스트 결과 사이에 끼지 않게, 출력은 아래에서 순서대로 한다)
    ran = {kind: testrun.run_tests([label_ for label_, _ in found[kind]]) if found[kind] else None
           for kind in ("features", "problem", "other")}
    measure_text, tails, measured = None, None, 0
    if label:
        measure_text, tails, measured = measure_and_tails(problem, label)

    # 2) 영향 범위 요약 → 회귀 테스트: 지킬 기능이 모두 살아 있는가
    print_impact(problem, names, testrun.tests_by_id(ran["features"], ran["problem"]))
    if ran["features"]:
        passed, total = testrun.print_section("회귀 테스트", features, ran["features"], below=True, touched=touched)
    else:
        print(f"[회귀 테스트] 테스트 파일 없음: test_{problem}_features.py — {make_tests}")
        passed, total = 0, len(features)

    # 3) 재현 테스트: 이번 문제가 아직 있는가(고치기 전 실패 · 고친 뒤 통과). 측정했으면 줄 끝에 지금 숫자를 붙인다
    if ran["problem"]:
        testrun.print_section("재현 테스트", reproductions, ran["problem"], tails=tails)
    else:
        print(f"[재현 테스트] 테스트 파일 없음: test_{problem}_problem.py — {make_tests}")

    # 4) 이름 규칙의 두 파일 말고 test_N_*.py가 더 있으면 한 줄로 요약한다
    other_ok = True
    if ran["other"]:
        other = ran["other"]
        files = ", ".join(file.name for _, file in found["other"])
        other_ok = other["ok"] and not other["broken"]
        print(f"[그 밖의 테스트] {files} — {len(other['tests'])}개 중 {sum(ok for _, ok, _ in other['tests'])}개 통과")
        for name, error in other["broken"]:
            print(f"  파일을 불러오지 못함: {testrun.module_file(name)} — {error[:90]}")
        for name, ok, message in other["tests"]:
            if not ok:
                print(f"  실패  {name} — {message}")

    # 5) 측정 → before와 비교 → [범위]
    if measure_text:
        print(measure_text)
    scope_ok = True
    if label and label != "before":
        if measured == 0:
            if results.result_path(problem, "before").exists():
                print(f"[비교] 문제 {problem}: before -> {label}")
                results.compare(problem, "before", label)
                results.compare_screens(problem, "before", label)
            else:
                explain_missing_before(problem, base)
        scope_ok = scope.check(problem, base)

    features_ok = ran["features"] is not None and not ran["features"]["broken"] and passed == total
    return 0 if features_ok and other_ok and measured == 0 and scope_ok else 1


def check_all():
    """완료 확인: 공통 테스트(화면이 열리나) + 문제마다 한 줄. 문제를 하나 고친 뒤 다른 문제가 깨지지 않았는지 본다."""
    common = testrun.run_tests(testrun.COMMON_TESTS)
    common_ok = common["ok"] and common["ran"] > 0 and not common["broken"]
    print(f"[완료 확인] 공통 테스트 {'통과' if common_ok else '실패'}")
    exit_code = 0 if common_ok else 1

    for problem in problem_defs.NUMBERS:  # 문제마다 따로 돌린다(같은 번호 G1 · C1이 여러 문제에 있다)
        found = testrun.find_tests(problem)
        if not found["features"] and not found["problem"]:
            print(f"  문제 {problem}  테스트 없음 — 3단계(기능 중심 테스트)에서 테스트 스킬로 만든다")
            continue
        features, reproductions = contract.items(problem)
        parts = []
        for kind, items, title in (("features", features, "회귀"), ("problem", reproductions, "재현")):
            if not found[kind]:
                parts.append(f"{title} 파일 없음")
                if kind == "features":
                    exit_code = 1
                continue
            result = testrun.run_tests([label for label, _ in found[kind]])
            passed = testrun.passed_count(items, result)
            broken = " (불러오지 못한 파일 있음)" if result["broken"] else ""
            parts.append(f"{title} {len(items)}개 중 {passed}개{broken}")
            if kind == "features" and (passed != len(items) or result["broken"]):
                exit_code = 1
        if found["other"]:
            result = testrun.run_tests([label for label, _ in found["other"]])
            parts.append(f"그 밖 {len(result['tests'])}개 중 {sum(ok for _, ok, _ in result['tests'])}개")
            if not result["ok"] or result["broken"]:
                exit_code = 1
        print(f"  문제 {problem}  " + " · ".join(parts))
    return exit_code


def main():
    parser = argparse.ArgumentParser(description="검사: 문제마다 회귀 테스트 · 재현 테스트와 측정, all은 완료 확인, harness는 하네스 점검")
    parser.add_argument("target", choices=[*map(str, problem_defs.NUMBERS), "all", "harness"],
                        help="문제 번호(1 · 2 · 3), all(완료 확인) 또는 harness(하네스 점검)")
    parser.add_argument("--label", help="측정 이름(before · after). 주면 측정하고, before가 아니면 같은 문제의 before와 비교한다")
    parser.add_argument("--base", help="[범위]가 비교할 베이스라인 태그(기본 baseline-N). 경로 B는 oss-N")
    args = parser.parse_args()

    if args.target == "harness":  # 파일만 읽으므로 Django(가상환경)가 없어도 된다
        if args.label:
            parser.error("harness에는 --label을 쓰지 않는다")
        return harness_check.run()
    require_venv()
    if args.target == "all":
        if args.label:
            parser.error("all에는 --label을 쓰지 않는다")
        return check_all()
    if args.base and not args.label:
        parser.error("--base는 --label after와 함께 쓴다")
    return check_problem(int(args.target), args.label, args.base)


if __name__ == "__main__":
    sys.exit(main())
