# general-super-agent

<p align="center">
  <a href="README.md">🇨🇳 简体中文</a> |
  <a href="README.zh-TW.md">🇨🇳 繁體中文（중국 타이완）</a> |
  <a href="README.en.md">🇬🇧 English</a> |
  <a href="README.fr.md">🇫🇷 Français</a> |
  <a href="README.ja.md">🇯🇵 日本語</a> |
  <a href="README.ko.md">🇰🇷 한국어</a>
</p>

> **하나의 대화를 평생 이어가기: 새 창을 열지 않고, 연속성을 잃지 않고, API 출구는 항상 유계이며, 캐시를 깨지 않는다.**

로컬 Agent를 위한 **크로스 호스트 세션 셸 + 출구 거버넌스 계층**.

외부적으로 사용자는 하나의 지속 세션만 본다. 내부적으로 LLM API로 보내는 모든 요청은 하드 트리밍·예산 예약·감사 가능한 프로브를 거친다. 기억은 외부에 두고, 핫/콜드 2계층으로 나누며, 필요할 때 회조회한다. 상태와 로그는 내보내기·백업·이전이 가능하다.

**주요 구성**: **세션 셸 + 이식 가능한 상태 + 대조 가능한 출구 + 최소 Guard**; 압축기는 플러그인 가능(호스트 기본·외부 구현·GSA 자체). 인접 구현과 공존 경계는 [docs/RELATED_WORK.md](docs/RELATED_WORK.md).

> **Status: Design Manifesto / WIP Placeholder.**
> 이 저장소는 아키텍처 수렴 중, MVP 이전 단계이며 실행 가능한 완성품이 아직 없다. 성능·비용 절감·캐시 적중률·기억 정확도 수치는 일절 주장하지 않는다.
> 앞으로의 모든 지표는 실제 API `usage`, 원본 로그, 재현 가능한 스크립트에서 나와야 한다. 수치 조작, 유리한 구간만 고르기, 모델 기준 혼합, 로그 수정은 하지 않는다.

> 이 문서는 **요약판**이다. 전체 내용은 [README.md](README.md)(중국어)와 [README.en.md](README.en.md)(영어)를 참고. `docs/` 문서는 중국어만 제공한다.

---

## 1. 왜 필요한가

장기 대화 Agent는 결국 네 가지 벽에 부딪힌다:

1. **컨텍스트의 선형 팽창**: 매 턴 이력을 다시 보내므로 N번째 턴은 N−1턴 분량을 싣고 누적은 O(N²)이다. 창을 키워도 충돌이 늦어질 뿐 곡선은 변하지 않는다.
2. **동적 내용에 의한 접두사 캐시 붕괴**: 캐시는 바이트 단위로 동일한 접두사를 요구한다. System Prompt에 타임스탬프·턴 번호·기분·현재 상태를 섞거나 상태 카드를 system에 넣으면 매 턴 접두사가 바뀌어 Prefix/KV Cache가 무효화되고 백엔드는 정가로 다시 계산한다.
3. **기억은 오염되거나 사라진다**: 요약하면 핵심 경로·ID·반환 코드가 가장 먼저 사라진다. 검색으로 되찾으려 하면 검색 결과가 턴마다 컨텍스트로 흘러들어 새 쓰레기가 된다. 더 나쁜 것은 모델이 존재하지 않는 경로와 번호를 자신 있게 지어낸다는 점이다.
4. **폭발을 피하려고 계속 새 창을 연다**: 사용자는 인수인계 요약을 복사해 수동으로 새 세션을 열어야 하고, "같은 그것"이 사라지며 관계와 프로젝트의 연속성이 끊긴다.

> 밖으로는 하나의 대화를 끝까지;
> 안으로는 모든 요청에 경계를;
> 기억은 외부에, 필요할 때 회조회;
> 캐시·상태·실패 경로는 모두 감사 가능.

---

## 2. 핵심 아키텍처(한눈에)

```text
[A 고정 접두사]   System Prompt + 도구 표(바이트 고정, 접두사 캐시 보호)
[B 확정된 이력]   완료된 턴/run의 합법 메시지 열(추가만 가능)
[D_N 현재 입력]   현재 사용자 입력
[C_N 당턴 동적]   상태 카드 / 요약 인덱스 / 검색 조각(휘발성, 꼬리에 배치)
[R_t 현재 도구]   assistant(tool_call) ↔ tool(tool_result)(현재 run 내 유지)
```

- **A**: 바이트 고정. 변경은 명시적 접두사 교체만 허용(새 `prefix_manifest_hash`).
- **B**: 추가만 가능. 삭제·수정 없음. 압축 시 한 번만 명시적 재구축을 허용하고 결과는 상태 카드에 접어 넣는다.
- **D_N**: 당턴 입력(이미지 요약 포함).
- **C_N**: 상태 카드·회조회/검색 조각·이미지 세트 블록. 당턴에만 존재, B에 쓰지 않음. D 뒤에 두므로 다음 턴에 지워도 A+B+D는 연속.
- **R_t**: 현재 run의 도구 호출과 결과. run 내 추가만 가능·짝 필수. 현재는 스텁(`R_TAIL_EST = 0`).

불변 조건(전체는 계약 §2.2):

- `prefix_manifest_hash = hash(system_prompt + canonical_tools + model_profile + adapter_version)`; 하나라도 바뀌면 새 접두사 키.
- C는 D 뒤, R도 D 뒤, tool_call / tool_result는 짝으로 추가만.
- 캐시 유효 경계는 D(및 A/B 추가분)까지만 정직하게 선언하며 "전체 시퀀스 적중"이라고 하지 않는다.
- 턴 종료 시 아카이브: 비압축이면 D를 그대로 B에 추가하고 C는 버림; 압축이면 상태 카드/요약과 아카이브 범위 선언을 하나의 이벤트로 커밋하고 재구축 비용은 별도로 기록.

### 언제 압축하는가: 계산하고, 도달했다고 무조건 하지 않는다

```text
sent > limit                                 → cap_hard    (반드시 압축)
sent >= soft 그리고 (H−L)·d·R_remaining > H·coeff → econ_gate   (이득일 때만)
그 외                                         → below_gate  (압축 안 함)
```

- `limit = cap / max(1 + margin, calib.max_ratio)`(`margin` 기본 0.10); `soft = 0.75·limit`, `low = 0.55·limit`.
- 압축은 A+B 접두사를 바꾸므로 이전 캐시는 무효가 되고 다음 요청은 정가로 재구축된다. 따라서 "압축으로 절약되는 캐시 비용 × 남은 턴 수 > 재구축 1회 비용"일 때만 주도적으로 압축한다.
- 한 번 트리거되면 한 번에 `low`(또는 B가 빈 상태)까지. `cap_hard`가 매 턴 발생하면 설정이 실행 불가(`cap_too_tight_for_compaction`)로 판정해 멈추고, 공회전하지 않는다.
- 상태 카드 상한은 `min(cap·0.35, 압축 가능 공간 / 2)`, 하한 80 tokens; 카나리아는 절대 자르지 않는다.

### 예산 기준

`--budget-tokens`는 **메인 대화 예산**이다(메인 대화 성공 응답 usage만 누적, 비전 호출은 제외). 비전 호출은 `vision{}` / `totals.vision_*`에 따로 기록하고, 별도 횟수 하드 캡(새 이미지마다 요약 1회, 같은 이미지 중복 호출 없음; run 전체 원본 정독 ≤ `--image-max-views`, 기본 8; **시작 시점에 슬롯 소모**). 실제 총계 = 메인 대화 + 비전. 보고서는 반드시 분리해 적고 합계를 제시해야 한다. `--budget-tokens`는 **턴 전 게이트**(보내기 전 누적 `prompt+completion`을 보고 도달하면 중지)로, 마지막 한 턴이 최대 한 턴 usage만큼 초과할 수 있다. 토큰 단위의 정밀한 하드 캡이 아니다.

---

## 3. 다섯 가지 원칙

1. **단일 세션 영속**: 외부적으로 `conversation_id`는 하나. 압축과 체크포인트는 내부에서 일어나며 새 창을 강요하지 않는다.
2. **API 출구 하드 트리밍**: `sent ≤ limit`는 하드 상한. `cap_hard` / `econ_gate` / Guard의 삼중 게이트. 초과하면 Fail-Closed로 멈춘다.
3. **기억은 외부에, 모델을 하드디스크로 쓰지 않는다**: 핫 컨텍스트 / 상태 카드+요약 / 콜드 로그 3계층. 옛 원문은 `cold.jsonl`, 포인터로 회조회, 조각은 ≤ 500 tokens이며 당턴에만.
4. **자기 증명 루프 방지**: 보내기 전 추정 `sent_tokens`와 API가 돌려주는 실제 `usage`(`api_prompt_tokens` / `deviation_pct` / `cached_tokens`)를 분리 기록. 없는 필드는 `MISSING`(null)이며 0으로 채우지 않는다.
5. **Fail-Closed에도 경계가 있다**: 예산 초과·접두사 불일치·설정 불가 → 중지 또는 명시적 강등. 조용히 전체 이력으로 되돌아가지 않는다.

원칙이 충돌할 때 우선순위는 **Fail-Closed > 하드 상한 > 연속성**.

---

## 4. 현재 증거(전부 mock)

- 7개 스위트 **118개** 단위 테스트 전부 통과(`tests_p0` 61, `tests_cli` 7, `tests_image` 11, `tests_image_set` 8, `tests_image_album` 9, `tests_image_table` 12, `tests_image_cats` 10).
- `runs/` 10개 디렉터리: **상태가 있는 9개 run 모두 `cli verify` 11/11**; `strict350`은 1턴째 발송 중지·`state.json` 없음·verify 제외.
- 회조회 끄기 아블레이션 `runs_ablation/t1000_norecall`(verify 11/11, 메인 목록에 섞지 않음): 콜드 로그 probe는 주입 시 4/4, `--recall-max-tokens 0`이면 0/4.
- `t1000`: 접기 1994건 / 압축 이벤트 **379**회, `extend` 620 / `rebuild` 375, 최대 `sent` **694/727**.
- **모두 mock 수치**이며 실제 API 증거가 아니다. `cached_tokens`와 `api_prompt_tokens`는 일관되게 `MISSING`.

---

## 5. 실행 방법

```bash
cd experiments

python3 tests_p0.py

python3 harness.py --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/smoke10 --provider mock

python3 cli.py run    --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/me --provider mock
python3 cli.py status --run runs/me
python3 cli.py verify --run runs/me
python3 cli.py export --run runs/me -o state.zip --note "..."
python3 cli.py import --from state.zip --to runs/me2
```

실제 API로 실행(아직 미실행):

```bash
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
  --provider openai --budget-tokens 300000 --degrade stop
```

---

## 6. 경계(정직한 선언)

- **실제 API 데이터 0건**. mock 수치는 모두 `simulated` / `fixture`로 명시하며 실측으로 속이지 않는다.
- **검색은 키워드이지 의미 검색이 아니다**(벡터 없음, 바꿔 말하기에 약함).
- **이미지는 원본을 매 턴 보내지 않는다**(0바이트). 요약은 ≤ 80 tokens, 앨범 표는 컨텍스트에 들어가지 않는다(0 tokens).
- **`src/` 미착수**: 어댑터·백그라운드 요약·서브에이전트 없음. `R_t`는 스텁.
- **실제 비전 분기 미검증**, `--vision-budget-tokens` 미구현.
- **위협 모델**은 자체 버그와 설정 오류만. 악성 플러그인·대항 공격은 범위 밖.
- 목표 호스트에서 공존을 실측하기 전까지 **호환성을 주장하지 않는다**.
- 다음은 real50(50턴, 실제 API usage 수집). 그 전까지 실제 API 수치는 없다.

---

## 7. 문서

| 내용 | 위치 |
|---|---|
| 전체 README(중국어) | [README.md](README.md) |
| 전체 README(영어) | [README.en.md](README.en.md) |
| 출구 레이아웃·불변 조건·Fail-Closed 공식 기준 | [docs/V1_CONTRACT.md](docs/V1_CONTRACT.md) |
| 천 턴 실험 검증 방법·버전별 변경(부록 A.1–A.17) | [docs/THOUSAND_TURN_PROTOCOL.md](docs/THOUSAND_TURN_PROTOCOL.md) |
| 실행 가능한 harness·단위 테스트·데모 run·파라미터 | [experiments/](experiments/) |
| 인접 구현과 공존 경계 | [docs/RELATED_WORK.md](docs/RELATED_WORK.md) |

## License

MIT — [LICENSE](LICENSE) 참고.
