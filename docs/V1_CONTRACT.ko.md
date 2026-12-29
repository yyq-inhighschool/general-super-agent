# V1_CONTRACT — general-super-agent 엔지니어링 계약

> 이 문서는 V1 구현과 수용의 유일한 엔지니어링 기준이다. README와 충돌하면 구현 전 최신 개정 계약을 우선한다.
> 모든 임계값은 설정 가능; 문중 수치는 기본/예시값이며 검증된 결론이 아니다.
> **버전 경계(2026-12-29)**: 본 계약 본문은 v1.0–v1.2(이미지/앨범 라인 제외)를 커버한다. v1.3–v1.8의 이미지 요약/이미지 세트/앨범/분류 파티션/아카이브, provider 프리셋(`openai/anthropic`)과 출구 예산 기준은 `docs/THOUSAND_TURN_PROTOCOL.md` 부록 A(A.13–A.16)와 `README.md` 이미지 절을 기준으로 하며 본문은 동기화하여 다시 쓰지 않았다.

---

## 1. 위치, 위협 모델, 권한 경계

- 위치: 로컬/클라이언트 측 세션 외곽 + 출구 관리 계층, 단일 지속 세션에 서비스.
- 실행 경계: 순수 사용자 공간 우선; Root/Shizuku/접근성/시스템 프록시/결제 계정에 의존하지 않음.
- V1 위협 모델:
  - 자체 코드 버그, 오설정, 이상 폴백 방지;
  - 악성 플러그인/자식 프로세스 우회 방지 안 함, 대항 수준 공격 방지 안 함;
  - 진짜 하드 게이트웨이/네트워크 권한 계층은 후속, 과장하지 않음.
- 데이터 규율:
  - 로그 수정 금지, 모델 기준 혼합 금지, 슬라이딩 창 샘플 선택 금지;
  - 모든 성능/비용/적중률 결론에는 실제 API `usage`와 재현 스크립트 첨부;
  - 누락은 `MISSING` 표기, 모델의 수치 보완 금지.

### 1.1 Non-goals(V1에서 명확히 안 함)

- "악성 우회 방지"를 위협 모델에 포함하지 않음(위 V1 위협 모델 참조);
- 멀티 SA DAG, WAL/CAS 프레임워크, Capability 샌드박스, 승인 체인, 중량 벡터 DB는 안 함.

인접 구현 스냅샷과 공존 경계는 [RELATED_WORK.ko.md](RELATED_WORK.ko.md) 참조.

---

## 2. 요청 레이아웃과 캐시 시퀀스

### 2.1 아웃바운드 순서
```text
[A Canonical Stable Prefix]
  System Prompt + Canonical Tool Schema + prefix_manifest_hash

[B Committed Append-only History]
  완료된 run의 합법 메시지 열만

[D_N Current User Input]

[C_N Turn Context / State Card / Retrieved Tail]
  turn-ephemeral, 가변, 꼬리에 배치

[R_t Active Run Tool Tail]
  assistant(tool_call) ↔ tool(tool_result)
  run-ephemeral, 현재 run 내 유지
```

### 2.2 불변식

- A 구간 바이트 동결: 도구는 name 정렬; canonical JSON(키 정렬, 여분 공백 없음, UTF-8 NFC, 숫자/줄바꿈 고정); 타임스탬프, 턴 수, 기분, 버전 번호 등 동적 내용 기록 금지.
- prefix_manifest_hash = hash(system_prompt + canonical_tools + model_profile + adapter_version).
- System Prompt/모델/어댑터 변경 → 새 프리픽스 키, 구 캐시 혼용 금지.
- C_N은 반드시 D_N 뒤: 다음 턴에 C_N 삭제 시 A+B+D_N이 연속 캐시 가능해야.
- R_t 도구 호출과 결과는 쌍을 이루고 추가만, 시퀀스 유지, D_N 앞에 끼워 넣지 않음.
- 클라이언트는 벤더의 숨은 프리픽스를 못 봄; rawPromptTokens는 클라이언트 가시 부분만 계수.
- 캐시 유효 경계는 D_N(A/B 추가분 포함)까지만 정직하게 선언, 전체 시퀀스 적중 과장 안 함.

### 2.3 라이프사이클과 아카이브

- turn-ephemeral (C_N): 해당 턴에만 유효 생성, B에 안 되씀; 같은 run 내 동결, 도구 스텝으로 갱신 안 함.
- run-ephemeral (R_t): 다단계 도구 루프 내 유지, 기억 상실 방지; run 종료 또는 compact 후 압축 아카이브.
- 턴 종료:
  - 압축 안 함: D_N + R_t 그대로 append-only로 B에;
  - 압축/Compact: 1회 명시적 프리픽스 재구축 허용, 결과를 상태 카드/요약으로 압축해 B에, 재구축 비용 별도 기록.
- 압축 트리거 통일 규칙:
  ```text
  should_compact =
    [(window_usage >= soft_threshold_pct)
     OR (remaining_budget < reserved_output + reserved_tool_estimate)]
    AND [(H - L) * cache_discount * R_remaining > H * rebuild_coeff]
  ```
  - 전반부는 "창이 찼는가"; 후반부는 **경제 게이트**, λ 판据: `H` 트리거 시 점유, `L` 압축 후 점유, `cache_discount` 캐시 입력가/입력가(기본 0.1), `R_remaining` 다음 재구축까지 예상 턴 수(최근 50턴 평균 추정), `rebuild_coeff` 1.2–1.5.
  - 경제 게이트 불만족 시 압축 안 함, 창이 임계값을 넘었어도; 회수 조건은 근사 `10H/(H−L)`턴.
  - "30턴마다 정시 자동 프리픽스 압축" 폐지.

- 압축의 원자 단위와 실행자:
  - **절단 위치**: 최소 단위는 「완전한 tool-use 쌍 / 한 단계」, 한 번의 도구 루프를 반으로 자르는 것 금지; 단일 초대형 도구 출력은 「머리·꼬리 대조 + 포인터」로 별도 처리(요약 미참여).
  - **실행자**: 기본은 결정적 추출 우선, 저렴한 모델은 윤색만; 메인 모델 자체 압축은 선택 모드, 기본 아님.
  - **커밋**: 요약 + 아카이브 범위 선언 + 포인터 + 해시를 **1 이벤트**로 커밋, Guard 통과 후 `B`에 기록; 재구축 비용 별도 기록.

### 2.4 호스트 압축기와의 경계(공존 / 배타)

- 출구 절단은 이번 전송 뷰(`C_N` / `R_t` 등 turn/run-ephemeral 내용)에만 영향, `B` 구간 커밋 이력은 안 바꿈.
- 압축기는 교체 가능: 호스트 기본, 외부 구현, GSA 자체 압축 모두 대체 가능; 공존 시 GSA는 세션 외곽 / 예산 / 이중 필드 감사 / 상태 내보내기 복구 담당.
- 배타 사실: 일부 압축 구현은 독점형이고, 다른 압축 구현이 동작 중임을 감지하면 자동으로 양보하는 것도 있음. GSA가 출구에서 payload를 바꿔 압축 프록시로 인식되어 양보가 발생하면 「모드 이택일」로 처리, 호환 주장 안 함.
- 대상 호스트에서 공존을 실측하기 전에는 README와 release note에 「X와 호환」이라 쓰지 않음.

## 3. 단일 세션 연속성, 모델 바인딩과 이행

- 대외적으로 단일 conversation_id 유지, 새 창 강제 안 함.
- 내부적으로 체크포인트, 압축, 콜드/핫 전환 허용, 사용자 체감 단절 없음.
- 세션은 단일 주 모델에 바인딩: 두 모델이 동시에 같은 주 컨텍스트를 읽고 쓰는 것 금지.
- 모델 변경/단말 변경은 명시적 인계 필수:
  - 구 상태 동결;
  - 모델 무관 상태 카드 + 콜드 로그 포인터 생성;
  - 새 run이 새 모델에 바인딩;
  - 기기 간은 오프라인 내보내기/가져오기만, 기본은 조용히 동기화 안 함.
- 컨텍스트 경계: 하나의 컨텍스트 = 하나의 기기 + 하나의 클라이언트 + 하나의 세션 + 하나의 현재 주 모델.

## 4. 기억 계층, 인덱스, 안전

### 4.1 L1 핫 컨텍스트

- 안정 프리픽스 + 최근 창 + 상태 카드 + 현재 입력 + 현재 run 도구 궤적.
- 창은 token/바이트 예산 우선(참고 최근 10~20턴, 하드 상한 50턴 설정 가능).
- 1회 도구 출력 하드 절단(예 2k~4k tokens); 큰 출력은 절단 + 포인터 + hash만 남김.

### 4.2 L2 요약/상태 카드

- 백그라운드 비동기, 저렴한 모델 생성, 기본 사고 끔.
- 필수 보존: 턴/시간 범위, 확정 사실, 미결 문제/블로커, 중요 변수/경로/명령/반환 코드/ID/오류 문자열, 콜드 로그 포인터, 아카이브 범위 선언.
- 단일 예산 예 3k~8k, 하드 상한 10k; 예산 초과 삭제 우선순위:
  미결 블로커 > 중요 경로와 ID > 최근 변경 > 과정 서술.
- 항목별 증거 고정: fact_id + evidence_pointer + evidence_hash + version/time + confidence.
- 모델은 윤색만, 중요 수치/경로/ID 변경 금지; 원시 로그에서 고정 못 하는 사실은 색인 진입 거부.
- 요약 자체 점검 게이트: 생성 시 경로/명령/ID 목록 출력, 누락 항목은 쓰기 거부; 10회마다 1회 이중 모델 diff 추출, 이상은 로그.

### 4.3 L3 콜드 로그와 GC

- append-only 원시 아카이브, 기본은 주입 안 함, raw_pointer로 회고.
- 감사 가능 계층 아카이브: 핫 분편 완전, 콜드 분편은 압축/병합 가능하나 manifest/hash/사실 앵커 유지.
- GC는 참조 카운트/TTL/분편 로테이션; 포인터 만료는 POINTER_EXPIRED 반환, 사실 앵커로 강등.
- 인덱스: 분편 저장, 최근 N조만 로드, 원자 쓰기(임시 파일 + rename), 미검증 오염 데이터 색인 진입 금지.

### 4.4 경로와 TOCTOU

- raw_pointer/artifact_pointer는 화이트리스트로 memory/ 하위 제한, realpath/resolve 검증으로 ../와 symlink 穿越 방지.
- TOCTOU 방지: 파일 핸들 연 후 hash/스냅샷 읽 검증.
- 외부 웹/도구 내용은 untrusted 표시; V1은 가능한 schema 화이트리스트 구조 추출만, 원문은 주제어로 안 넣음; 태그로 격리된다고 과장 안 함.

---

## 5. 검색 눈덩이 방지와 과신 환각 방지

- 검색 결과는 기본 ephemeral, B에 안 되쓰고 다음 턴 폐기.
- 고정 조건: 모델 출력이 요약 엔티티(경로/ID/숫자/오류 문자열/[ref: sum_x])를 명확히 인용하고, 이번 검색/콜드 로그에서 유일 히트이며 출처 hash 검증 통과일 때만 포인터를 상태 카드에 고정.
- 미인용 또는 검증 실패: 고정 거부, 다음 턴 재검색이 낫다.
- 상태 카드는 아카이브 범위 선언(어느 턴/파일이 아카이브됨, 먼저 time_context 호출 필요, 기억으로 날조 금지)을 반드시 휴대.
- 환각 방지 테스트: 아카이브 사실을 물을 때 먼저 도구를 호출하는지, 하드코딩하는지 봄.

## 6. 콜드 스타트 오프라인 증류(인계)

- 절차:
  1. 결정적 스크립트로 하드 사실 추출(정규식/JSON/반환 코드/경로 존재성/타임스탬프/tool_call_id/파일 변경/오류 문자열);
  2. 저렴한 모델을 사고 끄고 분块 map-reduce로 서술 윤색;
  3. 상태 카드 + 인덱스 생성;
  4. 실패/타임아웃/고정 불가 → 「하드 사실 목록 + raw_pointer」로 강등, 날조 금지.
- 1회 하드 상한: 최대 읽기 바이트/블록 수/출력 token/타임아웃.
- 증분 증류: 이전 checkpoint 이후 새 로그만 처리; 구 로그는 아카이브 그대로 둠.
- run-ephemeral 도구 결과 L2 진입: 상태 변화/중요 반환 코드/경로/ID/콜드 포인터만 추출; 원시 대형 출력은 윤색 모델에 안 넘김.
- 우선순위: 콜드 로그 오프라인 증류 > 구 캐시 핫 시 꼬리 추가 트리거; 최악도 1회 재구축 수용, 절대 반복 안 함.

---

## 7. 서브에이전트 프로토콜과 서킷 브레이커

- 반환은 status + result_summary(≤2000 tokens) + raw_log_pointer만.
- 실패 시 부가: error_code + last_error_summary(≤300 tokens) + evidence_pointer.
- max_tokens_per_task 등급: light=4000 / standard=20000 / heavy=전역 예산 승인 하드톱, result_summary≤2000과 분리.
- artifact 2차 가져오기: expand_artifact(pointer, section, limit), max_expand_calls=2, 1회 한도 2000, 총 예산 계상.
- 서킷 브레이커: max_steps, timeout, 총 token 상한; 실패는 상태와 포인터만 반환.
- 취소 전파: 주제어 타임아웃/중단이 cascade cancel token, 후속 스텝과 재시도 중지; 이미 보낸 단발 LLM 요청은 철회 불가임을 인정, 취소 즉 과금 중지 과장 안 함.
- 원시 刷屏 로그를 주 컨텍스트로 되돌리는 것 금지.
## 8. 이중 필드 탐침, 예산과 장부

- 탐침 위치: adapter/출구가 최종 payload를 조립하는 곳.
- 절단 전 rawPromptTokens(도구 schema/숨은 프리픽스 추정 포함); 절단 후 sentPromptTokens.
- request마다 기록, turn마다 집계; 재시도/스트림 중단은 별도 열.
- 대조 주 기준: 실제 API usage; 로컬 tokenizer 편차는 이상 힌트만, 5% 오보 고정 설정 안 함.
- cached 필드 명시 매핑(OpenAI cached_tokens, Anthropic cache read/creation 등); 필드 없으면 절단량만 보고, 적중률 위장 안 함.
- 전송 전 예산 예약: 입력 + 최대 출력 + 도구 추정 + 서브에이전트 예산, 먼저 장부에서 빼고 전송.
- 탐침 로그 탈민감, 키/PII 미기록, 보존 기간 설정.

---

## 9. 수용, 골든 세트와 베이스라인

- 골든 세트 30~50조 장세션 작업, 중요 엔티티/경로/결정/미결 항목 주석; 회귀 수문 역할, 통계 유의성 결론 아님.
- 고정 조건: 모델 버전, 온도, 도구 mock/네트워크 지연, 캐시 냉온, A/B 교차 순서.
- 결정적 하드 게이트:
  - sentPromptTokens가 cap 초과하는 통과율 100%;
  - 아카이브 엔티티 회수율 ≥95%(분모와 버전 커버 명시);
  - 비용/중복 도구 호출이 수문선을 넘어 퇴화 안 함;
  - 요약 자체 점검 통과율과 샘플 diff 이상률.
- 필수 작업 지표: 작업 성공률, 답변 정확률, 수동 인계율, 오강등률, 중복 도구 호출 횟수, P50/P95 지연, 100턴당 비용.
- 베이스라인: 전체 이력 단일 세션 / 고정 슬라이딩 창 / 단순 롤링 요약 / 상태 카드 없는 순수 RAG / 본 방안.
- 공개 benchmark는 참고만; 사설 장세션은 자체 구축 재현 실험 위주.
- 비용 명세는 주쇄, 서브에이전트, 백그라운드 요약, 콜드 증류, 재시도 포함; 압축 재구축 별도 기록.

## 10. Fail-Closed, 복구, 단일 쓰기 큐

- 전송 전 Guard:
  sentPromptTokens <= hardCap, 프리픽스 manifest 일치, 상태 카드/아카이브 선언 버전 합법, 도구 출력 절단 완료, crop_active=true, 예산 예약 통과.
  하나라도 실패하면 로컬 차단.
- 이상 강등: 이번 중지, 콜드 로그 보존, 상태 카드/콜드 증류로 작은 컨텍스트 열거나 읽기 전용 강등; 절대 조용히 완전 이력으로 되돌리지 않음.
  구현 계단(THOUSAND_TURN_PROTOCOL 부록 A.4 참조): `trim_card → escalate_cap（별도 기록）→ stop`; 프리픽스 hash 변화는 강등 없이 직접 fail-closed.
- 재시작 자체 점검: manifest/CRC/SHA256 검증; 깨진 JSONL/반쓰기 요약/고아 temp를 quarantine/로 격리; 백그라운드 인덱스 재구축 + 읽기 전용 안전망.
- 읽기 전용 안전 모드 복구 출구: rebuild index / export state / start new run.
- 단일 쓰기 큐:
  - P0 전경(사용자 입력/도구 루프/상태 카드 임계 쓰기/Guard)은 백그라운드에 차단되지 않음;
  - P1 백그라운드(요약/콜드 증류/인덱스 재구축) 저우선, 중단 가능, 강등 가능;
  - 큐 만료 시 P1 폐기/지연, 절대 P0 차단 안 함.
- 크래시 원자성: 파일마다 임시 파일 + fsync + rename; 대형 파일 분할 + manifest 버전; 시작 복구 스캔 + 멱등 키.
- cp.active는 시작 자체 점검 + 매 요청 Guard로 유지; true 아니면 자동 작업 금지, 수동 소세션/읽기 전용 강등만 허용.

## 11. 디렉터리 구조(계획)

```text
general-super-agent/
├── docs/
│   ├── V1_CONTRACT.md
│   └── RELATED_WORK.md
├── src/
│   ├── adapters/
│   ├── core/
│   ├── memory/
│   └── probes/
├── scripts/
├── tests/
├── runtime/
│   ├── memory/
│   ├── logs/
│   ├── artifacts/
│   ├── quarantine/
│   └── tmp/
├── config/
│   ├── config.example.json
│   └── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

- runtime/, 실제 .env, 원시 로그, 대형 artifact는 Git에 넣지 않고 반드시 백업.

---

## 12. V1 구현 순서와 명확히 안 하는 것

### Phase 0(먼저, 유일하게 먼저 완료 필수)

1. 독립 디렉터리 + 백업/내보내기/검증 스크립트(최소 복구 연습: 내보내기 → 비우기 → 복구 → 검증 통과);
2. 출구 절단 + raw/sent 이중 필드 + 전송 전 Guard + 예산 예약;
3. 수동 상태 카드(콜드 로그 포인터 포함) + `/compact` 트리거, 압축기 교체 가능 인터페이스는 우선 스텁;
4. 실제 작업 5조 대조, 실제 API usage 기록, 첫 `raw` vs `sent`와 `usage` 대조표 출력;
5. 릴리스 게이트: 「최소 폐쇄 루프를 막는 P0 수정 + 실제 usage 산출」만 요구, 모든 알려진 버그 수정은 요구 안 함; 통과 시 `v0.1-alpha` 릴리스.

### Phase 0 검증 기준

- [THOUSAND_TURN_PROTOCOL.ko.md](THOUSAND_TURN_PROTOCOL.ko.md)에 따라 사전 등록: 10턴 스모크 → 50 → 200 → 1000; mock은 파이프라인만 검증, 실결론은 실제 API `usage`만 인정.
- 출구 파라미터(soft/low 수위, 경제 게이트, 상태 카드 하드 예산, `--margin`과 `calib.max_ratio` 보정, 실제 usage 대조, 콜드 로그 회고 주입)는 프로토콜 **부록 A(v1.1 / A.6 / A.8)** 기준; 최소 harness와 단위 테스트는 [experiments/](../experiments/) 참조.
- v1.2부터: 상태 카드 진입은 `fact_id/evidence_hash` 앵커 필수(증거 없는 행 거부), 단일 쓰기 잠금 + 크래시 복구, `--tokenizer tiktoken`, 콜드 로그 전용 probe(자르지 않는 카나리아와 분리 기록).

### Phase 1–2

- 콜드 로그 하드 사실 추출, 요약 증거 고정, 인덱스/복구, 서브에이전트 길이 제한과 서킷 브레이커.

### Phase 3+

- 멀티 어댑터, 골든 세트 회귀, 멀티 SA 오케스트레이션(선행 검증 통과 후에만).

### V1에서 명확히 안 하는 것

- **압축 알고리즘 구현 / 자체 compaction 엔진 / 호스트 압축기 대체**(adjacent projects의 직책, RELATED_WORK.ko.md 참조);
- 멀티 SA DAG, WAL/CAS, Capability 샌드박스, 승인 체인, 중량 벡터 DB;
- 자동 결제/인증 코드/자동 주문;
- 미실측 수치 주장.
