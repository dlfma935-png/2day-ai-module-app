"""[명령 3] 뮤테이션 — 일부러 넣은 버그를 내 테스트가 잡는지 확인한다.

    .\\.venv\\Scripts\\python.exe harness\\mutate.py --list
    .\\.venv\\Scripts\\python.exe harness\\mutate.py 1                  # 문제 1의 뮤테이션을 모두 하나씩
    .\\.venv\\Scripts\\python.exe harness\\mutate.py <뮤테이션 이름>
    .\\.venv\\Scripts\\python.exe harness\\mutate.py <뮤테이션 이름> --tests catalog.tests.test_1_features

테스트가 「통과한다」는 것만으로는 그 테스트가 쓸모 있는지 알 수 없다. 그래서 거꾸로 확인한다:
앱의 임시 복사본에 작은 버그(뮤테이션)를 하나 넣고 내 테스트를 돌려, 테스트가 실패해야 정상이다.

    테스트가 실패한다      → 잡았다: 내 테스트가 그 버그를 막는다
    테스트가 통과한다      → 놓쳤다: 그 기능의 테스트 데이터나 기대값을 보강한다
    테스트가 돌지 않았다   → 판단할 수 없음: 테스트 파일 이름 · 불러오기 오류부터 고친다

원본 코드와 db.sqlite3는 건드리지 않는다. 복사본은 끝나면 지운다.
버그 목록은 문제마다 problems/pN_*.py의 MUTATIONS에 있다. 버그는 「시작 코드」의 글자를 찾아 바꾸는 방식이라,
고친 뒤 그 줄이 달라졌으면 「적용할 수 없음」으로 나오고 세지 않는다.
"""

import argparse
import fnmatch
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))

from harness import require_venv, utf8_stdout  # noqa: E402
from harness import problems as problem_defs  # noqa: E402
from harness.core import contract  # noqa: E402

utf8_stdout()

# 복사본에 넣지 않는 것: 가상환경 · git 기록 · 캐시 · 측정 기록 · 화면용 DB(테스트는 별도 테스트 DB를 만든다)
SKIP_DIRS = {".venv", ".git", "__pycache__", "results", "node_modules"}
SKIP_FILES = {"db.sqlite3", "db.sqlite3-journal"}
# 시작 상태를 가리키는 태그. 「고치기 전에만 / 고친 뒤에만」 뮤테이션을 고를 때 이 태그와 비교한다.
START_REFS = ["start", "mod-start"]
WHEN_LABEL = {"before": "고치기 전에만", "after": "고친 뒤에만"}


def copy_app(dest):
    def ignore(directory, names):
        return [n for n in names if n in SKIP_DIRS or n in SKIP_FILES]

    shutil.copytree(APP, dest, ignore=ignore)


def apply(root, mutation):
    """복사본(root)에 뮤테이션을 적용하고 바꾼 파일 목록을 돌려준다. 찾을 글이 없으면 ValueError."""
    changed = []
    for step in mutation["edits"]:
        files = [p for p in root.rglob("*") if p.is_file() and fnmatch.fnmatch(p.relative_to(root).as_posix(), step["files"])]
        # 테스트와 마이그레이션에는 버그를 넣지 않는다(테스트를 속이는 것이 된다)
        files = [p for p in files if not any(part in ("tests", "migrations") for part in p.relative_to(root).parts)]
        replace_all = step.get("all", True)
        hit = False
        for file in sorted(files):
            text = file.read_text(encoding="utf-8")
            if step.get("regex"):
                new, count = re.subn(step["find"], step["replace"], text, count=0 if replace_all else 1)
            else:
                count = text.count(step["find"])
                new = text.replace(step["find"], step["replace"]) if replace_all else text.replace(step["find"], step["replace"], 1)
            if count:
                file.write_text(new, encoding="utf-8")
                changed.append(f"{file.relative_to(root).as_posix()} ({count}곳)")
                hit = True
                if not replace_all:
                    break
        if not hit and not step.get("optional"):
            raise ValueError(f"'{step['files']}'에서 바꿀 부분을 찾지 못함: {step['find'][:60]!r}")
    return changed


def problem_code_changed(problem):
    """그 문제의 앱 파일이 시작 태그와 다른가(= 이미 고쳤는가). 시작 태그가 없어 판단할 수 없으면 None."""
    paths = problem_defs.get(problem).APP_CODE
    for ref in START_REFS:
        exists = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd=APP, capture_output=True)
        if exists.returncode != 0:
            continue
        if subprocess.run(["git", "diff", "--quiet", ref, "--", *paths], cwd=APP, capture_output=True).returncode != 0:
            return True
        # 아직 커밋하지 않은 새 파일(예: 새로 만든 모듈)은 git diff에 나오지 않는다
        new = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--", *paths], cwd=APP,
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        return bool(new.stdout.strip())
    return None


def run_tests(root, labels):
    started = time.perf_counter()
    r = subprocess.run([sys.executable, "manage.py", "test", *labels, "--noinput"], cwd=root,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r, (r.stdout or "") + (r.stderr or ""), time.perf_counter() - started


def not_run_reason(out):
    """테스트가 실제로 돌지 않았으면 그 이유, 돌았으면 None. 돌지 않은 테스트의 '실패'를 '잡았다'로 세면 안 된다."""
    failed_import = re.findall(r"ERROR: (\w+) \(unittest\.loader\._FailedTest", out)
    if failed_import:
        return f"테스트 파일을 불러오지 못함: {', '.join(dict.fromkeys(failed_import))}"
    ran = re.search(r"^Ran (\d+) tests?", out, flags=re.M)
    if not ran or int(ran.group(1)) == 0:
        return "실행된 테스트가 0개"
    return None


def failed_tests(out):
    """실패한 테스트 이름(앞에서부터, 겹치지 않게): 'FAIL: test_r4_x (…)' → test_r4_x"""
    return list(dict.fromkeys(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", out, flags=re.M)))


def short(line):
    """'FAIL: test_r4_x (catalog.tests.test_1_features.T.test_r4_x)' → 'FAIL: test_r4_x'"""
    return re.sub(r" \((?:[\w]+\.)+test_\w+\)", "", line, count=1)


def object_particle(problem):
    """문제 번호 뒤 조사: 1(일) · 3(삼)은 「을」, 2(이)는 「를」."""
    return "를" if int(problem) == 2 else "을"


def feature_name(problem, mutation):
    """뮤테이션이 깨뜨리는 기능을 사람이 읽는 이름으로: 「재고는 영업 중인 매장만 더한다 · R4」."""
    features, reproductions = contract.items(problem)
    key = mutation["caught_by"]
    text = {**features, **reproductions}.get(key)
    return f"{text} · {key}" if text else key


def labels_for(problem, mutation, override=None):
    return override or mutation.get("tests") or problem_defs.get(problem).DEFAULT_TESTS


def run_one(name, problem, mutation, labels, keep=False, quiet=False):
    """뮤테이션 하나를 임시 복사본에 넣고 테스트를 돈다.

    돌려주는 값: (「잡았다」 · 「놓쳤다」 · 「판단할 수 없음」 · 「적용할 수 없음」, 설명, 걸린 초)
    """
    tmp = Path(tempfile.mkdtemp(prefix="mutant-"))
    root = tmp / "app"
    try:
        copy_app(root)
        try:
            changed = apply(root, mutation)
        except ValueError as exc:
            if not quiet:
                print(f"[적용할 수 없음] {exc}")
                print(f"  뮤테이션은 시작 코드 기준입니다. 문제 {problem}{object_particle(problem)} 고치기 전 코드(baseline-{problem} 태그 상태)에서 실행하세요.")
            return "적용할 수 없음", "이 코드에는 바꿀 줄이 없다", 0.0
        if not quiet:
            print(f"[뮤테이션] {name}: {mutation['what']}")
            for item in changed:
                print(f"  바꾼 곳(임시 복사본): {item}")
            print(f"[실행] manage.py test {' '.join(labels)}  (임시 복사본에서)")
        r, out, seconds = run_tests(root, labels)
        if not quiet:
            summary = [short(line) for line in out.splitlines() if line.startswith(("FAIL:", "ERROR:", "Ran ", "FAILED", "OK"))]
            for line in summary[:12]:
                print("  " + line)
        reason = not_run_reason(out)
        if reason:
            return "판단할 수 없음", f"테스트가 돌지 않았다({reason})", seconds
        if r.returncode != 0:
            tests = failed_tests(out)
            return "잡았다", " · ".join(tests[:2]) + (f" 외 {len(tests) - 2}개" if len(tests) > 2 else ""), seconds
        return "놓쳤다", "이 기능의 테스트 데이터나 규칙으로 계산한 값을 보강", seconds
    finally:
        if keep:
            print(f"[보관] {root}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


def applicable(problem):
    """지금 코드에 맞는 그 문제의 뮤테이션 이름. 고치기 전이면 「고친 뒤에만」을, 고친 뒤면 「고치기 전에만」을 뺀다."""
    changed = problem_code_changed(problem)
    names = []
    for name, mutation in problem_defs.get(problem).MUTATIONS.items():
        when = mutation.get("when")
        if (changed is False and when == "after") or (changed is True and when == "before"):
            continue
        names.append(name)
    return names, changed


def run_problem(problem, tests=None):
    """문제 하나의 뮤테이션을 모두 하나씩 돈다. 모두 잡으면 0, 하나라도 놓치면 1, 판단할 수 없으면 2."""
    mutations = problem_defs.get(problem).MUTATIONS
    names, changed = applicable(problem)
    state = {False: "고치기 전 코드", True: "고친 뒤 코드", None: "시작 상태를 알 수 없는 코드"}[changed]
    if not names:
        print(f"[없음] 문제 {problem}의 뮤테이션이 없습니다(--list).")
        return 2

    # 버그를 넣기 전에: 지금 코드에서 테스트가 돌고 통과해야 「잡았다」가 뜻을 가진다
    all_labels = list(dict.fromkeys(label for n in names for label in labels_for(problem, mutations[n], tests)))
    r, out, _ = run_tests(APP, all_labels)
    reason = not_run_reason(out)
    if reason:
        print(f"[뮤테이션] 문제 {problem} — 판단할 수 없음: 테스트가 돌지 않았다({reason}). 테스트 스킬로 테스트를 먼저 만든다.")
        return 2
    if r.returncode != 0:
        print(f"[뮤테이션] 문제 {problem} — 판단할 수 없음: 버그를 넣기 전부터 테스트가 실패한다"
              f"({' · '.join(failed_tests(out)[:3])}). check.py {problem}로 먼저 본다.")
        return 2

    print(f"[뮤테이션] 문제 {problem} · {state} — 일부러 넣는 버그 {len(names)}개를 하나씩 앱의 임시 복사본에 넣고 내 테스트를 돌린다")
    verdicts, total = [], 0.0
    for name in names:
        mutation = mutations[name]
        verdict, detail, seconds = run_one(name, problem, mutation, labels_for(problem, mutation, tests), quiet=True)
        total += seconds
        verdicts.append((name, verdict))
        tail = f"잡은 테스트 {detail}" if verdict == "잡았다" else detail
        print(f"  {verdict}  {name}: {mutation['what']}")
        print(f"          -> {tail} (잡아야 할 기능: {feature_name(problem, mutation)})")

    def named(verdict):
        return [n for n, v in verdicts if v == verdict]

    caught, missed, skipped, broken = named("잡았다"), named("놓쳤다"), named("적용할 수 없음"), named("판단할 수 없음")
    line = f"=> 문제 {problem} — {len(caught) + len(missed)}개 중 {len(caught)}개 잡았다 ({total:.0f}초)"
    if missed:
        line += f". 놓친 것: {' · '.join(missed)} — 그 기능의 테스트를 베이스라인 전에 보강한다"
    print(line)
    if skipped:
        print(f"   적용할 수 없음 {len(skipped)}개({' · '.join(skipped)}) — 이 코드에는 그 줄이 없다(세지 않았다)")
    if broken:
        print(f"   판단할 수 없음 {len(broken)}개({' · '.join(broken)}) — 테스트 파일 이름 · 불러오기 오류를 먼저 고친다")
        return 2
    return 1 if missed else 0


def print_list():
    print("일부러 넣은 버그(뮤테이션) 목록:")
    for name, (problem, mutation) in problem_defs.all_mutations().items():
        when = WHEN_LABEL.get(mutation.get("when"), "고치기 전후 모두")
        print(f"  [문제 {problem}] {name:26s} [{when}] {mutation['what']}  -> 잡아야 할 기능: {feature_name(problem, mutation)}")
    print("문제의 뮤테이션을 모두 하나씩 돌리려면 문제 번호를 준다: .\\.venv\\Scripts\\python.exe harness\\mutate.py 1")


def run_named(name, tests=None, keep=False):
    """이름으로 뮤테이션 하나를 자세히 돈다(바꾼 곳 · 실패한 테스트를 보여 준다)."""
    known = problem_defs.all_mutations()
    if name not in known:
        print(f"[없음] '{name}'. --list로 이름을 확인하세요.")
        return 2
    problem, mutation = known[name]
    changed = problem_code_changed(problem)
    if mutation.get("when") == "before" and changed:
        print(f"[실행하지 않음] 뮤테이션 '{name}' — 문제 {problem}{object_particle(problem)} 고치기 전 코드에서만 의미가 있습니다.")
        print(f"  문제 {problem}의 파일이 시작 상태와 달라서, 이 뮤테이션이 바꾸는 곳이 화면에 더는 쓰이지 않을 수 있습니다.")
        print("  고친 뒤에는 '고치기 전후 모두'·'고친 뒤에만'으로 표시된 뮤테이션을 쓰세요(--list).")
        return 2
    if mutation.get("when") == "after" and changed is False:
        print(f"[실행하지 않음] 뮤테이션 '{name}' — 문제 {problem}{object_particle(problem)} 고친 뒤 코드에서 씁니다.")
        print("  고치기 전에는 이 뮤테이션이 겨냥하는 재현 테스트가 원래 실패하므로, 잡았는지 알 수 없습니다.")
        return 2
    verdict, detail, seconds = run_one(name, problem, mutation, labels_for(problem, mutation, tests), keep=keep)
    if verdict == "적용할 수 없음":
        return 2
    if verdict == "판단할 수 없음":
        print(f"=> 판단할 수 없음: {detail}. 테스트 파일 이름과 --tests를 확인하자.")
        return 2
    if verdict == "잡았다":
        print(f"=> 잡았다: 위 {mutation.get('kind', '회귀')} 테스트가 실패했다 ({seconds:.0f}초). 이 버그는 내 테스트가 막는다.")
        return 0
    print(f"=> 놓쳤다: 테스트가 모두 통과했다 ({seconds:.0f}초). 「{feature_name(problem, mutation)}」 테스트의 데이터나 규칙으로 계산한 값을 보강하자.")
    return 1


def main():
    parser = argparse.ArgumentParser(description="테스트가 일부러 넣은 버그를 잡는지 확인한다(뮤테이션)")
    parser.add_argument("name", nargs="?", help="뮤테이션 이름, 또는 문제 번호(1 · 2 · 3 — 그 문제의 뮤테이션을 모두)")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--tests", nargs="+", help="실행할 테스트(기본: 뮤테이션마다 정한 값, 없으면 그 문제의 회귀 테스트)")
    parser.add_argument("--keep", action="store_true", help="임시 복사본을 지우지 않는다(무엇이 바뀌었는지 직접 볼 때)")
    args = parser.parse_args()
    require_venv()
    if args.list or not args.name:
        print_list()
        return 0
    if args.name.isdigit():
        problem = int(args.name)
        if problem not in problem_defs.NUMBERS:
            print(f"[없음] 문제 {problem}. 문제 번호는 {' · '.join(str(n) for n in problem_defs.NUMBERS)}입니다.")
            return 2
        return run_problem(problem, args.tests)
    return run_named(args.name, args.tests, args.keep)


if __name__ == "__main__":
    sys.exit(main())
