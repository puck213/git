# C&C 오픈세션 알림 프로젝트

저장소에 보관된 `collected.json`의 최신 KBO 한국시리즈 경기 결과를 Discord Webhook으로 알립니다. GitHub Actions는 수동 실행만 지원하며, 실행할 때 수집처에 다시 접속하지 않습니다.

## 수집처

- 대상: KBO 경기 결과
- 출처: [한국어 위키백과 2026년 한국시리즈](https://ko.wikipedia.org/wiki/2026%EB%85%84_%ED%95%9C%EA%B5%AD%EC%8B%9C%EB%A6%AC%EC%A6%88)
- 라이선스: CC BY-SA 4.0
- 한계: 위키 데이터는 공식 기록과 별도로 대조하지 않았습니다.

## 로컬 실행

Python 3.12 이상에서 별도 패키지 설치 없이 미리보기를 실행할 수 있습니다.

```bash
python discord_bot.py
```

실제 전송은 `DISCORD_WEBHOOK_URL` 환경 변수를 실습 자료의 안내대로 설정한 뒤 아래처럼 명시적으로 요청합니다. 웹후크 URL을 코드나 저장소 파일에 입력하지 마세요.

```bash
python discord_bot.py --send
```

Windows PowerShell의 현재 터미널이 새 환경 변수를 읽지 못하면 터미널을 새로 열어 실행하세요.

## GitHub Actions 수동 실행

1. 변경 사항을 Commit하고 GitHub 저장소의 기본 브랜치로 Push합니다. `workflow_dispatch` 버튼을 사용하려면 워크플로 파일이 기본 브랜치에 있어야 합니다.
2. 저장소의 **Settings → Secrets and variables → Actions → New repository secret**에서 이름을 `DISCORD_WEBHOOK_URL`로 지정하고 웹후크 주소를 Secret 값으로 등록합니다.
3. **Actions → Discord 알림 → Run workflow**를 선택해 수동 실행합니다.

워크플로는 Python 3.12를 설정하고 `requirements.txt`를 설치한 뒤 저장소의 `collected.json`을 `discord_bot.py --send`로 전달합니다. 예약 실행은 설정하지 않았습니다. 실행 결과는 해당 Workflow run의 로그에서 확인할 수 있습니다. Secret 값을 로그나 문서에 복사하지 마세요.

## 자주 나는 오류

- `DISCORD_WEBHOOK_URL`이 없거나 잘못 등록됨: Repository Secrets에서 이름과 저장 여부를 확인합니다. Secret 값 자체를 로그에 출력하지 마세요.
- HTTP 401 또는 404: 웹후크가 잘못됐거나 삭제됐을 수 있습니다. Discord에서 새 웹후크를 만든 뒤 Secret을 갱신합니다.
- HTTP 429: 로그의 `Retry-After` 안내만큼 기다린 뒤 수동으로 다시 실행합니다. 자동 재전송은 하지 않습니다.
- 네트워크 결과 불확실: 중복 전송을 피하기 위해 자동 재전송하지 않습니다. Discord 채널을 먼저 확인하세요.
- Embed 구성 오류: `collected.json`의 필수 필드, 항목 수, 출처 및 라이선스 값을 확인합니다.

## 다음 과제

다음 과제: 예약 실행으로 매일 자동 알림 받기 (수집처 이용 조건 확인 후)
