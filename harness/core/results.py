"""측정 결과 저장 · 비교.

측정값은 harness/results/<문제 번호>/measure-<이름>.json 에 남긴다(이름은 보통 before · after).
숫자만 남기면 「같은 조건에서 쟀는가」를 나중에 알 수 없으므로, 조건을 확인할 정보도 함께 넣는다:
코드 커밋, 데이터 해시, Python · Django 버전, 측정에 쓴 도구 파일의 해시.
비교할 때 이 조건이 다르면 [주의]로 알린다.
"""

import datetime
import hashlib
import json
import os
import platform
import subprocess
import sys
import unicodedata
from pathlib import Path

from harness import APP

RESULTS = APP / "harness" / "results"
SCHEMA = "bakery-lab-measure/3"
SEED_COMMAND = ".\\.venv\\Scripts\\python.exe manage.py seed --size large"


def setup_django():
    """측정용 Django 준비: 이 앱의 설정으로 띄우고, 디버그 바를 꺼서 그 부하가 숫자에 섞이지 않게 한다."""
    if str(APP) not in sys.path:
        sys.path.insert(0, str(APP))
    os.chdir(APP)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bakery.settings")
    import django

    django.setup()
    from django.conf import settings

    settings.DEBUG = False
    settings.BAKERY_DIAGNOSTICS = False


# ---- 측정 조건: 코드 · 환경 · 데이터 · 도구 ----

def _git(*args, strip=True):
    try:
        r = subprocess.run(["git", *args], cwd=APP, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return None
    if r.returncode != 0:
        return None
    return r.stdout.strip() if strip else r.stdout


def git_info():
    # porcelain 줄은 앞 두 글자가 상태다. 출력 전체를 strip()하면 첫 줄의 앞 공백이 사라져 파일 이름이 잘린다.
    status = _git("status", "--porcelain", "--untracked-files=no", strip=False)
    changed = [line[3:] for line in (status or "").splitlines() if line.strip()]
    return {
        "commit": _git("rev-parse", "--short", "HEAD"),
        "describe": _git("describe", "--tags", "--always", "--dirty"),
        "dirty": bool(changed),
        "changed_files": changed,
    }


def environment():
    from importlib.metadata import version

    return {"python": platform.python_version(), "django": version("Django"), "platform": platform.platform()}


def file_hashes(paths):
    """측정 도구 파일의 해시. 전후 측정 사이에 도구가 바뀌었으면 숫자를 비교할 수 없다."""
    out = {}
    for p in paths:
        p = Path(p).resolve()
        if p.exists():
            rel = p.relative_to(APP).as_posix() if p.is_relative_to(APP) else p.name
            out[rel] = hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12]
    return out


def data_info():
    """지금 DB의 데이터 해시(seed가 만든 데이터 그대로인지 확인하는 값)."""
    try:
        from catalog.seeding import data_fingerprint
    except Exception as exc:  # Django 준비 전이거나 DB가 없을 때
        return {"error": str(exc)}
    return data_fingerprint()


# ---- 저장 · 불러오기 ----

def result_path(problem, label):
    return RESULTS / str(problem) / f"measure-{label}.json"


def save(problem, label, metrics, raw=None, conditions=None, tools=()):
    """측정 결과를 저장하고 경로를 돌려준다. metrics는 비교표에 나오는 숫자, raw는 근거로 남기는 원자료다."""
    path = result_path(problem, label)
    path.parent.mkdir(parents=True, exist_ok=True)
    result = {
        "schema": SCHEMA,
        "problem": problem,
        "label": label,
        "created_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "git": git_info(),
        "environment": environment(),
        "data": data_info(),
        "tools": file_hashes([*tools, __file__]),
        "conditions": conditions or {},
        "metrics": metrics,
        "raw": raw or {},
    }
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    g = result["git"]
    print(f"[저장] {path.relative_to(APP)}  (코드 {g['describe']}, 데이터 해시 {str(result['data'].get('sha256'))[:12]})")
    if g["dirty"]:
        print(f"[알림] 커밋하지 않은 변경이 있는 상태에서 측정했습니다: {', '.join(g['changed_files'][:5])}")
    return path


def load(problem, label):
    path = result_path(problem, label)
    if not path.exists():
        raise SystemExit(f"[없음] {path.relative_to(APP)} - 먼저 .\\.venv\\Scripts\\python.exe harness\\check.py {problem} --label {label} 로 측정하세요.")
    return json.loads(path.read_text(encoding="utf-8"))


# ---- 비교표 출력 ----

def _fmt(value):
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:,.1f}"
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def _width(text):
    """터미널에서 차지하는 폭(한글은 영문 두 글자 폭)."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _ljust(text, size):
    return text + " " * max(size - _width(text), 0)


def _rjust(text, size):
    return " " * max(size - _width(text), 0) + text


def _ratio(before, after):
    """후/전 비율. 글자 값은 같음/다름, 숫자는 소수로 — 값이 다른데 1.00으로 보이지 않게 자릿수를 늘린다."""
    if isinstance(before, str) and isinstance(after, str):
        return "같음" if before == after else "다름"
    if not (isinstance(before, (int, float)) and isinstance(after, (int, float)) and before):
        return "-"
    digits = 2
    while before != after and f"{after / before:.{digits}f}" == f"{1:.{digits}f}" and digits < 6:
        digits += 1
    return f"{after / before:.{digits}f}"


def compare(problem, a_label, b_label):
    """같은 문제의 두 측정 결과를 표로 비교한다. 측정 조건이 다르면 [주의]로 알린다."""
    a, b = load(problem, a_label), load(problem, b_label)
    print(f"비교: 문제 {problem} {a_label} ({a['git']['describe']}) -> {b_label} ({b['git']['describe']})")

    warnings = []
    if a["data"].get("sha256") != b["data"].get("sha256"):
        warnings.append(f"데이터 해시가 다릅니다. 서버를 끄고 {SEED_COMMAND} 로 데이터를 다시 만든 뒤 측정하세요.")
    if a.get("tools") != b.get("tools"):
        warnings.append(f"측정 도구 파일이 다릅니다: {a.get('tools')} / {b.get('tools')}")
    if a["environment"]["python"] != b["environment"]["python"]:
        warnings.append("Python 버전이 다릅니다.")

    # 커밋하지 않은 변경은 조건 위반은 아니지만 기록이 덜 깔끔하다.
    # 「전」은 지금 다시 측정하면 고친 코드의 값이 되므로 다시 측정하지 말라고, 「후」만 커밋 뒤 다시 측정하라고 알린다.
    sides = ((a, a_label, f"{a_label}는 다시 측정하지 마세요(지금 다시 측정하면 고친 코드의 값이 됩니다)."),
             (b, b_label, f"커밋한 뒤 {b_label}만 다시 측정하면 기록이 깔끔합니다."))
    dirty = [(res, name, advice) for res, name, advice in sides if res["git"]["dirty"]]

    keys = list(dict.fromkeys([*a["metrics"], *b["metrics"]]))
    size = max([_width(k) for k in keys] + [6])
    print(f"{_ljust('지표', size)}  {_rjust('전', 12)}  {_rjust('후', 12)}  {_rjust('후/전', 8)}")
    for key in keys:
        before, after = a["metrics"].get(key), b["metrics"].get(key)
        print(f"{_ljust(key, size)}  {_rjust(_fmt(before), 12)}  {_rjust(_fmt(after), 12)}  {_rjust(_ratio(before, after), 8)}")

    for warning in warnings:
        print(f"[주의] {warning}")
    if not warnings:
        print("[조건] 데이터 해시·측정 도구·Python 버전이 같습니다.")
    for res, name, advice in dirty:
        print(f"[알림] {name} 측정은 커밋하지 않은 변경이 있는 상태에서 했습니다({res['git']['describe']}). 비교는 유효합니다. {advice}")
    return {"warnings": warnings}


def compare_screens(problem, a_label, b_label):
    """[화면] 한 줄: 표 해시(화면에 보이는 글자를 줄여 계산한 값)가 전후 같은가.

    측정에 「… 표 해시」 지표가 있는 문제만 출력한다(문제 1). 같으면 화면이 그대로라는 증거다 —
    맞다는 증거가 아니라 「바뀌지 않았다」는 증거라는 점에 주의한다.
    """
    a, b = load(problem, a_label), load(problem, b_label)
    keys = [k for k, v in b["metrics"].items() if k.endswith("표 해시") and isinstance(v, str)]
    if not keys:
        return
    if not any(k in a["metrics"] for k in keys):
        print(f"[화면] 확인 못 함 — {a_label} 측정에 표 해시가 없다. 고치기 전 코드(태그 baseline-{problem})에서 --label {a_label}로 다시 측정한다(지금 코드에서 측정하면 고친 코드의 값이 된다)")
        return
    same = [k for k in keys if a["metrics"].get(k) == b["metrics"][k]]
    differ = [k.replace(" 표 해시", "") for k in keys if k not in same]
    if differ:
        print(f"[화면] 표 해시 {len(keys)}곳 중 {len(same)}곳 같음 — 달라진 곳: {' · '.join(differ)}. 보이는 글자가 바뀌었으니 브라우저에서 그 화면을 열어 확인한다")
    else:
        print(f"[화면] 표 해시 {len(keys)}곳 중 {len(same)}곳 같음 — 같은 데이터에서 보이는 글자가 그대로다")
