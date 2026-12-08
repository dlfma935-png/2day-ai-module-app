"""검증 기준(harness/CONTRACT-N.md) 읽기.

검증 기준은 사람이 읽는 Markdown 문서지만, 도구가 네 군데를 기계로 읽는다.

    1. 「## 지킬 기능 …」 표     회귀 테스트가 지켜야 할 번호와 한 줄 문구
    2. 「## 재현 테스트 …」 표   재현 테스트가 통과시켜야 할 번호와 한 줄 문구
    3. 「- 바꿀 파일(…): …」 줄  [범위] 검사가 허용하는 앱 파일 경로
    4. 「## 영향 범위 …」 표     이번 수정의 영향을 받는 기능 — 검사 출력에 ★로 표시하고 [영향 범위] 줄로 요약한다
                                   (둘째 칸 「영향을 받는 기능」의 괄호 번호와 마지막 칸 「실행하는 테스트」의 번호)

그래서 이 네 곳의 제목 첫머리와 표의 번호는 문서를 고쳐 쓸 때도 그대로 둬야 한다.

번호(R4 · C1 …)는 사람이 읽으라고 있는 것이 아니라 「기능 한 줄 ↔ 테스트 ↔ 검사 출력」을 잇는 고리다.
사람은 기능 이름으로 읽고, 도구는 번호로 잇는다.
"""

import re

from harness import APP

# 표의 한 행: | R4 | 영업 매장 재고만 합산 | … → ("R4", "영업 매장 재고만 합산")
ROW = re.compile(r"\|\s*([A-Z]+\d*)\s*\|\s*([^|]+?)\s*\|")
# 「바꿀 파일」 줄에서 읽는 경로: `백틱 안` 또는 폴더가 붙은 .py · .html
PATH_IN_TEXT = re.compile(r"`([^`]+)`|([\w.-]+(?:[/\\][\w.-]+)+\.(?:py|html))")
APP_FILE = re.compile(r"[\w.-]+(?:/[\w.-]+)+\.(?:py|html)")
# 같은 줄에 「건드리지 않을 파일」 등을 이어 적어도 그 앞까지만 「바꿀 파일」로 읽는다
STOP_WORDS = ("건드리지", "범위 밖", "함께 영향받는", "닿는", "영향 범위")


def path(problem):
    return APP / "harness" / f"CONTRACT-{problem}.md"


def items(problem):
    """({지킬 기능 번호: 문구}, {재현 테스트 번호: 문구}) — 표에 적힌 순서 그대로."""
    sections = {"지킬 기능": {}, "재현 테스트": {}}
    current = None
    for line in path(problem).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            current = next((name for name in sections if line[3:].startswith(name)), None)
            continue
        row = ROW.match(line)
        if row and current in sections:
            sections[current][row.group(1)] = row.group(2).replace("`", "")
    return sections["지킬 기능"], sections["재현 테스트"]


def impact_rows(problem):
    """「영향 범위」 표의 행 목록 — 2단계에 원인 분석이 앞 세 칸을, 3단계에 테스트 스킬이 마지막 칸을 채운다.

    한 행: {"code": 바꿀 코드, "feature": 영향을 받는 기능(사람 말로), "evidence": 근거, "tests": 실행하는 테스트}
    아직 채우지 않은 빈 행과 머리 · 구분 줄은 뺀다. 칸이 셋인 옛 표(바꿀 코드 | 쓰는 곳 | 테스트)도 읽는다.
    """
    rows, inside = [], False
    for line in path(problem).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = line[3:].startswith("영향 범위")
            continue
        if not (inside and line.startswith("|")):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        is_head = cells[0].startswith("바꿀 코드")
        is_rule = all(set(cell) <= set("-: ") for cell in cells)
        if len(cells) < 3 or is_head or is_rule or not any(cells):
            continue
        rows.append({"code": cells[0], "feature": cells[1], "evidence": cells[2] if len(cells) > 3 else cells[1],
                     "tests": cells[-1]})
    return rows


def _ids_in(text, known):
    return {token for token in re.findall(r"[A-Z]+\d*", text) if token in known}


def touched_ids(problem):
    """이번 수정의 영향을 받는 기능의 번호(검사 출력의 ★).

    「영향 범위」 표에서 두 군데를 읽는다.
      - 「영향을 받는 기능」 칸의 번호: 2단계에 원인 분석이 적는다(테스트가 생기기 전에도 ★가 보인다)
      - 「실행하는 테스트」 칸의 번호: 3단계에 테스트 스킬이 적는다. 괄호 안은 「함께 실행되는 테스트」 같은 덧말이라 뺀다
    표가 아직 비어 있으면 빈 집합이다.
    """
    features, reproductions = items(problem)
    known = set(features) | set(reproductions)
    found = set()
    for row in impact_rows(problem):
        found |= _ids_in(row["feature"], known)
        found |= _ids_in(re.sub(r"\([^)]*\)", "", row["tests"]), known)
    return found


def allowed_files(problem):
    """「문제 기록」의 「바꿀 파일」 줄(과 그 아래 들여 쓴 줄)에 적힌 앱 파일 경로 목록.

    계획의 목록을 그대로 옮겨 적어도 읽히도록 `백틱 경로`와 맨 경로를 모두 받는다.
    함수 이름처럼 경로가 아닌 `글자`는 버린다.
    """
    lines = path(problem).read_text(encoding="utf-8").splitlines()
    start = next((i for i, line in enumerate(lines) if line.lstrip("- ").startswith("바꿀 파일")), None)
    if start is None:
        return []
    body = [lines[start].split(":", 1)[1] if ":" in lines[start] else ""]
    for line in lines[start + 1:]:
        if not line.strip() or not line[:1].isspace():  # 들여 쓰지 않은 줄에서 목록이 끝난다
            break
        body.append(line)
    text = " ".join(body)
    for stop in STOP_WORDS:
        if stop in text:
            text = text[:text.index(stop)]
    found = []
    for quoted, bare in PATH_IN_TEXT.findall(text):
        candidate = (quoted or bare).strip().replace("\\", "/")
        if APP_FILE.fullmatch(candidate) and candidate not in found:
            found.append(candidate)
    return found
