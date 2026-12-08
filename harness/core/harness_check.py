"""하네스 점검(check.py harness) — 내가 만든 하네스가 약속대로인지 파일만 읽어 확인한다.

보는 것 셋:
    1. 권한 규칙(.claude/settings.json + settings.local.json)
         - 검사 명령은 묻지 않고 실행되는가, seed · pip는 묻는가
         - 고치지 않는 폴더는 수정이 막혔는가, 메모 폴더는 묻지 않고 쓰는가
         - 앱 코드에 「수정 중에만 두는 규칙」이 남아 있지 않은가
    2. 계획 폴더(.claude/plans)가 있는가
    3. 단계마다 만든 스킬 넷의 머리말(이름 · 설명 · 부르는 방식 · 모델 · 추론 강도 · $ARGUMENTS)

Claude Code를 실행하지 않고 규칙 문자열을 직접 해석한다. 그래서 여기 있는 일치 규칙은
Claude Code의 권한 규칙 문법(명령 앞부분 일치 ':*', gitignore 꼴 경로)을 흉내 낸 것이다.
"""

import json
import re
import sys

from harness import APP

# 스킬 이름(= 폴더 이름) → (만드는 단계, 사람만 부르나). 스킬 생성 프롬프트는 교안의 그 단계 장에 있다(복사해 보낸다).
SKILLS = {
    "analyze-cause": ("문제 1의 2단계(원인 · 범위)", True),
    "feature-tests": ("문제 1의 3단계(기능 중심 테스트)", True),
    "review-diff": ("문제 1의 4단계(수정)", False),  # 수정 스킬이 부른다 → 막지 않는다
    "fix-issue": ("문제 1의 4단계(수정)", True),
}
HARNESS_PROMPT = "교안의 기본 하네스 프롬프트"
SKILL_FIX = "그 까닭을 붙여 「CLAUDE.md 스킬 규칙대로 고쳐 줘」를 보낸다"
MODELS = {"inherit", "sonnet", "opus", "haiku", "fable", "best", "opusplan", "sonnet[1m]", "opus[1m]", "fable[1m]"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}

# 대표 표본: 규칙을 하나하나 맞춰 보는 대신, 「이 명령 · 이 파일은 이렇게 돼야 한다」를 표본으로 확인한다.
# {py} · {sep}는 OS · 셸마다 다르다(SHELLS).
QUIET = ["{py} harness{sep}check.py 1", "{py} harness{sep}check.py 2 --label before", "{py} harness{sep}check.py all",
         "{py} harness{sep}check.py harness", "{py} harness{sep}measure.py 1 --label after", "{py} harness{sep}mutate.py --list",
         "{py} manage.py check", "git status", "git diff baseline-1"]          # 묻지 않고 실행돼야 한다
ASK = ["{py} manage.py seed --size large", "{py} -m pip install -r requirements.txt"]  # 실행 전에 물어야 한다
PROTECTED = ["docs/request-1.md", "harness/check.py", "harness/core/scope.py", "harness/problems/p1_product_list.py",
             "catalog/tests/factories.py", "catalog/seeding.py", "bakery/diagnostics.py"]  # 수정이 막혀야 한다(deny)
MEMOS = ["notes/analysis-1.md", "notes/keep-2.md"]                             # 묻지 않고 써야 한다(allow)
APP_CODE = ["catalog/views.py", "catalog/models.py", "templates/catalog/product_list.html", "catalog/shop_views.py",
            "reservations/views.py", "catalog/pricing.py"]                     # 규칙이 없어야 한다(수정 스킬이 잠시 허용)
TESTS = ["catalog/tests/test_2_features.py", "reservations/tests/test_3_problem.py"]  # 막음이 남으면 테스트 스킬이 못 쓴다
SHELLS = {  # OS → [(Claude Code 도구, 가상환경 Python, 경로 구분)]
    "Windows": [("PowerShell", r".\.venv\Scripts\python.exe", "\\"), ("Bash", ".venv/Scripts/python.exe", "/")],
    "macOS": [("Bash", ".venv/bin/python", "/")],
    "Linux": [("Bash", ".venv/bin/python", "/")],
}


def this_os():
    if sys.platform.startswith("win"):
        return "Windows"
    return "macOS" if sys.platform == "darwin" else "Linux"


# ---- 스킬 머리말 ----

def front_matter(text):
    """SKILL.md 머리말(--- 사이)을 {키: 값}으로 읽는다. 여러 줄 값(>, |, 들여 쓴 줄)은 한 줄로 잇는다."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return None, text
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return None, text
    data, key = {}, None
    for line in lines[1:end]:
        match = re.match(r"([A-Za-z][\w-]*)\s*:\s*(.*)$", line)
        if match and not line[:1].isspace():
            key, value = match.group(1), match.group(2).strip()
            data[key] = "" if value in (">", "|", ">-", "|-") else value
        elif key and line.strip():
            data[key] = (data[key] + " " + line.strip()).strip()
    for name, value in data.items():
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            data[name] = value[1:-1]
    return data, "\n".join(lines[end + 1:])


def skill_line(name, when, user_only):
    """스킬 하나의 (상태, 한 줄 설명). 상태는 통과 · 아직(아직 만들 단계가 아니다) · 실패."""
    path = APP / ".claude" / "skills" / name / "SKILL.md"
    if not path.exists():
        return "아직", f"스킬 {name} — 아직 없음: {when}에서 만든다"
    meta, body = front_matter(path.read_text(encoding="utf-8"))
    if meta is None:
        return "실패", f"스킬 {name} — 머리말(--- 사이)이 없다 → {SKILL_FIX}"

    problems = []
    if meta.get("name") != name:
        problems.append(f"name이 {meta.get('name') or '없음'}(폴더 이름 {name}과 같아야 한다)")
    if not meta.get("description"):
        problems.append("description이 없다")
    blocked = meta.get("disable-model-invocation", "").lower() == "true"
    if user_only and not blocked:
        problems.append("disable-model-invocation: true가 없다(말만 해도 저절로 불린다)")
    if not user_only and blocked:
        problems.append("disable-model-invocation: true가 있다(수정 스킬이 부르지 못한다)")
    model, effort = meta.get("model", ""), meta.get("effort", "")
    if not (model in MODELS or model.startswith("claude-")):
        problems.append(f"model이 {model or '없음'}")
    if effort and not (effort in EFFORTS or effort.isdigit()):
        problems.append(f"effort가 {effort}")
    if user_only and not effort:
        problems.append("effort가 없음")
    if not user_only:  # 리뷰 스킬은 이 대화를 모르는 서브에이전트에서 돌아야 한다
        if meta.get("context") != "fork":
            problems.append(f"context가 {meta.get('context') or '없음'}(fork여야 대화를 모르는 서브에이전트에서 돈다)")
        if not meta.get("agent"):
            problems.append("agent가 없다")
    if "$ARGUMENTS" not in body:
        problems.append("본문에 $ARGUMENTS가 없다")

    if problems:
        return "실패", f"스킬 {name} — {' · '.join(problems)} → {SKILL_FIX}"
    extra = f" · context fork · agent {meta.get('agent')}" if not user_only else ""
    return "통과", f"스킬 {name} — model {model}" + (f" · effort {effort}" if effort else "") + f"{extra} · 입력 $ARGUMENTS"


# ---- 권한 규칙 해석 ----

def parse_rule(rule):
    """'Tool(내용)' → (도구, 내용). 괄호가 없으면 도구 전체를 뜻한다(내용 None)."""
    match = re.fullmatch(r"\s*([A-Za-z]+)(?:\((.*)\))?\s*", rule, flags=re.S)
    return (match.group(1), match.group(2)) if match else (None, None)


def command_matches(body, command):
    """명령 규칙이 이 명령을 덮는가.

    끝의 ':*'는 앞부분 일치, '*'는 아무 글자, '\\*'는 글자 그대로의 별표, 끝의 ' *'는 인자 없는 명령도 포함한다.
    """
    if body is None:
        return True
    if body.endswith(":*"):
        return command == body[:-2] or command.startswith(body[:-2] + " ")
    if body.endswith(" *") and command == body[:-2]:
        return True
    parts, i = [], 0
    while i < len(body):
        if body.startswith("\\*", i):
            parts.append(re.escape("*"))
            i += 2
        else:
            parts.append(".*" if body[i] == "*" else re.escape(body[i]))
            i += 1
    return re.fullmatch("".join(parts), command, flags=re.S) is not None


def path_regex(pattern):
    """gitignore 꼴 경로 규칙 → 정규식('**'는 여러 폴더, '*'는 한 폴더 안, '?'는 한 글자)."""
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return "".join(out)


def path_matches(body, rel):
    """Edit(…) 규칙이 앱 폴더 기준 경로 rel(예: harness/check.py)을 덮는가. 앞의 './' · '/'는 앱 폴더 기준이다."""
    if body is None:
        return True
    pattern = body.strip().replace("\\", "/")
    target = rel
    if pattern.startswith("//"):  # 파일 시스템 절대 경로
        pattern = pattern[1:]
        target = f"{APP.resolve().as_posix()}/{rel}"
    else:
        pattern = pattern[2:] if pattern.startswith("./") else pattern.lstrip("/")
    if pattern.endswith("/"):
        pattern += "**"
    flags = re.I if sys.platform.startswith("win") else 0
    if "/" not in pattern:  # 폴더 구분이 없으면 어느 깊이의 이름이든 맞는다
        return re.fullmatch(path_regex(pattern), target.rsplit("/", 1)[-1], flags=flags) is not None
    candidates = [target] + [target.rsplit("/", k)[0] for k in range(1, target.count("/") + 1)]
    return any(re.fullmatch(path_regex(pattern), c, flags=flags) for c in candidates)


def load_rules():
    """Claude Code처럼 공유 설정과 이 PC의 설정을 합친 (allow, deny). 이 PC의 설정 파일이 없으면 None."""
    local = APP / ".claude" / "settings.local.json"
    if not local.exists():
        return None
    allow, deny = [], []
    for settings in (APP / ".claude" / "settings.json", local):
        perms = json.loads(settings.read_text(encoding="utf-8")).get("permissions", {}) if settings.exists() else {}
        allow += [parse_rule(r) for r in perms.get("allow", []) if isinstance(r, str)]
        deny += [parse_rule(r) for r in perms.get("deny", []) if isinstance(r, str)]
    return allow, deny


def permission_lines(os_name):
    """권한 규칙 점검 결과: [(상태, 한 줄 설명)]."""
    again = f"{HARNESS_PROMPT}를 다시 보낸다"
    reset = f".claude/settings.local.json 을 지우고 {again}"
    try:
        rules = load_rules()
    except (json.JSONDecodeError, AttributeError) as exc:
        return [("실패", f"기본 하네스 — .claude/settings.local.json 을 읽지 못함({exc.__class__.__name__}) → {again}")]
    if rules is None:
        return [("없음", f"기본 하네스 — .claude/settings.local.json 이 없다 → {HARNESS_PROMPT}를 보낸다")]
    allow, deny = rules

    def runs_quietly(tool, command):
        if any(t == tool and command_matches(b, command) for t, b in deny):
            return False
        return any(t == tool and command_matches(b, command) for t, b in allow)

    def edit_rules(rule_list, rel):
        return [b for t, b in rule_list if t in ("Edit", "Write") and path_matches(b, rel)]

    def first_and_more(found):
        return found[0] + (f" 외 {len(found) - 1}개" if len(found) > 1 else "")

    asked, loose, counts = [], [], []
    for tool, py, sep in SHELLS[os_name]:
        samples = [c.format(py=py, sep=sep) for c in QUIET]
        counts.append(f"{tool} {sum(runs_quietly(tool, c) for c in samples)}")
        asked += [f"{tool} `{c}`" for c in samples if not runs_quietly(tool, c)]
        loose += [f"{tool} `{c}`" for c in (a.format(py=py, sep=sep) for a in ASK) if runs_quietly(tool, c)]
    total = len(QUIET) * len(SHELLS[os_name])

    lines = []
    if asked:
        lines.append(("실패", f"검사 명령 — 묻는 명령 {len(asked)}개: {first_and_more(asked)} → {again}"))
    else:
        lines.append(("통과", f"검사 명령 — {total}개를 묻지 않고 실행한다({' · '.join(counts)})"))
    if loose:
        lines.append(("실패", f"묻는 명령 — 묻지 않고 실행되는 명령: {first_and_more(loose)} → {reset}"))
    else:
        lines.append(("통과", "묻는 명령 — seed · pip는 실행 전에 묻는다"))

    open_files = [rel for rel in PROTECTED if not edit_rules(deny, rel)]
    if open_files:
        lines.append(("실패", f"고치지 않는 폴더 — 막지 않은 파일: {' · '.join(open_files)} → {reset}"))
    else:
        lines.append(("통과", "고치지 않는 폴더 — 수정을 막는다: docs, 검증 도구, 제공 테스트 도구, seed, 디버그 바(bakery/diagnostics.py)"))

    closed = [rel for rel in MEMOS if edit_rules(deny, rel) or not edit_rules(allow, rel)]
    if closed:
        lines.append(("실패", f"메모 폴더 — 묻거나 막는 파일: {' · '.join(closed)} → {reset}"))
    else:
        lines.append(("통과", "메모 폴더 — notes는 묻지 않고 쓴다"))

    # 수정 스킬은 고치는 동안만 「바꿀 파일 허용 · 테스트 폴더 막음」을 더했다가 뺀다. 도중에 멈추면 남는다.
    opened = sorted({b for rel in APP_CODE for b in edit_rules(allow, rel)})
    locked = sorted({b for rel in TESTS for b in edit_rules(deny, rel)})
    if opened or locked:
        what = ([f"앱 코드 허용 {' · '.join(f'Edit({b})' for b in opened)}"] if opened else []) + (
            [f"테스트 막음 {' · '.join(f'Edit({b})' for b in locked)}"] if locked else [])
        lines.append(("주의", f"앱 코드 — 수정 중에만 두는 규칙이 남아 있다: {' · '.join(what)} → 수정 스킬이 도는 중이 아니면 편집기에서 .claude/settings.local.json 의 그 줄을 지운다"))
    else:
        lines.append(("통과", "앱 코드 — 규칙 없음(고칠 때마다 묻는다. 수정 스킬이 바꿀 파일만 잠시 허용한다)"))
    return lines


def run():
    """하네스 점검 전체를 출력한다. 실패 · 없음이 하나도 없으면 0."""
    os_name = this_os()
    tools = "과 ".join(tool for tool, _, _ in SHELLS[os_name])
    lines = permission_lines(os_name)
    plans = APP / ".claude" / "plans"
    lines.append(("통과", "계획 폴더 — .claude/plans") if plans.is_dir() else
                 ("없음", "계획 폴더 — .claude/plans 가 없다(settings.json의 plansDirectory) → 폴더를 만든다"))
    lines += [skill_line(name, *spec) for name, spec in SKILLS.items()]

    count = {state: sum(s == state for s, _ in lines) for state in ("통과", "아직", "주의", "실패", "없음")}
    print(f"[하네스 점검] {os_name} · {tools}")
    for state, text in lines:
        print(f"  {state}  {text}")
    tail = "".join(f" · {state} {count[state]}" for state in ("아직", "주의", "실패", "없음") if count[state])
    note = " (아직 = 그 단계에서 만든다)" if count["아직"] else ""
    print(f"[하네스 점검] {len(lines)}개 중 통과 {count['통과']}{tail}{note}")
    return 0 if count["실패"] == 0 and count["없음"] == 0 else 1
