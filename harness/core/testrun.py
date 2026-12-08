"""테스트 실행 — Django 테스트를 하위 프로세스로 돌리고, 결과를 검증 기준의 번호로 묶는다.

이름 규칙이 곧 연결 고리다. 체크리스트의 기능 한 줄이 검사 출력의 한 줄이 되기까지:

    기능 체크리스트(notes/keep-N.md)  →  검증 기준 표의 한 줄(번호 R4)  →  test_r4_… 테스트  →  출력에서 그 기능의 한 줄

    <앱>/tests/test_<문제 번호>_features.py   회귀 테스트(지킬 기능: 고치기 전후 모두 통과)
    <앱>/tests/test_<문제 번호>_problem.py    재현 테스트(문제: 고치기 전에는 실패가 정상)
    test_r4_…  →  R4                        테스트 이름의 첫 토막이 검증 기준의 번호

하위 프로세스로 돌리는 이유: 테스트가 불러오기 오류로 깨져도 검사 도구는 살아서 그 사실을 보고해야 한다.
"""

import re
import subprocess
import sys

from harness import APP

APPS = ["catalog", "reservations"]
COMMON_TESTS = ["catalog.tests.test_smoke"]  # 화면이 열리는지만 보는 기존 테스트
TEST_ID = re.compile(r"test_([a-z]+\d*)_")
RESULT_LINE = re.compile(r"^(test_\w+) \(([\w.]+)\)")
FAILED_IMPORT = "unittest.loader._FailedTest"  # 파일을 불러오지 못하면 unittest가 이 가짜 테스트로 보고한다


def find_tests(problem):
    """{"features": [(테스트 라벨, 파일 경로)], "problem": […], "other": […]} — 이름 규칙에 맞는 파일만."""
    found = {"features": [], "problem": [], "other": []}
    prefix = f"test_{problem}_"
    for app in APPS:
        for file in sorted((APP / app / "tests").glob(f"{prefix}*.py")):
            kind = file.stem[len(prefix):]
            found[kind if kind in ("features", "problem") else "other"].append((f"{app}.tests.{file.stem}", file))
    return found


def test_id(name):
    """test_rp3_lead_time → "RP3". 번호로 시작하지 않으면 None."""
    match = TEST_ID.match(name)
    return match.group(1).upper() if match else None


def short_message(text):
    """실패 한 줄을 화면용으로 줄인다: 테스트가 붙인 설명(' : ' 뒤)이 있으면 그것만, 긴 목록 표기는 뗀다."""
    text = re.sub(r"^\w*(Error|Exception):\s*", "", text.strip())
    if " : " in text:
        text = text.split(" : ", 1)[1]
    text = text.split(" — [", 1)[0].split(": [", 1)[0]
    return text[:90]


def run_tests(labels):
    """테스트를 실행해 결과를 돌려준다.

    tests:  [(테스트 이름, 통과 여부, 실패 메시지)]
    broken: [(파일 모듈 이름, 오류 한 줄)] — 불러오지 못한 테스트 파일
    """
    r = subprocess.run(
        [sys.executable, "manage.py", "test", *labels, "--noinput", "-v", "2"],
        cwd=APP, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    lines = ((r.stdout or "") + "\n" + (r.stderr or "")).splitlines()

    # 1) 실행된 테스트 이름을 순서대로 모은다(-v 2 출력의 "test_x (모듈.클래스.test_x) ... ok")
    names, broken = [], {}
    for line in lines:
        match = RESULT_LINE.match(line)
        if not match:
            continue
        if match.group(2).startswith(FAILED_IMPORT):
            broken.setdefault(match.group(1), "")
        elif match.group(1) not in names:
            names.append(match.group(1))

    # 2) 실패 블록(FAIL: / ERROR:)에서 테스트마다 사람이 읽을 한 줄을 뽑는다
    failed = {}
    for i, line in enumerate(lines):
        match = re.match(r"(FAIL|ERROR): (test_\w+) \(([\w.]+)\)", line)
        if not match:
            continue
        block = []
        for following in lines[i + 2:i + 60]:
            if following.startswith(("=====", "-----")):
                break
            block.append(following)
        if match.group(3).startswith(FAILED_IMPORT):
            broken[match.group(2)] = next((x.strip() for x in reversed(block) if x.strip()), "")
            continue
        message = next((x for x in block if re.match(r"\w*(Error|Exception)\b", x.strip())), match.group(1))
        failed.setdefault(match.group(2), short_message(message))

    tests = [(name, name not in failed, failed.get(name, "")) for name in names]
    ran = next((int(m.group(1)) for line in lines if (m := re.match(r"Ran (\d+) tests?", line))), 0)
    return {"tests": tests, "broken": list(broken.items()), "ran": ran, "ok": r.returncode == 0}


def module_file(name):
    """test_2_features → catalog/tests/test_2_features.py (앱 폴더 기준 경로)."""
    for app in APPS:
        if (APP / app / "tests" / f"{name}.py").exists():
            return f"{app}/tests/{name}.py"
    return name


def tests_by_id(*results):
    """{검증 기준 번호: [그 번호로 시작하는 테스트 이름]} — 어느 기능에 테스트가 있는지 볼 때 쓴다."""
    found = {}
    for result in results:
        for name, _, _ in (result or {"tests": []})["tests"]:
            found.setdefault(test_id(name), []).append(name)
    return found


def passed_count(items, result):
    """검증 기준의 번호 가운데, 그 번호의 테스트가 하나 이상 있고 모두 통과한 번호의 수."""
    by_id = {}
    for name, ok, _ in result["tests"]:
        key = test_id(name)
        if key in items:
            by_id.setdefault(key, []).append(ok)
    return sum(1 for key in items if by_id.get(key) and all(by_id[key]))


def print_section(title, items, result, tails=None, below=False, touched=()):
    """[제목] N개 중 K개 통과 + 기능마다 한 줄을 출력하고 (통과 수, 전체 수)를 돌려준다.

    한 줄의 꼴:  통과  ★ 주요 재료는 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3 · 테스트 2개)
        기능 이름   검증 기준 표의 그 줄(사람이 읽는 것)
        (R3 · …)    그 기능을 확인하는 테스트의 번호와 개수(test_r3_… 로 시작하는 테스트)
        ★           이번 수정의 영향을 받는 기능(touched: 검증 기준 「영향 범위」 표에 번호가 적힌 기능)

    tails: {번호: 줄 끝에 붙일 측정값} — 재현 테스트 줄에 「지금 숫자」를 함께 보일 때.
    below: 실패 메시지를 다음 줄에 들여 써서 보인다(회귀 테스트는 메시지가 길다).
    검증 기준에 없는 번호의 테스트는 세지 않고 [주의] 줄로 알린다 — 오타 난 테스트가 조용히 빠지지 않게.
    """
    grouped, unknown = {}, []
    for name, ok, message in result["tests"]:
        key = test_id(name)
        if key in items:
            grouped.setdefault(key, []).append((name, ok, message))
        else:
            unknown.append((key, name))

    marked = [key for key in items if key in touched]
    passed, passed_marked, out = 0, 0, []
    for key, text in items.items():
        tests = grouped.get(key, [])
        ok = bool(tests) and all(t[1] for t in tests)
        passed += ok
        passed_marked += ok and key in touched
        state = "통과" if ok else ("없음" if not tests else "실패")
        mark = ("★ " if key in touched else "  ") if marked else ""
        line = f"  {state}  {mark}{text} ({key} · 테스트 {len(tests)}개)"
        message = "" if ok or not tests else next(t[2] for t in tests if not t[1])
        if not tests:
            message = "이 기능을 확인하는 테스트가 없다"
        if tails and tails.get(key):
            out.append(f"{line} — {tails[key]}")
        elif message and below:
            out += [line, f"        {message}"]
        else:
            out.append(f"{line} — {message}" if message else line)

    print(f"[{title}] {len(items)}개 중 {passed}개 통과")
    for name, error in result["broken"]:
        print(f"  파일을 불러오지 못함: {module_file(name)} — {error[:90]}")
    print("\n".join(out))
    if marked:
        print(f"  ★ = 이번 수정의 영향을 받는 기능(검증 기준 「영향 범위」 표) — {len(marked)}개 중 {passed_marked}개 통과")
    for key, name in unknown:
        numbered = key and re.fullmatch(r"[A-Z]{1,4}\d+", key)
        why = f"검증 기준에 없는 번호 {key}" if numbered else "이름이 번호(test_r4_… 처럼)로 시작하지 않음"
        print(f"  [주의] {name}: {why} — 세지 않았다")
    return passed, len(items)
