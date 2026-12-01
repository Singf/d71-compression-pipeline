# 경량화 파이프라인 수행 기록

- 이름:
- GitHub 저장소 주소:
- 실행 환경: Docker Compose(`local_d71/`), `python:3.12-slim`, JupyterLab 4.6.6, CPU. 합성 평가 자료만 사용
- 구현·검사한 범위 / 미완성 범위: Step 0~6 코드 작성·실행 완료(공개 테스트 14 + 내 경계 테스트 11 = 25 passed). README의 판단 문단 일부(예상과 실제의 해석, 기준 선택)는 작성 중

## 🔀 노트북과 다르게 간 결정

노트북의 기본 흐름을 그대로 따르지 않고 직접 판단해 바꾼 부분입니다. 공개 테스트(`DEFAULT_RULES`, 개수 기준)는 그대로 통과하도록 유지했습니다.

| # | 노트북 | 내가 바꾼 것 | 이유 | 근거 |
| --- | --- | --- | --- | --- |
| 1 | 게이트가 판정을 끝냄 | 게이트는 **최소 자격**, 최종 판단은 **사람**. 검수 보고서(`review_report.py`) 추가 | 기준 근처 후보·특이사항(틀림→맞음, 원본보다 느림 등)은 사람이 봐야 함 | `review_report.txt` |
| 2 | 개수 기준(정답 감소·flip 0개) | **비율 기준**: 정답 감소·요청 실패·한자 0.3%, flip 1% + 최소 허용 개수. 개수 기준 처리도 유지 | 문항 수가 늘어도 같은 기준이 통하도록. 0.3%는 임시값 | `rules.json`, `release_policy.py` |
| 3 | 정답 감소·flip을 한 기준으로 | **기준 7개·묶음 3개**(전제/품질/경량화)로 나누고 사유 앞에 묶음 표시 | 어디서 걸렸는지 바로 보이게 | `review_report.txt` |
| 4 | 요청 실패 0건 | 전체 요청 수가 있으면 비율, **없으면 0건 기준** | 모르는 분모를 유리하게 추정하지 않음(누락을 0으로 채우지 않는 원칙과 같음) | `test_my_boundary.py` (c) |
| 5 | 문항 ID 비교 | **선언 문항 수 검사** 추가, 틀림→맞음(`gains`) 추가 | 양쪽에서 같은 문항이 빠지면 ID 비교로 못 잡음. gains는 판정에 쓰지 않고 보고서에만 | `result_checks.py` |
| 6 | 리허설은 단계별 상태만 | **`확인` 블록(바이트 비교) + 중복 출시 단계 + assert** | 눈으로 비교하지 않아도 증명이 파일에 남게. 하나라도 False면 증거 파일을 쓰지 않음 | `rehearsal_evidence.json` |
| 7 | 경계 테스트 예시 1개 | **11개**(비율 허용 개수 + 요청 실패 분모) | 바꾼 설계는 공개 테스트가 검사하지 않음. 코드를 일부러 6가지로 고장 냈을 때 내 테스트 6/6, 공개 테스트 1/6 감지 | `test_my_boundary.py`, `ci_test.log` |
| 8 | Step 6 `max_flips=1` | **`min_flips=1`** | 비율 기준에서는 `max_flips`가 읽히지 않아 바꿔도 판정이 같음 | `policy_comparison.json` |
| 9 | Step 0 준비 한 줄 명령 | 준비 셀을 **내용으로 찾아 실행**(코드 동일) | LMS 내보내기에서 셀 메타데이터(`lesson_role`)가 빠져 명령이 실패 | — |

## 실행 방법

```bash
cd work_d71
python -m pytest -q test_contracts.py test_my_boundary.py
python release_cli.py --pair cases/pass/pair.json --rules rules.json --check-only
```

## 1. 목표와 이전 코드의 변형

같은 조건에서 잰 원본·경량화 후보 결과만 비교하고, 기준을 통과하고 사람이 승인한 후보만 출시 참조(`current.json`)를 갱신하며, 실패 시 유지·복구하는 파이프라인을 만든다.

| 작성한 함수 | 참고한 교안·Step·함수 | 가져온 동작과 이번에 바꾼 부분 |
| --- | --- | --- |
| compare_results | D66 Step 2 `count_flips()`, D69 1절 `grade()` | flip 계산을 가져오고, 조건 합집합 비교·bool만 허용·문항 ID 일치·**선언 문항 수 검사(추가)**·틀림→맞음(`gains`, 추가)을 넣음 |
| evaluate_gate | D68 1.1 `gate()`·`decide_promotion()` | 기준을 모두 검사해 이유를 모음. **개수 기준 → 비율 기준으로 변경**(개수 기준도 유지해 공개 테스트 통과), 기준 7개·묶음 3개(`checks`) |
| release / rollback | D68 3.3, D66 Step 4 `already_logged()`, D66 Step 6 `rollback()` | 게이트 실패 시 중단, 승인 필수, 같은 release_id면 변경 없음, current→previous 후 갱신. rollback은 MLflow 별칭 대신 파일 복사 |

노트북 원문 대비 추가 변경

- 기준값(`RULES`): 정답 감소·요청 실패·한자 비율 0.3%, 맞음→틀림 1% + 최소 허용 개수(`min_flips`, 기본 0), 가중치 비율 0.45, SLO ttft ≤ 2.0s·gap ≤ 0.1s. 0.3%는 임시값
- 요청 실패: 전체 요청 수가 있으면 비율, 없으면 0건 기준(분모를 유리하게 추정하지 않음)
- 검수용 보고서 `review_report.py` 추가(사람이 최종 검수할 때 읽는 용도, 판정은 하지 않음)
- Step 6: RULES가 비율 기준이라 `max_flips` 대신 `min_flips`를 0→1로 바꿔 비교
- Step 0: LMS 내보내기에서 준비 셀 메타데이터(`lesson_role`)가 빠져 안내된 한 줄 명령이 실패 → 같은 셀을 내용으로 찾아 실행(코드 동일)

## 2. 실행 결과와 스크린샷

### 결과 비교와 게이트

- 실행 전 예상과 실제 결과: (작성 중) 예상 5건 중 정상·질문 조건 차이는 일치, flip·가중치 누락·응답 지연은 예상(통과)과 달리 불통과
- 정답 총수는 같지만 판정이 달라진 문항과 이유: `same_total_flip`은 정답 6→6이지만 Q1 맞음→틀림, Q7 틀림→맞음. 게이트는 flip을 따로 보므로 차단
- 측정 누락을 0으로 처리하면 생길 잘못된 판단: `missing_weight`의 가중치를 0으로 채우면 비율이 0이 되어 기준(≤0.45)을 통과해 버림 → 누락은 차단
- 근거 파일: `work_d71/observations.json`, `work_d71/review_report.txt`
- 스크린샷과 설명: Step 2 검수 보고서. 통과(pass, next_pass)와 불통과 4건의 판정, 묶음별 충족 개수, 사유를 한 화면에서 확인. `same_total_flip`은 정답 수가 같아도 Q1 맞음→틀림으로 차단되고 Q7 틀림→맞음은 특이사항에만 표시됨

![기본 RULES로 6개 사례를 판정한 검수 보고서](screenshots/01-gate.png)

### 실패 전후 상태와 복구

- 실패 전후 current가 유지됐는지: 유지(바이트 비교 true)
- 복구 뒤 어떤 기록과 같아졌는지: 첫 출시(pass) 기록과 같음
- 같은 후보를 다시 실행했을 때 previous가 유지됐는지: 유지(`changed=False`, current·previous 바이트 동일)
- 근거 파일: `work_d71/rehearsal_evidence.json`(확인 5개 모두 true), `work_d71/ci_test.log`
- 스크린샷과 설명: Step 3 리허설. 첫 출시 → 교체 → 같은 후보 중복 출시(changed=false, 변경 없음) → 실패 후보 시도(gate_ok=false, current 그대로) → 복구(current가 첫 출시 ID로 돌아옴) 순서와, 파일을 직접 비교한 확인 5개가 모두 true인 것을 확인

![출시·중복·실패 보존·복구 리허설 결과](screenshots/02-state.png)

### 테스트와 CI 리허설

- 직접 추가한 경계 입력·기대 판정·실제 결과: 1000문항 정답 3개 감소 통과 / 4개 차단, flip 10개 통과 / 11개 차단, 8문항 flip 1개는 min_flips 0 차단 / 1 통과, 요청 실패 분모 없음+1건 차단, 3/1000 통과 / 4/1000 차단 (11개 모두 통과)
- 이 테스트가 찾으려는 오류: 비율→개수 변환(내림·최소 개수)과 요청 실패 분모 처리가 바뀌는 것. 일부러 코드를 6가지로 고장 냈을 때 내 테스트 6/6 감지, 공개 테스트 1/6 감지
- 로컬과 CI에 연결한 명령: 위 "실행 방법"의 두 명령(`.github/workflows/release.yml`)
- 근거 파일: `work_d71/test_my_boundary.py`, `work_d71/ci_test.log`, `work_d71/test_status.json`, `work_d71/ci_rehearsal.json`
- 스크린샷과 설명: Step 4 pytest 결과 25 passed(공개 14 + 내 경계 테스트 11). Step 5 CI 리허설에서 YAML의 두 명령(Regression, Evaluate saved artifacts)이 모두 종료 코드 0이고, pass 자료의 게이트 결과가 ok=true. 원격 GitHub Actions는 실행하지 않은 로컬 리허설임

![pytest 25 passed](screenshots/03-tests.png)

![CI 리허설 두 단계 종료 코드 0](screenshots/04-ci.png)

## 3. 기준 변경과 나의 판단

- 같은 자료에 적용한 원래 기준과 완화한 기준: `min_flips` 0(원래) / 1(완화)
- 판정이 달라진 이유: 6개 사례 중 `same_total_flip`만 불통과→통과. 모델 결과는 같고 기준만 바뀜
- 내가 선택할 기준과 업무상 이유: (작성 중)
- 근거 파일: `work_d71/policy_comparison.json`, `work_d71/review_report_alternate.txt`

## 4. 배포 준비와 한계

- 모델 경로·권한·준비 상태에서 확인할 조건: 버전별 모델 폴더를 읽기 전용으로 연결, 게이트웨이 경유·외부 통신 차단, 준비 확인(헬스·모델 로드·가중치 해시·키 파일·시험 질문 ttft ≤ 2.0s)
- 참조 복구 후 실제 서비스에서 추가로 확인해야 할 일: release_id가 이전 기록과 같은지, 실행 중 이미지 다이제스트·모델 폴더가 이전 버전인지, 이전 서버가 준비 확인을 다시 통과하는지
- 합성 입력·로컬 CI·파일 참조 리허설만으로 확인하지 못한 범위: 실제 모델 품질, GPU 성능, 원격 GitHub Actions 실행, 실제 서버 배포. 8문항은 품질 판단 근거로 부족
- 미완성 부분이나 오류, 원인으로 추정한 내용과 다음 확인: 출시 기록에 가중치 파일 해시가 없음(실제 배포 시 추가 필요), 복구 기록이 한 칸이라 두 단계 전으로 못 돌아감, 가중치 기준 0.45는 실제 장비 메모리로 재설정 필요
- 근거 파일: `work_d71/onprem_deployment.json`

## 제출 전 확인

- [x] 저장한 노트북, 작성 코드와 위 근거 파일을 저장소에 올렸습니다.
- [x] 스크린샷 경로가 맞고 GitHub의 README에서 실제로 표시됩니다.
- [x] 서로 토의한 내용도 제 실행과 근거로 설명했습니다.
- [x] 합성 입력을 실측 결과로 표시하지 않았고 미완성·미수행을 구분했습니다.
- [ ] 평가자가 저장소에 접근할 수 있는지 확인하고 저장소 URL을 제출합니다.
