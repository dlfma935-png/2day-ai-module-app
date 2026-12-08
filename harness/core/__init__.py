"""명령(check · measure · mutate)이 함께 쓰는 부품. 직접 실행하지 않는다.

    contract.py       검증 기준(CONTRACT-N.md)에서 번호 · 문구 · 「바꿀 파일」을 읽는다
    testrun.py        Django 테스트를 돌리고 결과를 검증 기준의 번호로 묶어 보여 준다
    scope.py          [범위]: 베이스라인 태그 뒤 바뀐 파일이 승인한 범위 안인지 git으로 확인한다
    results.py        측정 결과를 JSON으로 저장하고 전후를 비교한다
    harness_check.py  하네스 점검: 권한 규칙 · 계획 폴더 · 스킬 머리말
"""
