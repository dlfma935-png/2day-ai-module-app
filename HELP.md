# 오늘의 빵 — 설치 · 실행 · 다시 하기 (참고)

필요할 때 찾아보는 파일입니다. 진행 순서는 `README.md`(진행 지도), 검증 도구는 `harness/README.md`에 있습니다.

- 설치는 Claude에게 맡깁니다: 실습 폴더 맨 위(`module` 폴더가 있는 폴더)에서 `claude`를 켜고 `setup.md를 읽고 두 실습 환경을 설치한 뒤 점검까지 해 줘`를 보냅니다. 끝나면 `/exit`로 끄고 `cd module/app`으로 이 폴더로 옮겨 다시 켭니다. 손으로 설치할 때만 아래 1절을 씁니다.
- 검증한 환경: Windows 11(Python 3.12.3 · 3.13.5), Linux(Python 3.12, Docker 이미지 `python:3.12-slim`), Django 6.0.10, SQLite(파일 하나: `db.sqlite3`). macOS는 확인하지 못했습니다.
- 교안은 이 폴더에 없습니다. 따로 받은 교안 묶음 `lab-교안.zip`의 `module-문제1.html`부터 엽니다.

## 명령 표기

가상환경을 활성화하지 않고 가상환경의 Python을 직접 부릅니다. 이 폴더의 문서와 교안의 명령은 Windows PowerShell 표기입니다.

| OS · 셸 | 가상환경 Python | 경로 구분 |
|---|---|---|
| Windows PowerShell | `.\.venv\Scripts\python.exe` | `harness\check.py` |
| Windows Git Bash | `.venv/Scripts/python.exe` | `harness/check.py` |
| macOS · Linux | `.venv/bin/python` | `harness/check.py` |

## 1. 손으로 설치 (이 폴더 `app`에서)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed --size large
```

- macOS · Linux: `python3.12 -m venv .venv` 뒤 `.venv/bin/python -m pip install -r requirements.txt` · `.venv/bin/python manage.py migrate` · `.venv/bin/python manage.py seed --size large`
- `py`가 없다는 오류(Windows): `python -m venv .venv` (Python 3.12 이상이어야 합니다. `python --version`으로 확인)
- Linux에서 `ensurepip is not available`: venv 모듈이 없는 것입니다. `sudo apt install python3.12-venv` 뒤 다시 만듭니다.
- 인터넷이 막혀 pip가 실패: 실습 패키지의 `wheels` 폴더로 설치합니다.
  `.\.venv\Scripts\python.exe -m pip install --no-index --find-links ..\wheels -r requirements.txt`
- `seed` 끝줄에 `데이터 해시 c9df21e765bd (판매 중 상품 600개 ...)`가 나오면 성공입니다. 데이터 해시는 DB 데이터 전체를 정해진 순서로 줄여 계산한 값입니다. 이 값이 `c9df21e765bd`이면 강사 · 다른 참여자와 같은 데이터입니다.

## 2. Claude Code 처음 실행 (한 번만)

```powershell
claude
```

- 이 폴더에서 처음 실행해 폴더 신뢰 창이 뜨면 `Yes, I trust this folder`를 고릅니다. 신뢰해야 `.claude` 폴더의 설정(언어 · 모델 · 계획 폴더 · 권한)이 적용됩니다.
- 입력창 아래가 `⏸ manual mode on`(기본 모드: 파일 수정 · 명령 실행 전에 묻는다)이면 준비가 끝난 것입니다. Shift+Tab을 누를 때마다 `accept edits` → `plan mode` → (계정에 따라 `auto mode`) → `manual mode` 순서로 바뀝니다. `plan mode`는 Claude가 고치기 전에 계획만 세우는 모드입니다. 계획을 승인해야 고치고, 계획은 계획 폴더(`.claude/plans/`)에 파일로 남습니다.
- 권한(`.claude\settings.local.json`)과 스킬은 처음에 없습니다. 교안의 permission 장에서 기본 하네스 프롬프트를 복사해 보내 폴더 단위 권한을 만들고, 스킬은 문제 1의 단계마다 스킬 생성 프롬프트로 만듭니다.
- 스킬은 `.claude/skills/<이름>/SKILL.md`에 적어 둔 일의 순서와 규칙입니다. Claude 창에서 `/이름`으로 부릅니다. 이 앱의 스킬은 넷입니다: `/analyze-cause`(원인 분석 스킬), `/feature-tests`(테스트 스킬), `/fix-issue`(수정 스킬), 그리고 `review-diff`(리뷰 스킬 — 수정 스킬이 끝에 부르므로 직접 부르지 않습니다).
- `/clear`는 컨텍스트를 비운 새 세션을 열고, 모드는 바꾸지 않습니다.
- `git commit`에서 `Please tell me who you are` 오류가 나면(이 저장소에만 설정):
  `git config user.name "내 이름"` , `git config user.email "내 메일"`

이 파일에서 쓰는 창과 도구의 이름은 다음과 같습니다.

| 이름 | 뜻 |
|---|---|
| Claude 창 | `claude`를 켠 터미널 — Claude에게 보낼 말을 여기에 친다 |
| 명령 창 | git · 검사 명령을 직접 치는 터미널 |
| 서버 창 | 서버만 켜 둔 터미널(「3. 실행과 종료」에서 연다) |
| 쓰기 확인 창 | Claude가 파일을 쓰기 전에 Claude 창 안에 뜨는 허락 창 |
| 실행 확인 창 | Claude가 명령을 실행하기 전에 Claude 창 안에 뜨는 허락 창 |
| 검증 도구 | `harness/`의 `.py` 전체(명령 `check` · `measure` · `mutate`와 부품 `core/` · `problems/`) |
| 검사 도구 | 검증 도구 중 `harness\check.py` |

## 3. 실행과 종료

명령 창을 하나 더 열고, 이 `app` 폴더에서 아래 명령으로 서버를 켭니다. 이 창이 서버 창입니다(Claude 창과 따로 둡니다).

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001
```

| 화면 | 주소 | 문제 |
|---|---|---|
| 상품 목록 | http://127.0.0.1:8001/products/ | 1 (목록의 회원가 칸은 2) |
| 상세 · 장바구니 · 주문 · 헤더 배너 | http://127.0.0.1:8001/products/walnut-campagne/ | 2 |
| 픽업 예약 · 예약 현황 | http://127.0.0.1:8001/reservations/new/ | 3 |

- 종료: 서버 창에서 `Ctrl+C`
- 포트가 이미 쓰이고 있다는 오류: 다른 번호로 켭니다(예: `127.0.0.1:8011`). 그 뒤로는 교안의 8001 대신 바꾼 번호를 계속 씁니다.
- 화면 맨 아래 띠는 디버그 바(참고용, 측정값 아님)입니다. 이 화면을 한 번 열 때 나간 쿼리 수와 서버 처리 시간을 보여 줍니다.
- 서버 창에는 요청마다 `[디버그]` 줄이 찍힙니다. 예: `[디버그] GET /  뷰 catalog.views.home  쿼리 …개  서버 처리 시간 …ms`. `뷰` 다음 이름이 그 요청을 처리한 코드입니다.
- 주문과 예약은 DB에 저장됩니다. 처음 상태로 돌리려면 서버 창에서 `Ctrl+C`로 서버를 끄고 `.\.venv\Scripts\python.exe manage.py seed --size large`를 실행합니다.

## 4. 검사와 테스트

```powershell
.\.venv\Scripts\python.exe harness\check.py harness           # 하네스 점검(폴더 단위 권한 · 계획 폴더 · 단계마다 만든 스킬)
.\.venv\Scripts\python.exe harness\check.py 1                 # 문제 1의 회귀 테스트 + 재현 테스트
.\.venv\Scripts\python.exe harness\check.py 1 --label before  # + 측정(고치기 전)
.\.venv\Scripts\python.exe harness\check.py 1 --label after   # + 측정(고친 뒤) + before와 비교 + [범위] 확인
.\.venv\Scripts\python.exe harness\mutate.py 1                # 일부러 넣은 버그를 내 테스트가 잡는지
.\.venv\Scripts\python.exe harness\check.py all               # 완료 확인(문제마다 한 줄)
```

- 언제 무엇을 실행하는지, 출력의 `[회귀 테스트]` · `[재현 테스트]` · `[범위]` · `[화면]` 줄을 읽는 법은 `harness/README.md`에 있습니다.
- 검사 도구는 이름 규칙에 맞는 테스트만 찾습니다: `<앱>/tests/test_N_features.py`(회귀) · `test_N_problem.py`(재현).
- 테스트는 Django가 만드는 별도 테스트 DB에서 돌기 때문에 `db.sqlite3`의 데이터는 바뀌지 않습니다.
- 뮤테이션은 일부러 넣는 작은 버그입니다. `mutate.py`가 앱의 임시 복사본에 하나씩 넣고 내 테스트를 돌려, 테스트가 실패하면 「잡았다」입니다. 출력의 `잡아야 할 기능`은 그 버그가 깨뜨리는 기능입니다(다른 기능의 테스트가 함께 잡아도 됩니다).

## 5. 처음부터 다시

서버 창에서 `Ctrl+C`로 서버를 끈 뒤, 그 창에서 상황에 맞는 것을 합니다.

| 상황 | 할 일 |
|---|---|
| 4단계(수정)만 다시 — 고친 앱 코드를 되돌린다 | `git stash push -u -- . ':!.claude' ':!notes' ':!harness'` |
| 3단계(기능 중심 테스트)를 베이스라인 커밋 전에 다시 | 위와 같은 명령 |
| 3단계(기능 중심 테스트)를 베이스라인 커밋 뒤에 다시(문제 N) | 아래 「베이스라인 커밋 뒤」 순서 |

- `git stash` 명령은 내 설정(`.claude` — 권한 · 스킬), 메모(`notes`), 검증 기준과 측정 기록(`harness`)은 남기고 앱 변경을 보관합니다(되살리기: `git stash pop`).
- 4단계만 다시 할 때 그 수정을 이미 커밋했으면, 위 표의 `git stash push …` 명령 전에 같은 창에서 `git reset baseline-N`(경로 B는 `oss-N`)을 실행합니다. 베이스라인 커밋 뒤의 커밋을 되돌리고 파일은 남깁니다.
- 베이스라인 커밋 뒤(문제 N — 경로 B는 `baseline-N` 대신 `oss-N`):
  1. 서버 창에서 `git reset baseline-N~1`을 실행합니다. 베이스라인 커밋(4단계 수정을 커밋했으면 그 커밋까지)을 되돌리고 파일은 남깁니다.
  2. 같은 창에서 `git tag -d baseline-N`을 실행합니다.
  3. 4단계(수정)까지 했으면 같은 창에서 위 표의 `git stash push …` 명령도 실행합니다. 고친 앱 코드가 남으면 다시 만든 재현 테스트가 처음부터 통과해서, 문제를 잡는 테스트인지 알 수 없습니다.
- 위 표의 명령이나 위 1~3을 친 뒤, 그 단계를 다시 하기 전에 다음 순서로 합니다(git은 DB를 되돌리지 않습니다).
  1. Claude 창에서 `/clear`를 보냅니다.
  2. 서버 창에서 `.\.venv\Scripts\python.exe manage.py seed --size large`를 실행합니다.
  3. 같은 창에서 서버를 다시 켭니다.
  4. 4단계(수정)까지 했으면 명령 창에서 `.\.venv\Scripts\python.exe harness\check.py harness`를 실행합니다. `앱 코드 — 수정 중에만 두는 규칙이 남아 있다` 줄이 나오면 편집기에서 `.claude\settings.local.json`의 그 규칙 줄을 지웁니다. 수정 스킬을 도중에 멈추면 잠시 더한 규칙이 남고, 그중 테스트 폴더 막음은 테스트 스킬이 테스트를 쓰지 못하게 합니다.
  5. 그 단계를 다시 합니다. 베이스라인 커밋 뒤의 3단계는 Claude 창에서 `/feature-tests`(경로 B는 `/tdd`)에 교안의 테스트 프롬프트를 붙여 다시 보냅니다. 테스트 파일은 스킬이 다시 씁니다.

## 6. 복구 패키지 (강사가 나눠 줌)

기본 하네스 · 스킬이나 문제 N을 시간 안에 끝내지 못했을 때 강사에게 복구 패키지(`harness-recovery.zip` · `problem-N-recovery.zip`)를 받아 `module` 폴더(app의 상위 폴더)에 둡니다.
적용 방법은 zip 안의 `README.md`에 있습니다. 복구 패키지는 그 단계의 파일만 바꿉니다.
