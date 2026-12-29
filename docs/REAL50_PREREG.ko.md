# real50 사전등록 검증 계획(2026-12-29)

> **상태: 사전등록, 실제 API 호출 전에 작성.** 이 저장소에는 여전히 실제 API 데이터가 0건이다(`cached_tokens` / `api_prompt_tokens` 전부 `MISSING`).
> 이 파일에서 비교군·지표·판정을 먼저 고정한 뒤 실제 키로 실행한다. 실행 후에는 여기 적힌 규칙으로만 판정하며, 사후에 지표를 골라 바꾸지 않는다.
> 함께 보기: [`docs/THOUSAND_TURN_PROTOCOL.md`](THOUSAND_TURN_PROTOCOL.ko.md)(프로토콜 A.14 / A.15), [`experiments/README.md`](../experiments/README.ko.md)의 real50 준비 체크리스트.

## 1. 외부 참고 사례(GSA 성적이 아님)

2026-12-29 외부 DSH 워크벤치 스크린샷(DeepSeek-V4.1-Flash High, 1829턴 / 21116스텝):

| 항목 | 값 |
|---|---|
| 총량 | 9285M tokens |
| 총액 | ¥356.77(평균 약 0.0384위안/백만 token) |
| 입력 | 미히트 44.5M + 캐시 히트 9221M(히트율 99.52%) |
| 출력 | 16.6M(token 비중 0.18%) |
| 평균 | 턴당 약 5.08M, 스텝당 약 0.44M; 스크린샷의 1턴 2M ≈ ¥0.0794 |

이 그림이 말해 주는 것은 하나뿐이다: **높은 캐시 히트율 + Flash 등급 단가 + 낮은 출력 비중**이 초장기 세션의 단가를 매우 낮게 누른다.
이것은 **GSA를 증명하지 않는다**. GSA 성적으로 인용해서도 안 되며, 인용할 때는 "외부 참고 사례(이 저장소 실측 아님)"라고만 써야 한다.

두 가지는 반드시 같이 말한다:

- 저렴함은 거의 전부 99.5% 캐시 히트율에서 나온 것이지 모델이 공짜여서가 아니다. 히트율이 90%로 떨어지면 비용은 몇 배로 되튄다.
- 출력은 token으로는 0.18%뿐이지만 출력 단가가 높다(캐시 히트보다 약 두 자릿수 높음). 금액 기준으로는 청구서의 **9%–15%** 정도로 추정되며 무시할 수 없다.

## 2. 세 비교군(같은 모델·같은 가격표·같은 작업·같은 파라미터)

| 군 | 방법 | 역할 |
|---|---|---|
| B0 순박 베이스라인 | 매 턴 동적 시각/턴 번호를 System에 넣거나 도구 표를 자주 바꿈, 프리픽스 보호 없음 | "프리픽스 불안정"의 대가를 보여줌 |
| B1 안정 프리픽스 전체 | 프리픽스 고정, 이력은 추가만, 잘라내기 없음 | 히트율 상한 참조; GSA가 넘어야 할 표적 |
| G GSA | A/B 고정·추가만; 동적 C/R은 꼬리; `sent ≤ limit`; 초과 시 압축; 상태 카드 + 콜드 로그 회조회; Guard 정지 | 압축/재시작/저하에서도 프리픽스와 유계성을 지키는지 검증 |

주의: G군은 압축 때 `rebuild`하므로 **히트율이 B1보다 높다는 보장이 없다**. 수용 기준은 "동일 작업 비용 + 장기 세션 유계 + 복구 가능 + Fail-Closed"이며 히트율 하나만 보지 않는다. B1은 턴이 늘면 반드시 상한이나 비용 폭주에 부딪힌다. 그것이 바로 측정할 대상이다.

## 3. 하드 지표와 판정 출처

| 지표 | 필드 / 출처 | 판정 |
|---|---|---|
| 실제 캐시 히트율 | `cached_tokens / prompt_tokens`(API `usage`) | 보고만, 승패선 없음; 필드 없으면 `MISSING`, 0으로 채우지 않음 |
| 로컬 추정 편차 | `api_prompt_tokens` vs `sent_tokens` → `deviation_pct` | 분포 보고; 초기 10턴은 `calib=1.0`이라 과소평가 위험, 턴마다 확인 |
| 송신 유계 | `sent_tokens ≤ limit` | 전 턴 성립(verify 제4항) |
| 실제 초과 | `cap_exceeded_by_real_usage` | 0이어야 함(verify 제6항) |
| 압축 재구축 | `ab_continuity=rebuild`이며 `folds>0` | rebuild는 압축 턴에만 허용(verify 제5항) |
| 재시작 / 가져오기 직후 첫 턴 | `run_epoch` 증가; 새 epoch 첫 턴 `ab_continuity=extend`(그 턴이 압축하면 rebuild 허용), `prefix_hash`가 state와 일치 | verify 제8항 |
| 캐시 필드 가시성 | `cached_tokens`가 `MISSING` 아님(실 provider) | verify 제7항 |
| 카나리아 / 오래된 사실 회조회 | 상태 카드 앵커, `recall`, 콜드 probe | 앵커는 verify 제9항; 콜드 회조회는 real50 미포함(최초 T450), 450+로 남김 |
| 비용 | 턴별 / 누적 API `usage` × 공개 가격표 | "입력 미히트 / 캐시 히트 / 출력" 3열로 나눠 보고, 외부 사례와 같은 기준 |
| 작업 성공률 | 사람 또는 고정 평가표 | 보고(토큰 아끼려 일을 망치지 않도록) |

## 4. 통과 기준(사전등록)

**하드 기준(하나라도 실패하면 실패, 가중치 조정 없음)**

1. `cli verify` 11/11 통과, 제4 / 5 / 6 / 7 / 8항이 실제 데이터에서 실질적으로 발동(빈 통과 아님).
2. 전 턴 `sent_tokens ≤ limit`, `cap_exceeded_by_real_usage = 0`.
3. 실 provider `cached_tokens`가 `MISSING` 아님(필드가 실제로 있고 기록됨).
4. `rebuild`는 압축 턴에만 나타남.
5. 재시작 / 가져오기 후 첫 턴마다 `ab_continuity=extend`, `prefix_hash`가 state와 일치, `run_epoch` 증가.
6. 계획 외 `prefix_changed` 정지 없음; Guard 정지는 설계된 사유이며 완전한 감사 이벤트를 남김.

**관찰 항목(보고만, "반드시 승리" 없음)**

- 히트율, 턴별 / 누적 비용, `deviation_pct` 분위, 압축 / 재구축 횟수, 작업 성공률.

**실패도 기록**: 불합격이면 결과 파일에 정지 턴·사유·실제 usage를 기록하고 지표를 바꿔 재실행하지 않는다. 계획을 바꾸려면 먼저 이 파일을 고치고 버전을 올린다.

## 5. 규모와 순서

1. **real50**: 50턴, `--cap 8000`, `--budget-tokens 300000`, `--degrade stop` → `runs/real50`.
2. 통과하면 **200턴**으로 압축 후 히트와 비용 확인.
3. 그다음 **450+턴**에서 콜드 로그 회조회와 압축 후 히트를 다룬다.
4. 처음부터 90억 token을 노리지 않는다; 소규모로 실제 `usage`와 캐시 필드를 먼저 얻는다.

real50 커버 범위: 콜드 로그 회조회(최초 콜드 probe T450)와 이미지 / 앨범(별도 이미지 군을 열지 않는 한)은 미포함. 50턴 안에서 `recall.injected`가 0이어도 회조회가 고장 난 것은 아니다.

## 6. 재현 명령

```bash
OPENAI_API_KEY=sk-xxx python3 cli.py run --tasks data/tasks.jsonl --turns 50 \
  --cap 8000 --out runs/real50 --provider openai --budget-tokens 300000 --degrade stop
python3 cli.py verify --run runs/real50
```

(`--provider anthropic`도 같다; `OPENAI_BASE_URL / OPENAI_MODEL`로 아무 호환 엔드포인트를 가리킬 수 있다.)

## 7. 인용 규율

- 외부 스크린샷은 "외부 참고 사례(GSA 실측 아님)"로만 쓰고, 자기 성적으로 붙이거나 이 저장소 숫자와 섞지 않는다.
- 실제 키로 실행하기 전까지 `mock` 숫자는 `simulated`, `cached_tokens` / `api_prompt_tokens`는 `MISSING`으로 표기한다.
- 절약률이나 안정 프리픽스 기준보다 높은 히트율을 약속하지 않는다; 실측만 보고한다.

---

> 버전: v1(2026-12-29). 이 파일을 고치면 중 / 영 / 번체 / 프랑스 / 일본 / 한국 6개 판과 README 문서 색인을 함께 갱신해야 한다.
