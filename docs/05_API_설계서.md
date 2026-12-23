# API 설계서

| 항목 | 내용 |
|---|---|
| 문서 버전 | 0.1 (초안) |
| 작성일 | 2026-12-23 |
| 작성 | 해원 |
| 검토 | 목산, 세환, 채은 |
| 상태 | **초안.** 팀 검토 전이다 |
| 기준 문서 | [요구사항 명세서](02_요구사항_명세서.md) 1.3, [기능 명세서](03_기능_명세서.md) 0.2, [DB 설계서](04_DB_설계서.md) 0.1 |

> 이 문서는 **화면과 서버가 무엇을 주고받는지**, 그리고 **팀원끼리 서로 부르는 함수**를 정한다. 여기서 새로 정한 것은 모두 [제안]이고, 팀이 꼭 봐야 할 것은 8장에 모았다. 예시의 이름과 숫자는 모두 지어낸 것이다.

## 1. 큰 결정

| 결정 | 고른 것 | 이유 |
|---|---|---|
| 방식 | REST와 JSON, 주소는 `/api`로 시작 | FastAPI의 기본 방식이고, `/docs`에 문서가 자동으로 생긴다 |
| 화면과 타입 맞추기 | FastAPI가 만든 OpenAPI 파일에서 TypeScript 타입을 자동으로 만든다 | 서버가 바뀌면 화면 코드에서 바로 오류가 난다. 손으로 맞추지 않는다 |
| 로그인 | 쿠키 (`HttpOnly`, `Secure`, `SameSite=Lax`) | 화면 코드가 로그인 값을 읽을 수 없어 훔치기 어렵다 |
| 버튼을 정하는 곳 | 서버가 `allowed_actions`로 알려 준다 | 상태와 권한 규칙을 서버 한 곳에만 둔다. 화면은 받은 대로 버튼만 보여 준다 |
| 동시에 처리하기 | 바꾸는 요청에 `version`을 함께 보낸다 | 먼저 한 것만 반영한다 (F-00-06) |
| 오류 모양 | 모든 API가 같은 모양 (RFC 9457) | 화면이 오류를 한 곳에서 처리한다 |

## 2. 공통 규칙

### 2.1 주고받는 값

| 종류 | 규칙 | 예 |
|---|---|---|
| 이름 | 영어 소문자와 밑줄. DB 컬럼과 같은 이름을 쓴다 | `increase_amount` |
| 날짜 | `YYYY-MM-DD` | `2026-11-20` |
| 시각 | UTC. 화면에서 한국 시각으로 바꾼다 | `2026-11-20T00:12:00Z` |
| 비용 | 숫자. 소수 둘째 자리까지. 계산은 서버에서만 한다 | `1284` |
| 비율 | 숫자. 30%는 0.3이다. 화면에서 %로 바꾼다 | `0.601` |
| 상태와 종류 | DB의 영어 코드. 한국어는 화면 코드 한 곳에서 바꾼다 | `approval_wait` |
| 없는 값 | 칸을 빼지 않고 `null`로 보낸다 | `"team": null` |

- 목록은 `page`(1부터)와 `size`(기본 20, 최대 100)를 받고, `items`, `total`, `page`, `size`를 돌려준다.
- **`account_id`와 `resource_id`는 어떤 응답에도 넣지 않는다.** 이 값을 보여 줄 화면이 없다. 자동 테스트로 확인한다 (NR-SEC-03).
- 기준일보다 뒤 날짜를 물으면 거절한다 (F-00-07).

### 2.2 오류

```json
{
  "status": 409,
  "code": "already_handled",
  "detail": "이미 처리된 요청서입니다.",
  "fields": []
}
```

화면은 `detail`을 그대로 보여 주고, `code`로 다음에 할 일을 정한다. 칸이 잘못됐으면 `fields`에 `{"field": "due_days", "message": "1일부터 30일까지 고를 수 있습니다."}`처럼 담는다.

| HTTP | `code` | 언제 | 문구 |
|---|---|---|---|
| 401 | `login_failed` | 이메일이나 비밀번호가 틀림 | 이메일 또는 비밀번호가 맞지 않습니다. |
| 401 | `login_required` | 로그인하지 않았거나 8시간이 지남 | 로그인 시간이 지났습니다. 다시 로그인해 주십시오. |
| 429 | `login_locked` | 5번 틀림 | 5분 뒤에 다시 시도해 주십시오. |
| 403 | `forbidden` | 역할에 없는 일 | 이 화면을 볼 권한이 없습니다. |
| 403 | `own_request` | 자기가 쓴 요청서를 승인 | 직접 쓴 요청서는 승인할 수 없습니다. |
| 404 | `not_found` | 없는 항목. 받는 팀이 다른 팀 것이나 승인 전 요청서를 열 때도 같다 | 삭제되었거나 없는 항목입니다. |
| 409 | `already_handled` | `version`이나 상태가 그새 바뀜 | 이미 처리된 요청서입니다. |
| 409 | `last_date` | 마지막 날에 "다음 날"을 누름 | 데이터의 마지막 날입니다. |
| 409 | `busy` | 같은 일을 이미 하고 있음 | 이미 실행하고 있습니다. 잠시 기다려 주십시오. |
| 422 | `invalid_input` | 빈칸, 범위 밖의 값 | 칸마다 `fields`의 문구 |
| 500 | `detection_failed` | 탐지가 실패함 | 탐지에 실패해 기준일을 넘기지 않았습니다. |
| 500 | `server_error` | 그 밖의 오류 | 잠시 문제가 생겼습니다. 다시 시도해 주십시오. |
| 503 | `llm_failed` | LLM이 실패하거나 1분을 넘김 | 쓰임마다 기능 명세서의 문구 |
| 503 | `llm_disabled` | AI를 꺼 둠 | AI를 사용하지 않는 상태입니다. |

오류 응답과 로그에는 원본 값, 비밀번호, 쿠키를 넣지 않는다.

### 2.3 보안

- 로그인과 상태 확인(`/api/health`)을 뺀 모든 API는 로그인이 필요하다. 권한은 API마다 서버가 확인한다.
- 값을 바꾸는 요청은 우리 서비스 주소에서 온 것만 받는다. 브라우저가 보내는 `Origin`을 확인한다.
- 배포할 때 화면과 API를 같은 주소에 둔다. 다른 주소를 허용하는 설정(CORS)은 넣지 않는다.
- `/docs`는 개발할 때만 켠다.

### 2.4 `allowed_actions`

건과 요청서를 돌려주는 응답에는 **지금 로그인한 사람이 할 수 있는 일**이 들어 있다. 기능 명세서 7장의 표와 같다.

| 코드 | 버튼 | 누가 | 상태가 바뀌는 방향 |
|---|---|---|---|
| `open` | (건 열기) | 작성자 | `new` → `checked` |
| `investigate` | 원인 조사, 다시 조사 | 작성자 | 바뀌지 않는다 |
| `write_request` | 요청서 쓰기, 새로 요청 | 작성자 | `checked` `done_reply` `unable_reply` `canceled` → `drafting`. 담당 팀을 모르면 `checked` → `team_wait` |
| `set_team` | 팀 지정 | 관리자 | `team_wait` → `checked` |
| `save` | 저장 | 작성자 | 바뀌지 않는다 (`drafting`에서만) |
| `submit` | 승인 요청 | 작성자 | `drafting` → `approval_wait` |
| `withdraw` | 거둬들이기 | 작성자 | `approval_wait` → `drafting` |
| `approve` | 승인 | 승인자 | `approval_wait` → `delivered` |
| `reject` | 반려 | 승인자 | `approval_wait` → `rejected` |
| `approver_edit` | 문구 고치기 | 승인자 | `approval_wait` → `author_check` |
| `agree` | 동의합니다 | 작성자 | `author_check` → `approval_wait` |
| `revise` | 다시 고칩니다, 고쳐 쓰기 | 작성자 | `author_check` `rejected` → `drafting` |
| `start` | 처리 시작 | 받는 팀 | `delivered` → `in_progress` |
| `complete` | 완료 | 받는 팀 | `delivered` `in_progress` → `done_reply` |
| `unable` | 처리 불가 | 받는 팀 | `delivered` `in_progress` → `unable_reply` |
| `cancel` | 취소 | 그 요청서를 쓴 작성자 | `delivered` `in_progress` → `canceled` |
| `close` | 확인하고 닫기 | 작성자 | `done_reply` `unable_reply` → `closed` |
| `dismiss` | 이상 아님으로 닫기 | 작성자 | 전달되기 전 모든 상태, `unable_reply` `canceled` → `dismissed` |

이 표는 `change_status` 함수 안에 표 하나로 넣는다. 다른 곳에 상태 규칙을 또 쓰지 않는다.

## 3. API 목록

**단계**는 만드는 순서다(분석서 7장). 1단계를 먼저 끝낸다. **누가**에 없는 역할이 부르면 403이다.

### 3.1 계정과 공통

| 방법 | 주소 | 하는 일 | 누가 | 기능 | 담당 | 단계 |
|---|---|---|---|---|---|---|
| POST | `/api/auth/login` | 로그인. 쿠키를 준다 | 모두 | F-01-01 | 채은 | 1 |
| POST | `/api/auth/logout` | 로그아웃. 바로 끊는다 | 모두 | F-01-02 | 채은 | 1 |
| GET | `/api/me` | 내 정보와 위쪽 표시에 쓰는 값 | 모두 | F-00-01 | 채은 | 1 |
| PATCH | `/api/me` | 화면 모드 저장 | 모두 | F-14-04 | 해원 | 2 |
| GET | `/api/teams` | 팀 이름 목록 | 모두 | F-04-02, F-10-04 | 채은 | 1 |
| GET | `/api/health` | 서버와 DB가 살아 있는지 | 로그인 없이 | 배포 확인용 | 해원 | 1 |

**임시 로그인:** 로그인이 끝나기 전에는 `POST /api/dev/login`에 역할만 보내면 들어간다. 개발 환경에서만 이 주소를 등록하고, 배포한 서버에서 404인지 자동 테스트로 확인한다.

### 3.2 홈과 알림

| 방법 | 주소 | 하는 일 | 누가 | 기능 | 담당 | 단계 |
|---|---|---|---|---|---|---|
| GET | `/api/home` | 역할에 맞는 할 일과 브리핑. 받는 팀에게는 브리핑 대신 우리 팀의 최근 7일 비용 | 모두 | F-02-01, F-02-02 | 세환 | 1, 브리핑은 2 |
| GET | `/api/city` | 비용 도시와 날짜 눈금자에 쓰는 14일치 값 | 작성자, 승인자, 관리자 | F-02-03 | 해원 | 권장 |
| GET | `/api/notifications` | 알림 목록. 읽지 않은 것 먼저 | 모두 | F-03-01 | 세환 | 1 |
| GET | `/api/notifications/unread-count` | 읽지 않은 수. 화면이 1분마다 부른다 | 모두 | F-03-03 | 세환 | 1 |
| POST | `/api/notifications/{id}/read` | 읽음으로 바꾼다 | 모두 | F-03-01 | 세환 | 1 |
| POST | `/api/notifications/read-all` | 모두 읽음 | 모두 | F-03-02 | 세환 | 1 |

### 3.3 건

| 방법 | 주소 | 하는 일 | 누가 | 기능 | 담당 | 단계 |
|---|---|---|---|---|---|---|
| GET | `/api/cases` | 건 목록. 거르기와 찾기 | 작성자, 승인자, 관리자 | F-04-01, F-04-02, F-10-03 | 세환 | 1 |
| GET | `/api/cases/closed-file` | 닫은 건을 엑셀에서 열 수 있는 표 파일로 받기 | 작성자, 관리자 | F-04-03 | 해원 | 1 |
| GET | `/api/cases/{id}` | 건 상세: 숫자, 추이, 팀별 몫, 조사 결과 | 작성자, 승인자, 관리자 | F-05-01, F-05-03 | 세환 | 1 |
| POST | `/api/cases/{id}/open` | 처음 연 것을 남긴다. 여러 번 불러도 된다 | 작성자 | F-05-01 | 세환 | 1 |
| POST | `/api/cases/{id}/investigations` | 원인 조사 시작. 바로 202로 답하고 뒤에서 한다 | 작성자 | F-05-02 | 세환 | 1 |
| GET | `/api/cases/{id}/investigations/latest` | 조사 상태와 결과. 조사 중이면 3초마다 부른다 | 작성자, 승인자, 관리자 | F-05-02 | 세환 | 1 |
| POST | `/api/cases/{id}/dismiss` | 이상 아님으로 닫기 | 작성자 | F-05-05 | 해원 | 1 |
| GET | `/api/cases/{id}/events` | 이력 | 작성자, 승인자, 관리자 | F-05-06 | 채은 | 1 |
| GET | `/api/cases/{id}/tag-suggestions` | 태그 추천과 확신도 | 작성자, 관리자 | F-10-02 | 해원 | 1 |
| POST | `/api/cases/{id}/team` | 담당 팀 지정 | 관리자 | F-10-04 | 목산 | 1 |
| POST | `/api/cases/{id}/requests` | 요청서 쓰기 또는 새로 요청 | 작성자 | F-05-04, F-06-10 | 채은 | 1 |

- 건을 **여는 일은 `GET`과 나눈다.** 읽기만 해도 상태가 바뀌면, 화면이 다시 불러올 때마다 이력이 잘못 남을 수 있다.
- `GET /api/cases`가 받는 조건: `state`(`open` 기본, `closed`, `all`), `status`, `grade`, `kind`, `team_id`, `found_date`, `q`(프로젝트 이름), `sort`(`grade` 기본, `oldest`). 관리자의 팀 지정 목록은 `status=team_wait&sort=oldest`로 부른다.
- 담당 팀을 모르는 건에서 `requests`를 부르면 요청서를 만들지 않고 `{"request_id": null, "status": "team_wait"}`을 돌려준다.

### 3.4 요청서

| 방법 | 주소 | 하는 일 | 누가 | 기능 | 담당 | 단계 |
|---|---|---|---|---|---|---|
| GET | `/api/requests` | 요청서 목록. 승인함과 받은 요청서도 이 주소를 쓴다 | 모두 | F-07-01, F-08-01 | 채은 | 1 |
| GET | `/api/requests/{id}` | 요청서 내용, 모든 버전, 회신 | 모두 | F-06-06, F-06-11, F-07-01, F-08-01 | 채은 | 1 |
| POST | `/api/requests/{id}/draft` | AI 초안 받기. 끝날 때까지 기다린다 (최대 1분) | 작성자 | F-06-01 | 세환 | 1 |
| POST | `/api/requests/{id}/versions` | 고친 글 저장. 처리 기한도 함께 보낸다 | 작성자 | F-06-02, F-06-03 | 채은 | 1 |
| POST | `/api/requests/{id}/submit` | 승인 요청 | 작성자 | F-06-04 | 채은 | 1 |
| POST | `/api/requests/{id}/withdraw` | 거둬들이기 | 작성자 | F-06-05 | 채은 | 1 |
| POST | `/api/requests/{id}/agree` | 승인자가 고친 글에 동의 | 작성자 | F-06-06 | 채은 | 1 |
| POST | `/api/requests/{id}/revise` | 다시 고치기, 반려된 것 고쳐 쓰기 | 작성자 | F-06-06, F-06-07 | 채은 | 1 |
| POST | `/api/requests/{id}/cancel` | 이유를 적어 취소 | 작성자 | F-06-08 | 채은 | 1 |
| POST | `/api/requests/{id}/close` | 회신을 확인하고 닫기 | 작성자 | F-06-09 | 채은 | 1 |
| POST | `/api/requests/{id}/approve` | 승인하고 바로 전달 | 승인자 | F-07-02 | 채은 | 1 |
| POST | `/api/requests/{id}/reject` | 이유를 적어 반려 | 승인자 | F-07-03 | 채은 | 1 |
| POST | `/api/requests/{id}/approver-edit` | 문장 고치기. 숫자, 팀, 기한은 받지 않는다 | 승인자 | F-07-04 | 채은 | 1 |
| POST | `/api/requests/{id}/start` | 처리 시작 | 받는 팀 | F-08-02 | 채은 | 1 |
| POST | `/api/requests/{id}/complete` | 한 일을 적어 완료 | 받는 팀 | F-08-03 | 채은 | 1 |
| POST | `/api/requests/{id}/unable` | 이유를 적어 처리 불가 | 받는 팀 | F-08-04 | 채은 | 1 |

- `GET /api/requests`는 **부르는 사람에 따라 범위가 저절로 좁아진다.** 받는 팀은 자기 팀이 받은 것 가운데 전달된 것만 나온다. 화면이 조건을 빠뜨려도 새지 않는다.
- 승인함은 `status=approval_wait,author_check&sort=oldest`, 받은 요청서는 `sort=due`로 부른다.
- 상태를 바꾸는 API는 모두 `{"version": 7}`을 받는다. 이유나 한 일은 `reason`에 담는다. 성공하면 바뀐 요청서를 통째로 돌려준다.
- 위의 상태 변경 API는 모양이 모두 같다. 채은이 `change_status`를 먼저 만들면 나머지는 짧게 끝난다.
- 처리 기한의 범위 확인과 `due_date` 계산은 해원이 함수로 만들고, 채은의 저장과 승인 API가 부른다 (RQ-FLOW-10).

### 3.5 비용, 태그, 보고서

| 방법 | 주소 | 하는 일 | 누가 | 기능 | 담당 | 단계 |
|---|---|---|---|---|---|---|
| GET | `/api/costs/daily` | `date`의 비용과 전날, 7일 전 비용 | 모두 | F-09-01, F-09-03 | 목산 | 1 |
| GET | `/api/costs/compare` | 두 기간의 팀별, 서비스별 비용과 차이 | 모두 | F-09-02, F-09-03 | 목산 | 1 |
| GET | `/api/tags/compliance` | 최근 28일의 태그 준수율과 프로젝트별 태그 없는 비용 | 작성자, 관리자 | F-10-01 | 목산 | 1 |
| GET | `/api/reports/{month}` | 월간 보고서. `month`는 `2026-11` | 모두 | F-13-01 | 목산 | 1 |
| POST | `/api/reports/{month}/summary` | AI 요약 다시 만들기. 끝날 때까지 기다린다 | 작성자 | F-13-02 | 목산 | 2 |

- 받는 팀에게는 다른 팀의 합계만 주고 `children`(프로젝트와 서비스)은 `null`로 준다. 월간 보고서에서는 팀별 합계만 주고 나머지 칸은 `null`이다.
- `GET /api/costs/compare`는 `a_from`, `a_to`, `b_from`, `b_to`를 받는다. 비우면 이번 달과 지난달의 같은 날까지다. 날짜 수가 다르면 막지 않고 `different_length: true`를 준다.

### 3.6 데이터 관리와 AI 기록

| 방법 | 주소 | 하는 일 | 누가 | 기능 | 담당 | 단계 |
|---|---|---|---|---|---|---|
| GET | `/api/data/status` | 적재 결과, 품질 점검, 두 파일 비교, 마지막 탐지 | 관리자 | F-11-01 | 목산 | 1 |
| POST | `/api/base-date/next` | 다음 날로 넘기고 탐지. 실패한 탐지의 "다시 실행"도 이것을 부른다 | 관리자 | F-11-02, F-11-04 | 해원 | 1 |
| POST | `/api/base-date/reset` | 처음 상태로 되돌리기. 가상 데이터에서만 된다 | 관리자 | F-11-03 | 해원 | 1 |
| GET | `/api/llm-calls` | AI 호출 기록 목록 | 관리자 | F-12-01 | 세환 | 1 |
| GET | `/api/llm-calls/{id}` | 보낸 글과 받은 글 | 관리자 | F-12-01 | 세환 | 1 |
| GET | `/api/llm-usage` | 날짜별 호출 수, 토큰, 비용 합계 | 관리자 | F-12-02 | 세환 | 1 |

- `POST /api/base-date/next`는 화면이 보고 있던 기준일을 `{"base_date": "2026-11-20"}`으로 보낸다. 그새 바뀌었으면 409다. 두 번 눌러도 이틀이 넘어가지 않는다.
- 탐지에 실패하면 기준일이 그대로이므로 "다시 실행"은 "다음 날"과 같은 일이다. 그래서 API를 따로 두지 않는다.

### 3.7 설정

| 방법 | 주소 | 하는 일 | 누가 | 기능 | 담당 | 단계 |
|---|---|---|---|---|---|---|
| GET | `/api/settings` | 지금 값, 기본값, 범위, 변경 이력 | 작성자 | F-14-01, F-14-03 | 해원 | 2 |
| PUT | `/api/settings` | 공용 설정 저장 | 작성자 | F-14-01 | 해원 | 2 |
| POST | `/api/settings/preview` | 새 기준의 최근 28일 건수를 지금 기준과 나란히. 저장하지 않는다 | 작성자 | F-14-02 | 해원 | 2 |
| POST | `/api/settings/reset` | 기본값으로 되돌리기. 이력에 남는다 | 작성자 | F-14-03 | 해원 | 2 |

## 4. 자세한 모양

여러 사람이 함께 쓰는 것만 적는다. 나머지는 담당이 만들면서 정하고 `/docs`로 공유한다.

### 4.1 `GET /api/me`

```json
{
  "user": {"id": 1, "name": "김작성", "role": "writer", "team": null, "theme": "system"},
  "app": {
    "data_kind": "synthetic", "base_date": "2026-11-20",
    "is_last_date": false, "llm_enabled": true
  }
}
```

모든 화면이 처음에 한 번 부른다. 메뉴는 `role`로 정한다.

### 4.2 `GET /api/home`

```json
{
  "todos": [
    {"code": "unopened_warning", "count": 1, "link": "/cases?grade=warning&status=new"},
    {"code": "rejected", "count": 1, "link": "/requests?status=rejected"}
  ],
  "briefing": [
    {"rank_no": 1, "case_id": 12, "project_id": "결제", "service": "Compute", "grade": "warning",
     "increase_amount": 482, "increase_rate": 0.601, "reason": "리소스가 12개에서 19개로 늘었습니다."}
  ],
  "team_cost": null
}
```

`code`는 `unopened_warning` `rejected` `edited` `replied` `overdue` `approval_wait` `new_request` `in_progress` `team_wait` `detection_failed`다. 건수가 0이어도 보낸다.

### 4.3 `GET /api/cases/{id}`

```json
{
  "id": 12, "version": 3, "kind": "increase", "grade": "warning", "status": "checked",
  "project_id": "결제", "service": "Compute", "sku": null,
  "team": {"id": 2, "name": "결제팀"}, "team_source": "tag",
  "found_date": "2026-11-20", "is_declining": false,
  "numbers": {
    "result_code": "normal",
    "recent_cost": 1284, "baseline_cost": 802, "increase_amount": 482, "increase_rate": 0.601,
    "share": 0.421, "expected_cost": 802, "expected_low": 724, "expected_high": 880,
    "usage_ratio": null, "cost_ratio": null
  },
  "criteria": {"rate": 0.5, "share": 0.1, "cost_limit": null},
  "trend": [
    {"date": "2026-11-19", "recent_cost": 1144, "expected_low": 724, "expected_high": 880},
    {"date": "2026-11-20", "recent_cost": 1284, "expected_low": 724, "expected_high": 880}
  ],
  "shares": [{"team": {"id": 2, "name": "결제팀"}, "increase_amount": 482}],
  "investigation": {"status": "done"},
  "current_request_id": null,
  "allowed_actions": ["investigate", "write_request", "dismiss"]
}
```

- `trend`는 최근 35일이다. 날마다 그날까지 7일의 비용을 담는다. 탐지 결과가 없는 날은 `expected_low`와 `expected_high`가 `null`이다 (8장 A-2).
- `investigation`에는 4.4와 같은 모양이 들어간다. 위에서는 줄여 적었다.

### 4.4 조사 결과

```json
{
  "status": "done", "cause_code": "new_resource",
  "summary": "새 리소스가 추가되었습니다.",
  "evidence": [
    {
      "order_no": 1, "sentence": "리소스가 12개에서 19개로 늘었습니다.",
      "query_name": "resource_count",
      "table": {
        "columns": ["날짜", "리소스 수"],
        "rows": [["2026-11-16", 12], ["2026-11-20", 19]]
      }
    }
  ],
  "check_points": ["새 배포나 행사가 있었는지 확인해 주십시오."],
  "base_date": "2026-11-20", "finished_at": "2026-11-20T00:01:00Z"
}
```

- `status`는 `none`(조사 전) `running` `done` `held` `failed` `disabled`(AI를 꺼 둠)다. `none`과 `disabled`는 DB에 저장하지 않고 서버가 만들어 준다.
- `table`이 조회마다 같은 모양이라, 화면은 표 하나로 모든 근거를 보여 준다.

### 4.5 `GET /api/requests/{id}`

```json
{
  "id": 31, "case_id": 12, "request_no": 1, "version": 5, "status": "drafting",
  "title": "결제 Compute 비용 증가 확인 요청",
  "author": {"id": 1, "name": "김작성"}, "approver": null,
  "team": {"id": 2, "name": "결제팀"},
  "base_date": "2026-11-20", "period_from": "2026-11-14", "period_to": "2026-11-20",
  "numbers": {"recent_cost": 1284, "baseline_cost": 802, "increase_amount": 482, "increase_rate": 0.601},
  "other_shares": null,
  "due_days": 7, "delivered_date": null, "due_date": null, "is_overdue": false,
  "waiting_since": null, "reject_reason": null, "reply_note": null,
  "versions": [
    {"version_no": 1, "written_by": "ai", "user_name": null,
     "cause_text": "새 리소스가 추가되어 비용이 늘었습니다.", "actual_reason": null,
     "action_text": "새 리소스를 계속 써야 하는지 확인해 주십시오.",
     "created_at": "2026-11-20T00:20:00Z"}
  ],
  "number_warnings": [],
  "allowed_actions": ["save", "submit", "dismiss"]
}
```

- `versions`의 마지막이 지금 글이다. 버전 보기와 나란히 보기에 API를 따로 부르지 않는다.
- `version`은 동시에 처리하는 것을 막는 번호이고, `version_no`는 글의 번호다. 글을 저장해도 `version`이 1 늘어난다.
- `number_warnings`에는 글에 있지만 계산한 값에는 없는 숫자가 들어간다. 저장은 막지 않는다 (RQ-AI-03).
- 받는 팀에게는 `versions`에 마지막 글 하나만 준다.

### 4.6 `GET /api/costs/daily`

```json
{
  "date": "2026-11-20", "previous_date": "2026-11-19", "week_ago_date": "2026-11-13",
  "total": {"cost": 1466, "previous": 1479, "week_ago": 1209},
  "teams": [
    {"team": {"id": 2, "name": "결제팀"}, "cost": 383, "previous": 392, "week_ago": 238,
     "children": [
       {"project_id": "결제", "service": "Compute", "cost": 261, "previous": 270, "week_ago": 121}
     ]}
  ]
}
```

위에서는 `children`을 하나만 적었다. 그날 기록이 없으면 비용이 0이 아니라 `null`이다. 태그가 없는 비용은 `team`이 `null`인 줄로 나온다.

### 4.7 `POST /api/base-date/next`

```json
{"base_date": "2026-11-21", "new_warnings": 1, "new_cautions": 3, "used_fallback": false}
```

## 5. 팀원끼리 부르는 함수

DB 설계서 6.3의 함수다. **아래 이름과 입력을 먼저 맞추면, 안쪽이 완성되지 않아도 서로 기다리지 않는다.** 먼저 정해진 값을 돌려주는 빈 함수를 올리고 나중에 채운다.

### 5.1 함께 쓰는 함수

```python
# 채은
def change_status(db, *, case_id, action, actor, version, reason=None) -> Case
def add_event(db, *, case_id, event_type, base_date, actor=None, reason=None) -> None
def require_role(*roles) -> User          # API마다 권한 확인

# 세환
def notify(db, *, kind, base_date, case_id=None, count=None, visible_at=None) -> int
def call_llm(*, purpose, prompt, allowed_numbers, output_model, case_id=None, user_id=None) -> LlmResult

# 해원
def get_settings(db) -> Settings
def get_base_date(db) -> date
```

| 함수 | 지키는 것 |
|---|---|
| `change_status` | 2.4의 표로 상태와 권한을 확인한다. `cases`를 바꾸고, `case_events`에 남기고, 명세서 3장의 표대로 `notify`까지 부른다. 부르는 사람이 알림을 잊을 일이 없다 |
| `add_event` | 상태가 바뀌지 않는 일(찾음, 등급이 오름)을 이력에 남긴다 |
| `notify` | 받을 사람을 `kind`로 찾는다. 같은 알림이 이미 있으면 아무 일도 하지 않는다. 새로 넣은 수를 돌려준다 |
| `call_llm` | 보내기 전에 두 민감 ID가 있는지 확인한다. 숫자가 다르면 한 번 다시 부른다. 1분이 지나면 `LlmFailed`, 꺼 두었으면 `LlmDisabled`를 낸다. 호출 기록은 앞의 일이 취소돼도 남긴다 |

**저장을 끝내는 곳(commit)은 API 쪽 한 곳이다.** 위 함수는 `db`를 받아 쓰기만 하고 끝내지 않는다. 그래야 중간에 실패하면 모두 되돌릴 수 있다. `call_llm`만 예외로 기록을 따로 저장한다.

### 5.2 기준일이 넘어갈 때

해원이 `run_next_day`를 만들고, 나머지는 자기 함수를 제공한다. 순서는 기능 명세서 6장과 같다.

| 순서 | 함수 | 만드는 사람 | 실패하면 |
|---|---|---|---|
| 1 | `detect(db, base_date)` 탐지 (F-20-02) | 해원 | 모두 되돌린다 |
| 2 | `update_cases(db, run_id)` 건 만들기 (F-20-03) | 해원 | 모두 되돌린다 |
| 3 | `send_case_alerts(db, run_id)` 경고와 주의 알림 (F-20-04) | 세환 | 모두 되돌린다 |
| 4 | `send_reminders(db, base_date)` 재알림과 기한 (F-20-05, 2단계) | 해원 | 모두 되돌린다 |
| 5 | 기준일을 넘기고 저장을 끝낸다. **여기서 화면에 답한다** | 해원 | 모두 되돌린다 |
| 6 | `investigate_warnings(base_date)` 자동 조사 (F-20-06) | 세환 | 그 건만 실패로 남긴다 |
| 7 | `make_briefing(base_date)` 브리핑 (F-20-07, 2단계) | 세환 | 이유 없이 3건만 남긴다 |
| 8 | `make_monthly_summary(month)` 월간 요약 (F-20-08, 2단계) | 목산 | 이전 요약을 그대로 둔다 |

- 6~8은 화면에 답한 뒤 서버 안에서 이어서 한다.
- 동시에 두 번 돌지 않게 DB 잠금을 건다. 이미 돌고 있으면 `busy`다.
- 탐지가 실패했다는 기록(`detection_runs`)과 관리자 알림(`system_failed`)은 되돌린 뒤 따로 저장한다. 함께 되돌리면 실패한 흔적이 사라진다.
- 서버가 조사 중에 꺼지면 `running`이 남는다. 서버를 켤 때 2분 넘은 `running`을 `failed`로 바꾼다.

### 5.3 명령어

| 명령 | 하는 일 | 담당 | 기능 |
|---|---|---|---|
| `python -m app.cli make-sample` | 가상 데이터 만들기 | 목산 | F-20-01 |
| `python -m app.cli load` | 점검하고 적재하기. 경로는 환경변수로 받는다 | 목산 | F-20-01 |
| `python -m app.cli next-day` | 다음 날로 넘기고 탐지. 서버의 예약 실행이 매일 오전 6시에 부른다 | 해원 | F-20-02 |
| `python -m app.cli backfill` | 시작일 이전을 미리 탐지 | 해원 | F-20-02 |

제공 데이터로 `load`를 실행하는 것은 해원의 PC에서만 한다. 화면에는 줄 수만 찍고 값은 찍지 않는다.

## 6. 코드 폴더 (NR-ARCH-01)

기능마다 폴더를 나누고, 그 안에서 세 계층을 나눈다. 한 사람이 자기 폴더만 고치므로 충돌이 적다.

```text
backend/app/
  common/     설정, DB 연결, 오류, 권한 (모두 함께)
  auth/       채은        requests/   채은
  cases/      세환        notices/    세환        ai/   세환
  costs/      목산        tags/       목산        data/ 목산        reports/ 목산
  detection/  해원        settings/   해원        clock/ 해원 (기준일)
frontend/src/
  components/ 공통 부품 (해원)
  features/   위와 같은 이름으로 나눈다
```

| 파일 | 하는 일 | 하지 않는 일 |
|---|---|---|
| `router.py` | 주소, 입력 확인, 권한, commit | 계산, DB 조회 |
| `service.py` | 업무 규칙과 계산 | HTTP, SQL |
| `repository.py` | DB에서 읽고 쓰기 | 업무 판단 |

## 7. API가 따로 필요 없는 기능

| 기능 | 처리하는 곳 |
|---|---|
| F-00-02 아래쪽 안내, F-00-04 휴대폰 화면, F-00-05 한 번 더 묻기, F-00-08 저장하지 않고 나가기 | 화면 |
| F-00-03 네 가지 상태 | 화면. 오류와 권한 없음은 2.2의 `code`로 구분한다 |
| F-00-06 동시에 처리했을 때 | 모든 상태 변경 API의 `version` |
| F-00-07 기준일 뒤의 비용 숨기기 | 비용을 읽는 `repository.py`. 기준일을 꼭 넘겨야 읽을 수 있게 만든다 |

## 8. 정할 것

모두 추천대로 시작할 수 있다. 다른 의견이 있으면 PR에 적는다.

| 번호 | 정할 것 | 추천 | 누가 |
|---|---|---|---|
| A-1 | "요청서" 메뉴를 누르면 나오는 **목록이 기능 명세서에 없다** | S-06에 목록을 더한다(F-06-12). 상태로 거르고 최근에 바뀐 순서로 보여 준다. API는 3.4의 목록을 그대로 쓴다 | 채은 |
| A-2 | 건 상세의 5주 그래프에는 35일치 예상 범위가 필요한데, DB 설계서 B-4는 28일만 미리 계산한다 | 35일로 늘린다. 시연 첫날에도 그래프가 비지 않는다. 가상 데이터는 시작일 앞에 70일 넘게 필요하다 | 해원, 목산 |
| A-3 | 매일 오전 6시에 기준일이 저절로 넘어가면 **시연 서버의 날짜가 발표 전에 바뀐다** | 환경변수 `AUTO_NEXT_DAY`로 켜고 끈다. 시연 서버에서는 끄고 "다음 날" 버튼을 쓴다. 켰을 때 동작하는 것은 테스트로 보여 준다 | 해원 |
| A-4 | 오래 걸리는 AI 작업의 방식 | 원인 조사는 뒤에서 하고 화면이 3초마다 확인한다. 초안과 월간 요약은 끝날 때까지 기다린다. 작업 전용 서버는 이 규모에 필요 없어 두지 않는다 | 세환, 목산 |
| A-5 | 받는 팀이 다른 팀의 요청서 주소를 열 때 | 403이 아니라 404로 답한다. 403이면 승인 전 요청서가 있다는 사실이 드러난다 | 채은 |
| A-6 | 받는 팀이 기간 비교를 서비스별로 볼 때 | 자기 팀 비용만 서비스별로 나눠 준다. 전체를 주면 다른 팀의 자세한 비용이 드러난다 | 목산 |

## 9. 테스트할 것 (NR-TEST-01)

| 테스트 | 확인하는 것 | 담당 |
|---|---|---|
| 상태 | 2.4의 표에 있는 이동은 모두 되고, 없는 이동은 모두 거절된다 | 채은 |
| 권한 | 3장의 모든 API를 네 역할로 불러 표와 같은지 본다 | 채은 |
| 새는 값 | 받는 팀의 응답에 다른 팀의 자세한 비용이 없다. 모든 응답에 두 민감 ID가 없다 | 목산, 채은 |
| 동시에 처리 | 같은 `version`으로 두 번 승인하면 한 번만 된다 | 채은 |
| 다음 날 | 두 번 눌러도 하루만 넘어간다. 중간에 실패하면 건, 알림, 기준일이 모두 그대로다 | 해원 |
| AI | 가짜 LLM으로 성공, 실패, 시간 초과, 틀린 숫자, 꺼짐을 확인한다 | 세환 |
| 전체 흐름 | 기능 명세서 2장의 첫째 날을 API만으로 처음부터 끝까지 해 본다 | 해원 |

## 변경 이력

| 버전 | 날짜 | 내용 |
|---|---|---|
| 0.1 | 2026-12-23 | 초안 작성 |
