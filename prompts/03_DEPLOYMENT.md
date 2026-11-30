# C&C 오픈세션 실습 3단계: GitHub Actions 배포 및 완성

## 1. 할 일

2단계 Discord 알림 프로그램(discord_bot.py)을 GitHub Actions에서 버튼으로 실행할 수 있게 만들어 줘.
저장소에 있는 collected.json을 그대로 보내고, 수집은 다시 하지 않아.
기존 코드 확인 → 워크플로 작성 → 검증 → 오류 수정까지 직접 진행해 줘.

## 2. GitHub Actions 요구사항

- 워크플로 파일 하나 (.github/workflows/notify.yml)
- workflow_dispatch로 수동 실행만 지원 (예약 실행은 이번에 만들지 않음)
- Python 3.12 실행 환경, requirements.txt로 라이브러리 설치
- 저장소의 collected.json을 discord_bot.py --send로 전송
- Actions에서 사용자 입력을 기다리다 멈추지 않도록 비대화형으로 전송하고, 로컬 실행의 승인 절차는 그대로 유지
- Webhook URL은 GitHub Repository Secrets의 DISCORD_WEBHOOK_URL에서 읽음
- 워크플로에는 필요한 최소 권한만 부여
- 실행 결과와 오류를 Actions 로그에서 확인할 수 있게 구성

## 3. 기존 기능 유지

- 단일 Embed와 항목별 필드 5개 구조, 원문 링크, 출처·라이선스 표시 유지
- 기존 로컬 실행 기능이 망가지지 않았는지 확인
- Webhook URL을 코드, YAML, 문서, 로그, 커밋에 저장하지 않음

## 4. 문서

- README.md: 프로젝트 소개, 고른 수집처, 로컬 실행 방법, GitHub Secrets 등록과 Actions 수동 실행 방법, 자주 나는 오류
- 위키 데이터라면 README에 공식 기록과 따로 대조하지 않았다는 한계를 한 줄 적음
- README 끝에 "다음 과제: 예약 실행으로 매일 자동 알림 받기 (수집처 이용 조건 확인 후)"를 한 줄 적음
- TEST_REPORT.md: 1~3단계에서 실제로 확인한 결과만 단계별로 적고, 확인하지 못한 내용은 '확인 불가'로 표시
- prompts/03_DEPLOYMENT.md: 이번 프롬프트 원문

## 5. 검증

- 워크플로 YAML 문법과 실행 구조 확인
- 사용자 입력 대기 없이 실행되는 구조인지 확인
- 실제 검증한 항목과 검증하지 못한 항목 구분

## 6. 완료 보고

- 생성 및 수정한 파일 목록
- 내가 직접 해야 하는 작업 순서 (Commit·Push → Secrets 등록 → Run workflow)
- 남아 있는 문제

이번 단계에서 수집처에 다시 요청하거나 실제 Discord 메시지를 보내지 마.

Commit, Push, GitHub Secrets 등록, 실제 클라우드 실행은 나에게 안내만 하고 직접 하지 마.

웹사이트 수정은 이번 범위에서 제외해 줘.
