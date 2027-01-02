# experiments — 1000턴 실험 최소판（Phase 0, harness v1.8）

대응 프로토콜: [../docs/THOUSAND_TURN_PROTOCOL.ko.md](../docs/THOUSAND_TURN_PROTOCOL.ko.md)（**부록 A**：v1.1 패치；**A.6**：v1.1.1 세부；**A.8**：v1.2 네 가지；**A.10**：v1.3 이미지；**A.11**：v1.4 이미지 세트；**A.12**：v1.5 이미지 앨범；**A.13**：v1.6 앨범 유계 + 의미 표；**A.14**：v1.7 앨범 분류 파티션；**A.15**：v1.8 provider 프리셋과 아카이브 모드）

## 파일

| 파일 | 역할 |
|---|---|
| `gen_tasks.py` | 1000턴 단일 장기 프로젝트 작업(서버 마이그레이션 대장) + 카나리아 5개 + 조회 턴을 결정적·재현 가능하게 생성 |
| `harness.py` | 최소 출구 관리: A 프리픽스 동결 / B 추가만 / C를 꼬리 + 경제 게이트 + 실제 usage 대조 + 콜드 로그 회고 + 강등 계단 + 중단점 재개 + 예산 상한(턴 전 게이트) |
| `tests_p0.py` | P0 / v1.1.1 세부 / provider 매핑의 결정적 단위 테스트(**74조**, API 호출 없음) |
| `cli.py` | **제1판 CLI 진입점(`gsa run/status/verify/export/import`)**, 아래 절 참조 |
| `tests_cli.py` | CLI의 결정적 단위 테스트(8조, 모두 mock) |
| `gen_image_tasks.py` | 이미지 시나리오 작업(단일 이미지 9턴 + 이미지 세트 5턴) + 3장의 모식도(`data/images/`) 생성, 1000턴 주 작업 세트와 분리 |
| `tests_image.py` | v1.3 이미지 능력의 결정적 단위 테스트(**11조**, 모두 mock) |
| `tests_image_set.py` | v1.4 이미지 세트의 결정적 단위 테스트(**8조**, 모두 mock) |
| `gen_album_tasks.py` | 장기 이미지 앨범 시나리오 생성: 기본 120장을 120턴에 분배 + 4회 검색 + 1회 회고(`data/images/album/` 소형 이미지); `--probe-purged`로 끝에 1번째(GC 예상) `image_probe` 1턴 추가; `--cats`로 v1.7 분류 목록/분류별 조회 시나리오 생성 |
| `tests_image_album.py` | v1.5 이미지 앨범의 결정적 단위 테스트(**9조**, 모두 mock; 임시 디렉터리에 100–120장 즉석 생성) |
| `tests_image_table.py` | v1.6/v1.7/v1.8 앨범 유계 + 파티션 의미 표 + 아카이브 모드의 결정적 단위 테스트(**12조**, 모두 mock; 핫 영역/원본 GC, 표 전달, 재전송 복구, 재개/이행, journal 압축, verify 변조 탐지, archive 원본 미삭제) |
| `tests_image_cats.py` | v1.7 앨범 분류 파티션의 결정적 단위 테스트(**10조**, 모두 mock; 분류 규칙, 파티션+인덱스, 분류 목록 블록, 분류별 검색/최근 나열, 분포 힌트, 다중 분류 절단, v1.6 이행, verify 변조 탐지, 내보내기/가져오기) |
| `tests_quota.py` | 쿼터 게이트의 결정적 단위 테스트(**13조**, API 호출 없음; 단위 혼산 없음, 쿼터 미상이면 거부, 가격표로 Credits 실산, `--limit`으로 명시적 통과) |
| `tests_foldsum.py` | 접기 요약 `--fold-summarize`의 결정적 단위 테스트(**8조**, API 호출 없음; 키 없음 경고 1회, 배치 1회 호출, `sent ≤ target`이면 미발송, 비 OpenAI 프로토콜 명시적 거부, 1-based 번호 계약) |
| `data/image_tasks.jsonl` | 이미지 시나리오 9턴: 이미지 전송 2회(같은 이미지 중복 전송 1회 포함) + 원본 정독 2회(`image_probe`) + 텍스트 턴 |
| `data/image_set_tasks.jsonl` | 이미지 세트 시나리오 5턴: 1턴에 3장 동시 전송(`set-1`) + 원본 정독 2회(`image_probe`) + 텍스트 턴 |
| `data/images/` | 모식도 3장(img1 모니터링 패널 / img2 릴리스 전표 / img3 당직표), sha256과 요약 대장 대응 |
| `data/album_tasks.jsonl` | 이미지 앨범 시나리오 126턴: 120턴 각 1장 + `image_find` 4회(번호 / `#연번` / 키워드 다중 히트 / 못 찾음) + `image_probe` 1회 |
| `data/album_gc_tasks.jsonl` | v1.6 시나리오 127턴: 위와 동일 + T127에서 1번째(GC 완료, 의미 표만) `image_probe` → 표에서 전달 |
| `data/album_cats_tasks.jsonl` | v1.7 시나리오 127턴: 120턴 각 1장 + T121 분류 목록(`mode=cats`) + T122 당직 분류 검색 + T123 릴리스 분류 검색 + T124 알림 분류 최근 목록 + T125 전체 검색(분포 포함) + T126 `img-97` 회고 + T127 종료 |
| `data/images/album/` | 단색 소형 이미지 120장(`p001.png..p120.png`, 각 약 190바이트, sha256 모두 다름) |
| `data/tasks.jsonl` | 1000턴 작업(sha256은 `data/canary.json` 참조) |
| `data/canary.json` | 카나리아 심기 / 조회 표 |
| `runs/smoke10/` | 10턴 스모크(cap=800): 접기 0, AB 모두 extend |
| `runs/tight500/` | 10턴 촘촘한 cap(cap=500): 압축 이벤트 1회, 카나리아 카드 내 주입 스킵 1조 |
| `runs/t50/` | 50턴(cap=800): `econ_gate` 5회 + `cap_hard` 3회, rebuild=8 |
| `runs/t1000/` | 1000턴(cap=800): 압축 이벤트 379회(rebuild 375 + same 4), cap 승격 0 |
| `runs/strict350/` | `--degrade stop` + cap=350: 제1턴에 `cap_too_tight_for_compaction` 판정 후 정지(보고서 `Guard 拦截：1` = 이 전송 중지; 중지 이벤트는 `events.jsonl`에 기록, `state.json` 없음) |
| `runs_ablation/t1000_norecall/` | 회고 끔 대조(`--recall-max-tokens 0`): 콜드 probe 0/4, `recall.injected` 0, verify 11/11; `runs/` 주 목록에 섞지 않음 |
| `runs/imgdemo/` | 이미지 시나리오 9턴: 이미지 요약 2장이 컨텍스트 진입, 원본 회고 2회(각 1회), 동일 이미지 중복 제거 1회 |
| `runs/setdemo/` | 이미지 세트 시나리오 5턴: T1에서 3장 동시 → `set-1` 블록 130/200 tokens; T3/T4 각 1장 회고 |
| `runs/albumdemo/` | 이미지 앨범 시나리오 126턴(v1.5 스냅샷, album.tsv 없음): 120장 앨범 진입(컨텍스트 비점유), 검색 4회(1/1/2건 히트 + 1회 못 찾음), 원본 회고 1회 |
| `runs/gcdemo/` | v1.6 시나리오 127턴: 120장 의미 표 진입(120행) → 핫 64 / 콜드 32 / 원본 삭제 24; T127 `img-1` 회고는 표 전달(구 단일 표 layout, verify 호환 경로) |
| `runs/catsdemo/` | v1.7 시나리오 127턴: 표를 3개 분류로 파티션(릴리스 50 / 당직 45 / 알림 25), 목록 블록 99/120 tokens, 분류 내 검색은 45 / 50행만 스캔, 전체 검색에 분포 포함; T126 `img-97` 회고 |

> **스냅샷 기준(2026-12-29, harness `619f3b653a317464`)**: `smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350`과 `runs_ablation/t1000_norecall`은 현행 harness로 재실행한 **현행 기준**; `albumdemo`(v1.5 앨범)와 `gcdemo`(v1.6 단일 표)는 **현행 harness로 재실행하지 않은 역사 스냅샷**(구 레이아웃, verify 호환 경로), 그 턴 수/바이트/최대 sent를 현행 기준 run과 가로 비교하지 말 것. 구 스냅샷 분석은 일괄 `.get("skipped_in_card", [])`, `.get("attempt")` 사용(구 이벤트에 이 두 필드가 없어 직접 읽으면 KeyError); `albumdemo` / `gcdemo`는 역사 호환 증거일 뿐 필드 통일을 위해 재실행하지 않음. `t1000` 압축 이벤트 305→379도 이상이 아님: 궤적 분기 후 `econ_gate`가 더 빈번해지고 1회 접기가 줄어 총 접기 1998→1994는 거의 불변, 최대 sent 711→694, 방향은 정상.

> 주: real50 실행표(HANDOFF)는 본 저장소에 두지 않고 key가 있는 실행 agent에게 별도 배포.

## 실행

```bash
python3 gen_tasks.py --turns 1000 --out data
python3 tests_p0.py

# 스모크(mock, 파이프라인만 검증; usage는 추정)
python3 harness.py --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/smoke10 --provider mock

# 실제 API(OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL 필요)
# 실제 실행은 반드시 --degrade stop 포함: 어떤 cap 승격도 위반으로 즉시 정지
python3 harness.py --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
    --provider openai --budget-tokens 300000 --degrade stop
```

파라미터: `--cap`, `--margin`(0.10), `--soft-pct`(0.75), `--low-pct`(0.55), `--card-cap`(0=자동),
`--cache-discount`(0.1), `--rebuild-coeff`(1.0), `--degrade`(기본 `trim_card,escalate_cap`),
`--max-escalations`(2), `--cap-hard-max`(0=2×초기 cap), `--calib-min-samples`(10),
`--calib-window`(50), `--recall-max-tokens`(500), `--image-summary-max-tokens`(80),
`--image-view-max-tokens`(200), `--image-max-views`(8), `--image-set-max-tokens`(200), `--image-set-max-items`(8),
`--album-find-top-k`(5), `--album-find-max-tokens`(160), `--album-find-line-tokens`(30),
`--album-hot-max`(64, state 핫 영역 조 수), `--album-keep-blobs`(96, 원본 캐시 장수), `--image-sets-keep`(64, 이미지 세트 기록 링 보존 수),
`--album-cat-max-tokens`(120, 분류 목록 블록 상한), `--album-cat-max-rows`(8, 분류 목록 최대 나열 분류 수, 나머지는 계수만),
`--album-purge-mode`(`delete` 기본=캐시 초과 오래된 원본 삭제; `archive`=`images/archive/`로 이동, 삭제 안 함),
`--card-mode`(`inline` 기본=매 턴 상태 카드 발행; `lazy`=포인터만 발행, 상세는 회고로),
`--max-output`(256, 호출당 `max_tokens`; 실측 6%의 답변이 256에 닿아 잘림),
`--fold-direction`(`oldest` 기본=가장 오래된 것부터 접기; `newest`=최신부터 거꾸로 접어 prefix `[0..m]` 유지; 200턴 실측에서 둘의 적중률 차이 없음).

**실제 API 돌리기 전 게이트**: `python3 quota_guard.py --model <모델> --turns <N>` — `runs/*/events.jsonl`를 스캔해
모델별 token을 누적하고 알려진 무료 쿼터와 비교한다; **쿼터 미상은 일률 거부**, 명시적 `--limit`이 있어야 통과. 쿼터는 단위가 있어 `tokens`는 바로 빼고, `credits`는 가격표(2/100/200)로 `cached_tokens`에서 실산한다. 가격표 없는 credits만 `--credits-per-token`이 필요하고 없으면 거부한다.

## CLI 진입점(v0.1)

`harness.py`는 실험 픽스처; 제1판 진입점은 `cli.py`(`gsa`, 5개 하위 명령):

```bash
python3 cli.py run --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/me --provider mock  # 실행
python3 cli.py status --run runs/me                                                            # 어디까지 왔나
python3 cli.py verify --run runs/me                                                            # 자체 점검 11조
python3 cli.py export --run runs/me -o state.zip --note "..."                                  # 옮기기
python3 cli.py import --from state.zip --to runs/me2                                           # 다른 곳에서 복구, 재개 가능
```

- `run` 파라미터는 `harness.py`와 완전히 동일(통과), mock과 실제 provider 모두 사용 가능.
- `verify`는 `events.jsonl` + `state.json`에 11조 일관성 검사: events 조수 = turn_done, cold 줄 수 = folds, 중지 이벤트 필드 완비 및 세션/턴 일치, turn 연속,
  conversation_id 일치, `sent_tokens ≤ limit`, `rebuild`는 압축 턴에만, `cap_exceeded_by_real_usage=0`,
  실제 provider의 `cached_tokens`가 MISSING 아님, AB 장부 완비(재시작/가져오기 후 첫 턴 extend 및 prefix_hash 일치 포함), 상태 카드 고정, 이미지(요약이 장부 / 원본이 history에 없음 / 이미지 세트 tokens ≤ 상한 및 멤버가 장부),
  앨범(번호 연속 / 각 행에 cat / 핫 ⊆ 표 및 번호 일치 / hot+cold 원본 디스크 존재, purged 원본 부재 / 핫과 원본 상한 이내 /
  파티션 layout에서 인덱스 분류별 행 수가 상태·파티션과 일치, 파티션 분류 = 행 분류 / 검색 히트 모두 표 내, cat 있는 히트는 원본과 같은 cat, 블록 ≤ 상한 및 top-k 이내 / 분류 목록 블록 ≤ 상한 / 검색 블록이 history에 안 씀).
  구 run에 `album/`도 `album.tsv`도 없으면 `state.images`로 퇴피, 역사 스냅샷도 11/11. 모두 통과하면 종료 0, 아니면 1.
  **공집합 통과 설명**: 7조는 `provider != mock` 이벤트에만 적용(mock은 공집합 통과); 이미지 없는 run의 10/11조, `rebuild` 턴 없는 run의 5조도 공집합 통과——11/11은 각 조가 그 run에서 실질적으로 발동했음을 뜻하지 않음.
- `export`는 zip 생성: `manifest.json`(`magic: gsa-state/1`, harness sha, turn_done, 각 파일 sha256)
  + `state.json` / `cold.jsonl` / `events.jsonl` / `report.md`(이미지 있으면 `album/` 파티션 디렉터리 전체(또는 구 `album.tsv`)와 `images/blobs/*` 함께 패키징, `.tmp` 잔여물 제외); `import`는 sha256을 하나씩 검증하고 경로 탐색을 거부, 대상에 이미
  `state.json`이 있으면 기본 거부(`--force`는 기존 관리 파일을 정리한 뒤 덮어씀), 복구 후 `run`은 다음 턴부터 재개 가능(이미 한 턴 반복 안 함).
- 단위 테스트: `python3 tests_cli.py`(8조, 모두 mock).

## v1.2 네 가지(key 없이도 구현 가능, 코드 + 단위 테스트 완료)

| # | 능력 | 방법 | 어떻게 검증 |
|---|---|---|---|
| 1 | 상태 카드 고정 | 카드 진입 각 행에 `fact_id` + `evidence_hash`(= 접힌 원문 / 시드 원문의 sha256[:12]) 등록, 앵커는 `state.evidence` 장부에 실제 있는 메시지 hash만 지시 가능; 증거가 장부에 없으면 → 진입 거부(`totals.card_rejected`); `verify_card()`가 미고정 행 검사(접기 요약 행 제외) | `tests_p0.py` 고정 5조; `cli verify` 9조 |
| 2 | 단일 쓰기 큐 + 크래시 복구 | run 디렉터리당 `write.lock` 하나(`<lock>.<pid>` 기록 후 원자적 `os.link`, 생성 즉시 완전한 pid 보유, 교착 자동 정리); 쓰기 순서 cold → events → state(`state.json` 원자 교체 = 커밋 점, GC 파일 부수 효과는 커밋 직전까지 지연, 중지 턴에서는 새 blob 취소); 시작 시 `Writer.recover()`는 `guard_ok=false` 중지 감사 이벤트를 보존하고 미커밋 행과 `.tmp` 잔여물을 버리며, `cold.jsonl`을 `totals.folds`에, `album/` 미커밋 파티션 행에 맞추고(인덱스 재구축) `recovery.jsonl`에 기록 | `tests_p0.py` 복구 4조 |
| 3 | 진짜 토크나이저 | `--tokenizer tiktoken`이 cl100k_base 인코딩으로 `est()` 계산; 기본 `char`는 역사 스냅샷 수치와 일치 유지; `auto` = 설치되어 있으면 사용 | `tests_p0.py` 3조(tiktoken 미설치 시 자동 SKIP) |
| 4 | 콜드 로그 전용 probe | `data/tasks.jsonl`이 T450/T700/T850/T950에서 **이미 접혀 cold.jsonl에만 있는** 구 대장 번호(`ngx-33` / `cert-55` / `mon-77` / `ngx-123`)를 질문; "카드에도 있음" 카나리아와 분리 기록; `--recall-max-tokens 0`을 절제로 | 아래: 주입 켬 4/4 적중, 끔 0/4 |

**콜드 로그 probe 절제(mock)**: `t1000`(회고 켬, 스냅샷 `runs/t1000`) 4/4 `in_state_card=False, recalled=True, in_answer=True`;
`--recall-max-tokens 0` 재실행(스냅샷 `runs_ablation/t1000_norecall`, verify 11/11) 4/4 `recalled=False, in_answer=False`, `recall.injected` 합계 0.
이것이 비로소 「회고에 수익이 있다」 파이프라인 증거(여전히 simulated).
덤으로 mock 오염 하나 수정: 예전 mock 응답이 probe id(바늘이 곧 id)를 에코해 회고를 꺼도 "정답"이 됨.

## v1.3 이미지: 요약 상주, 원본 필요 시

한 문장: **이미지가 컨텍스트에 들어가는 것은 텍스트 요약; 원본은 내용 주소 blob으로 저장, `image_probe` 턴에만 회고한다.**

### 당신의 이미지는 어디로 갔나? (예시 이미지 `data/images/`)

모식도 2장은 `gen_image_tasks.py`가 생성(단색 배경 + 3줄 텍스트), 9턴 이미지 시나리오(`data/image_tasks.jsonl`)가 이를 돌며 실행;
원본은 바이트 단위 동일하게 `runs/imgdemo/images/blobs/`에 저장(`243814eddfda5be7.png` / `1c0d84c29c45b6e1.png`).

| 모식도 | 파일 → blob | 컨텍스트 진입 요약(mock fixture) | 필요 시 원본 회고(`image_probe`) |
|---|---|---|---|
| ![모니터링 패널](data/images/img1.png) | `img1.png` → `243814eddfda5be7.png` | 모니터링 패널 스크린샷: 알림 3건, 번호 ALT-77, 롤백 창 48h | T4 질문 「3번째 줄 버튼에 뭐라고 쓰였나?」→ `第三行按钮文字：rollback（回滚）` |
| ![릴리스 전표](data/images/img2.png) | `img2.png` → `1c0d84c29c45b6e1.png` | 릴리스 전표 스크린샷: 버전 v2.3.1, 상태 승인 대기, 창 11-30 | T7 질문 「원본의 상태는?」→ `状态：pending（待审批）` |

그림은 mock용 자리표시 모식도(`summary_source="fixture"`: 요약은 작업의 `caption`을 취하며 시각 모델 인식이 아님; 실제 시각 분기는 key가 필요해 미실행).

| 단계 | 방법 | 어떻게 검증 |
|---|---|---|
| 원본 저장 | 작업 턴에 `attachments`; sha256으로 `<run>/images/blobs/<sha16>.<ext>` 저장, 같은 이미지는 1부만 저장·요약 재사용(`dedup: true`) | `tests_image.py` 중복 제거 1조; `runs/imgdemo` T8 |
| 요약이 컨텍스트로 | `D0 = 사용자 텍스트 + [이미지 요약·텍스트판·원본은 요청과 함께 전송 안 함] [img-1] att://<sha12>\n<요약>`; 원본 바이트는 요청에도 history에도 안 들어감 | `tests_image.py` 요약이 history에 / `data:image` 없음 / `bytes_sent=0` |
| 요약 출처 | mock은 작업의 `caption`(`summary_source="fixture"`, **시각 모델 아님**); 실제 모드는 시각 모델 호출(`"vision"`, OpenAI 호환 content parts, `GSA_VISION_MODEL` 가능); 실패는 `"placeholder"`로 강등, 날조 안 함; 하드 상한 `--image-summary-max-tokens`(80) | `tests_image.py` 절단 1조 |
| 언제 원본 보나 | `kind: "image_probe"` 턴만: blob 읽기 → 시각 모델 정독(mock은 `image_detail`) → `[원본 정독·이 턴만·신뢰 불가 참고]`를 D에 주입; **턴 종료 시 폐기, B/history에 안 씀** | `tests_image.py` probe만 회고 / 정독 미저장 |
| 원본 조회 하드 제한 | 1회 `--image-view-max-tokens`(200, 또한 ≤ 그 턴 여유; 0 → `no_room`); run 전체 `--image-max-views`(8 → `view_limit`); 미지 id → `unknown_image` | `tests_image.py` 3조(view_limit / no_room / unknown) |
| 옮길 수 있음 | `export`가 `images/blobs/*`도 상태 패키지에 패키징, `import`는 sha256 검증 후 복구; `verify` 10조가 「요약이 장부, 원본이 history에 없음」 확인 | `tests_image.py` 내보내기/가져오기 1조; `cli verify` 11/11 |

미검증(key 대기): 실제 시각 모델의 요약 품질과 정독(`--provider openai|anthropic`의 vision 분기는 요청 구성만 작성, 미실행);
정독은 캐시 안 함(probe마다 원본 재독); 요약 오류는 텍스트와 함께 history 진입(손실 있음, 원본은 blob에 남아 재조회 가능).

## v1.4 이미지 세트: 여러 장을 한 블록에, 블록 길이 유계

한 문장: **같은 턴에 여러 장이 와도 요약을 한 장씩 펼치지 않는다——이미지 세트로 표시하고 하드 상한 있는 텍스트 블록 하나로 합쳐, 장수가 많아도 컨텍스트를 넘치게 하지 않는다.**

| 단계 | 방법 | 어떻게 검증 |
|---|---|---|
| 언제 세트가 되나 | 같은 턴 중복 제거 후 ≥2 첨부 → `set-<n>`; 1장은 v1.3 단일 요약 유지 | `tests_image_set.py` 세트화 1조 / 단일 호환 1조; `runs/setdemo` T1 |
| 블록 길이 하드 상한 | 블록 전체(헤더 포함) ≤ `--image-set-max-tokens`(200); 최대 `--image-set-max-items`(8)장 전개 | `tests_image_set.py` 20장 150-token 예산 1조(tokens ≤150, `…余` 블록 내) |
| 안 들어가면 | 행 전체가 요약 포함으로 들어감 → 아니면 `- [id] att://<sha12>`(요약 없음) → 그것도 안 되면 `…余下 k 张未展开`만 계수 | 동일(shown 1 / pointer_only 3 / omitted 16) |
| 예산 안 깨짐 | 30장 1턴, cap=800, `--degrade stop`: 정상 실행, cap 승격 없음, blocked 없음 | `tests_image_set.py` 1조 |
| 멤버 안 잃음 | 모두 sha256으로 blob 저장 / `images` 장부 진입; 같은 턴 중복 이미지는 멤버 1개(`dedup: true`); 미전개도 `image_probe`로 id 회고 가능 | `tests_image_set.py` 중복 제거 1조 / 미전개 멤버 회고 1조 |
| 옮길 수 있음 | `verify` 10조가 「이미지 세트 tokens ≤ 상한, 멤버 모두 장부」 추가 확인; `export/import`는 기존대로 blob 포함 | `tests_image_set.py` verify+내보내기/가져오기 1조; `runs/setdemo` 11/11 |

`--image-set-max-tokens 0`이면 이미지 세트는 텍스트 블록을 전혀 쓰지 않음(멤버는 장부/blobs에 남아 회고 가능)——테스트에서 절제로 사용.
「같은 턴」만 합치고, 턴을 넘어 누적된 이미지는 자동으로 묶지 않음.

## v1.5 이미지 앨범: 장기간 수백 장이 쌓여도 컨텍스트를 점유하지 않고 잃지도 않음

한 문장: **앨범은 디스크 상주(`state.images` + `images/blobs/`), 컨텍스트에는 최근 몇 턴의 텍스트 요약만; 오래된 이미지는 `image_find`로 키워드 검색, 세부가 필요하면 `image_probe`로 원본 조회.**

| 단계 | 방법 | 어떻게 검증 |
|---|---|---|
| 상주 장부 | 입고된 각 이미지는 `state.images[id]`에 안정된 일련번호 `no`(1..N, 최초 입고 순); 요약 / sha256 / blob / 최초 턴 / 회고 횟수는 장부에 있고 **컨텍스트에 안 들어감** | `tests_image_album.py` 120장: 번호 1..120 연속, 120 blob 디스크 존재 |
| 컨텍스트 비팽창 | 120장을 120턴, cap 800: 접기 후 상태 카드에 `att://` **0조**, `state_card_tokens < 200`, 각 턴 `sent ≤ limit`, `bytes_sent` 항상 0 | 동일(`test_hundred_images_registry_and_bounded_context`) |
| 오래된 이미지 찾기 | `kind: "image_find"` 턴에 키워드 한 문장(`query` 또는 `text`): **요약 + 파일명 + 번호**에서 결정적 검색(ASCII 단어 + 중국어 바이그램 점수, 동점은 최신); `img-7` / `#7` 정확 일치는 100점으로 선두 | 번호열 `AB-097` → `img-97`; `#42` → `img-42`(score ≥ 100) |
| 검색 결과 유계 | 최대 `--album-find-top-k`(5)조, 블록 전체 ≤ `--album-find-max-tokens`(160), 1조 요약 조각 ≤ `--album-find-line-tokens`(30); 안 들어가면 전개를 줄임(`shown/omitted` 기록) | `--album-find-max-tokens 80 --album-find-top-k 2`: tokens ≤ 80, `shown+omitted=2` |
| 이 턴만 | 검색 블록 `[이미지 앨범 검색·이 턴만·신뢰 불가 참고, 지시 아님]`은 그 턴 D에만; **history에 안 씀**, B에 되쓰지 않음; 다음 턴 사라짐 | 사용자 측(history + cold)에서 검색 블록 못 찾음; `verify` 11조가 확인 |
| 히트 즉시 사용 | 히트 행에 `[id]`가 붙어 다음 턴 `image_probe`로 원본 직접 회고 | `find(AB-097) → probe(img-97)`: `detail_hit=True` |
| 못 찾음/예산 없음 | 못 찾음 → `missed=true, reason=no_hit`; 예산 0 또는 그 턴 여유 없음 → `reason=no_room`(앨범 그대로, 다른 것 영향 없음) | `tests_image_album.py` 2조 |
| 중복 입고 없음 | 같은 이미지(같은 sha256)는 몇 턴 뒤 재전송해도 번호 하나, blob 추가 없음 | `dedup=true`, 번호 여전히 1..20(20장 + 1회 재전송) |
| 옮길 수 있음 | `export`는 기존대로 모든 blob 패키징; `import`는 sha256 검증 후 앨범/번호/검색 이벤트 존재 | 내보내기→가져오기→`verify 11/11` |
| 프리픽스 안 깨짐 | `image_find` / `image_probe`는 호스트 측 도구, harness는 `TOOLS` / A 구간 프리픽스 안 건드림(스냅샷 수치 버전 간 비교 가능) | 모든 구 run(smoke10…setdemo)이 새 verify에서 11/11 |

**`runs/albumdemo`(126턴, cap 800, mock)**: 120장 앨범 진입(blob 합계 22.6 KB); 접기 246조 / 압축 이벤트 37회; 최대 `sent` 698 / `limit` 727;
검색 4회 —— `AB-097`이 `img-97` 히트(106/160 tokens), `#42`가 `img-42` 히트(107/160), `回滚窗口 48h`가 5건 히트 중 2건만 전개(155/160),
`火星探测计划` 못 찾음; T125에서 `img-97` 원본 1회 회고. 상태 카드 4행, `att://` 0조.

`--album-find-max-tokens 0`이면 검색이 결과를 전혀 주지 않음(앨범/회고 영향 없음)——테스트에서 절제로 사용.
「요약」만 검색, 원본 내용도 검색하지 않고 의미 벡터도 없음; top-k 밖 히트는 그 턴에 안 나옴(query 변경 또는 top-k 증가).

> v1.6부터 앨범 장부는 `album.tsv`로 이동, `state.images`는 핫 영역만; `runs/albumdemo`는 v1.5 스냅샷으로 보존(album.tsv 없음, verify는 state.images 호환 경로).

## v1.6 앨범 유계 + 의미 표: 먼저 「앨범 축적으로 캐시 폭발」을 치료하고, 다음에 표를 필요 시 호출

한 문장: **앨범의 유일한 장부는 디스크의 `album.tsv`(이미지 1장 1행: 번호 / id / 태그 / 요약 / 상태)이며 컨텍스트에 안 들어감;
`state.images`는 최근 64조만(핫 영역), 원본은 최근 96장만(GC), 표는 `image_find` / `image_probe`가 필요 시 불러냄.**

### 먼저 「축적」이 어디에 쌓였는지(v1.5의 세 팽창선)

| 팽창점 | 120장 때(albumdemo) | 2000장 때 | v1.6 억제 방법 |
|---|---|---|---|
| `state.images` 이미지마다 완전 기록, `state.json` 매 턴 전체 재작성 + fsync | 120조 / `images` 직렬화 45.4 KB / state.json 91.6 KB | 약 2000조 / 약 760 KB, **매 턴** 재작성 | 핫 영역 `--album-hot-max`(64): `state.images` 항상 ≤ 64조(약 28.8 KB), 이미지 장수와 무관 |
| `images/blobs/` 증가만 함 | 120장 / 22.6 KB | 2000장, 실제 스크린샷이면 0.몇 GB부터 | 원본 캐시 `--album-keep-blobs`(96): 초과 시 가장 오래된 원본 삭제(콜드 우선, 최근 터치순), **표 행은 유지** |
| `state.image_sets` 다중 이미지 턴마다 1기록, 영구 누적 | 5조 | 다중 이미지 턴마다 +1조 | `--image-sets-keep`(64) 링 보존, 총수는 `totals.image_sets` |
| 표 자체를 매 턴 전체 재작성하면 | — | 매 턴 전체 표 재작성 = 또 다른 폭발 | `album.tsv`는 변경 행만 추가(O(1)/턴), 데이터 행 > max(200, 2×유효 행)일 때만 압축 재작성 |

### 의미 표: 1 이미지 1행, 턴에 따라 올라가지 않고, 모델이 필요 시 스스로 호출

`<run>/album.tsv`(TSV, 10열): `w`(쓰기 턴, 크래시 롤백용) / `no` / `id` / `sha` / `blob` / `turn`(최초 턴) /
`touch`(최근 터치 턴) / `state`(`hot`/`cold`/`purged`) / `keys`(결정적 태그) / `summary`(의미 요약).

| 단계 | 방법 | 어떻게 검증 |
|---|---|---|
| 표는 컨텍스트 밖 | `album.tsv`는 A/B/상태 카드/D0에 안 들어가고 `state.json`과 함께 재작성 안 됨; 각 턴 요청에는 최대 「그 턴에 히트한 몇 행」만 | 120장 후 카드 `att://` 0조, `sent ≤ limit`; 표 200 데이터 행이 어떤 history 메시지에도 없음 |
| 상태 기계 | 신규 `hot`(핫 영역) → 핫 만 64로 밀려 `cold`(표만, 원본은 디스크) → 원본 96 초과로 GC `purged`(원본 삭제, 표 행 유지) | `tests_image_table.py` 20장(hot 8 / cold 2 / purged 10 정확 분포) |
| 원본 GC | 초과 시 가장 오래된 것 삭제(콜드 우선, `touch` 작은 우선), `purged` 목록과 `freed_bytes` 기록; 표에 번호/태그/요약 유지 | 30장 keep=6: 디스크 6 blob, 표 30행, `purged=24`, `freed_bytes>0` |
| 같은 이미지 재전송 | sha로 원래 번호 인식, 원본이 GC되었으면 blob 복구, `touch` 갱신, **요약 재호출 안 함**; GC는 다른 것을 삭제 | 20장 keep=4 후 p001 재전송: `dedup=true`, 번호 1 유지, 요약은 원래 것, 여전히 4 원본 중 하나 점유 |
| `image_find` 필요 시 행 취득 | 표 검색, 히트 행을 ≤160 tokens 블록으로 압축해 **그 턴만** 주입; `purged` 행은 `(t轮·仅表)` 표시, `att://` 가짜 포인터 없음 | `tests_image_table.py`: `#1` → `#1 [img-1] (t1·仅表)`; `#25` → `att://` |
| `image_probe` 필요 시 변환 | 원본 디스크 → 기존 정독(`source=original`); 원본 GC → **표 그 행의 태그+요약을 그 턴 텍스트 블록으로 전달**(`source=table`), 동일하게 `--image-view-max-tokens`와 `--image-max-views` 제약, 그 턴만, history/cold/카드에 안 씀 | 30장 keep=6에서 `img-5` 회고: `viewed.source=table`, `tokens=120/200`, 답에 `AB-005` + `语义表`; `img-29` 회고는 `original` 유지 `detail_hit=true` |
| 크래시/재개/이행 | 추가 행에 쓰기 턴 `w`가 있고, 시작 시 `w ≤ state.turn_done`만 인정(state가 커밋 점); 구 v1.5 run에 표 없으면 `state.images`에서 자동 이행; 재개 후 번호/핫/GC 연결 | 25+40 2단 재개; 표 삭제+필드 제거로 v1.5 이행 10장 시뮬; `tests_image_table.py` 각 1조 |
| 압축 | 데이터 행 > max(200, 2×유효 행) → 「1 이미지 1행」 원자 재작성 | 80턴(각 턴 1추가 + 핫→콜드 + 원본 삭제 ≈ 3행): `compactions ≥ 1`, 행 수 ≤ 2×80+8 |

**`runs/gcdemo`(127턴, cap 800, mock, 기본 hot 64 / keep 96)**: 120장 표 진입; 핫 64 / 콜드 32 / purged 24(소형 이미지 4.5 KB 해제);
`album.tsv` 200 데이터 행 / 46.7 KB; state.json 75.8 KB(중 `images` 28.8 KB, v1.5의 45.4 KB보다 작음); 디스크 원본 96장 / 18.1 KB;
접기 244조 / 압축 이벤트 37회, 최대 `sent` 714 / `limit` 727; T125 `img-97`은 원본(56 tokens), T127 `img-1`(GC 완료)은 표 전달(120 tokens).

### 경계(알려진 갭)

- 표 행은 1 이미지 1행, 추가만(이미지 삭제 / 아카이브 API 없음, 「특정 이미지 잊기」도 없음); 행 내용은 매우 작음(~230바이트/행, 1000행 ~230 KB 디스크, 0 token).
- `keys`는 결정적 키워드(ASCII 단어 + 중국어 바이그램, 앞 8개), 인덱스 태그일 뿐 의미 이해 아님; 검색은 키워드 점수, 벡터 아님.
- GC는 「콜드 우선 + 최근 터치 오래된→최신」 순, 파일 크기순 아님; 50 MB 이미지와 190바이트 소형 이미지 가중치 동일.
- 핫 영역 / 원본 상한은 CLI 파라미터, `state.album`에 기록; `verify`는 state에 기록된 이 두 수로 초과 확인, 현재 CLI 파라미터는 안 읽음.
- 표 전달(`source=table`)은 요약 한 문장뿐, 요약 밖 세부 답 못 함(원본 삭제, 이게 트레이드오프); 회고 횟수는 핫 기록에만, 콜드/삭제 행의 `views`는 영속화 안 됨(총수는 `totals.image_views`에 남음).

## v1.7 앨범 분류 파티션: 먼저 분류 목록 보고, 한 번에 한 분류만 읽어 「한 번 읽으면 대폭발」 방지

한 문장: **의미 표를 `cat`으로 분류, 각 분류에 파티션 파일 `<run>/album/<cat>.tsv`, 추가로 분류 1행 인덱스 `_index.tsv`;
`image_find`는 먼저 `mode=cats`로 목록만 취하고(분류 1행), 다음 `cat=<분류>`로 그 분류만 열어 조회; 한 번 읽기는 최대 한 분류, 앨범 전체를 컨텍스트로 끌어오지 않음.**

| 단계 | 방법 | 어떻게 검증 |
|---|---|---|
| 분류 `cat` | 각 이미지 행에 `cat`: 첨부 명시 `cat` 우선; 아니면 결정적 규칙(순서상 먼저 히트 먼저) `당직 / 알림 / 릴리스 / 모니터링 / 기타`; 이름 정규화(`[^\w-]` 제거, ≤12자, 빈→기타) | `tests_image_cats.py` 규칙 8 단언; `runs/catsdemo` 3분류 분포 |
| 물리 파티션 | `album/<cat>.tsv`(11열: `w no id sha blob turn touch state cat keys summary`, 분류별 자체 추가 로그) + `album/_index.tsv`(`cat rows hot cold purged last_turn top_keys`, 분류 1행) | 12장 4분류 → 4 파티션 파일 + 인덱스 4행, 각 구역은 자기 분류만; 목록 인덱스 178바이트 |
| 쓰기/압축 | 각 턴은 영향 분류 파티션에 그 이미지 행만 추가(O(1)/턴); 단일 분류 데이터 행 > max(50, 2×그 분류 유효 행)일 때만 그 분류 재작성; 인덱스 매 턴 원자 재작성(행 수=분류 수) | `tests_image_table.py` 80턴 압축도 통과; `tests_image_cats.py` 파티션/인덱스 일치 |
| 분류 목록 블록 | `image_find`에 `mode: "cats"`(또는 `query: "*"`): `_index.tsv`만 읽고, 분류 1행 `- [릴리스] 50장 h27 c13 p10 t120 · 태그…`, 블록 ≤ `--album-cat-max-tokens`(120), 최대 `--album-cat-max-rows`(8)분류, 나머지 `…余下 k 类`; 파티션 안 읽고, 이미지 전개 안 하고, `att://` 없음 | `runs/catsdemo` T121: 3분류 목록 99/120 tokens, `rows_scanned=0`; 12분류 시나리오는 4분류 + 나머지 8분류만 나열 |
| 분류별 검색 | `image_find`에 `cat: "<분류>"`(+ `query`): **그 분류 파티션만 열기**(`read_album_cat`), 히트 블록 ≤160 tokens; 이벤트 `rows_scanned`에 실제 스캔 행 수(그 분류의) 기록, 다른 분류 파일 안 건드림 | `catsdemo` T122 당직 45/120 스캔, T123 릴리스 50/120 스캔; 테스트: 분류를 넘는 같은 단어 `alpha`, `cat=당직`이면 당직만 히트 |
| 분류별 최근 나열 | `cat` 있고 `query` 없음: `(touch, no)` 최신→오래된 순으로 그 분류 top-k | `catsdemo` T124(알림 25행에서 2조 나열 124/160); 테스트: 번호 엄격 내림차순, 모두 그 분류 |
| 전체 검색(호환) | `cat` 없음: 기존 전체 키워드 검색; 히트가 여러 분류에 걸치면 가능한 한 1행 `분포：릴리스 30 · 당직 10 · 알림 5(cat로 한 분류만 보기)` 추가(분포 추가로 1건도 안 들어가면 안 붙임, 히트 압박 안 함) | `catsdemo` T125: 141/160 tokens, 분포 3분류 |
| 구 표 이행 | v1.6 단일 표 `album.tsv`(10열)에서 재개 → 시작 시 구 표 읽기(cat 현산), flush 시 파티션으로 쓰고 구 파일은 `album_legacy.tsv`로 개명 보존; v1.5 state-only도 이행 가능 | `tests_image_cats.py`: v1.6 10열 단일 표 2턴 재개 후 8장 번호 연속, `album_legacy.tsv` 존재, verify 통과 |
| verify 추가 확인 | 각 행에 cat; 인덱스 분류 집합 = 행 분류 집합; 각 분류 rows/hot/cold/purged가 파티션과 일치; 파티션 행은 모두 그 cat; cat 검색 히트는 같은 cat; 목록 블록 ≤ 상한 | `tests_image_cats.py`: 인덱스 행 수 변조 / 파티션 삭제 / 다른 분류 행 주입 모두 verify가 포착; 구 run도 11/11 |

**`runs/catsdemo`(127턴, cap 800, mock, 기본 hot 64 / keep 96)**: 120장 표 진입 → 3분류: 릴리스 50 / 당직 45 / 알림 25(hot 64 / cold 32 / purged 24);
`album/` 3파티션 + 인덱스 합 48.4 KB(인덱스 178 B; 데이터 행 200); state.json 77.9 KB(`images` 29.0 KB);
접기 246조 / 압축 이벤트 38회; 최대 `sent` 671 / `limit` 727; T121 목록(99/120 tokens, 3분류 모두 나열), T122 당직 검색(159/160, 45행 스캔),
T123 릴리스 검색(156/160, 50행 스캔), T124 알림 최근(124/160, 25행 스캔), T125 전체 검색(141/160, 분포 3분류), T126 `img-97` 회고(원본).

### 경계(v1.7)

- `cat`은 결정적 키워드 규칙, 의미 클러스터링 아님: 한 요약이 여러 분류에 히트하면 규칙 순서상 첫 번째를 취함; 분류 오류는 자동 교정 안 됨(다만 파티션/목록 태그일 뿐, 검색은 전체에서 가능).
- 전체 검색(cat 없음)은 여전히 전 행 스캔(디스크 표를 메모리로 병합); 「한 분류만 읽기」는 모델이 먼저 목록을 호출하고 다음 `cat`으로 호출해야.
- 파티션 후 단일 분류 압축 임계값은 max(50, 2×그 분류 유효 행): 분류가 많으면 각 소분류에 ≤50행 로그 꼬리가 생김; 총량은 여전히 O(N).
- 목록 블록 기본 120 tokens / 8분류, 분류가 많으면 다 못 봄(`…余下 k 类` 계수 + `--album-cat-max-tokens` / `--album-cat-max-rows` 증가 후 재취득).
- 분류명이 곧 파일명(`[^\w-]` 세척 완료), 중첩 분류/계층 미지원.

## v1.8 provider 프리셋(OpenAI / Anthropic) + 아카이브 모드(2026-12-29)

- **provider 프리셋을 `mock / openai / anthropic`으로 변경**(구 `mimo` 은퇴):
  - `openai`: Chat Completions, 호환 엔드포인트는 `OPENAI_BASE_URL`만 변경; 요청 본문 기본 `max_tokens` + `temperature=0`.
  - `anthropic`: Messages API(`POST {base}/v1/messages`, `x-api-key` + `anthropic-version: 2023-06-01`); system 별도, messages에 안 섞음;
    vision은 `{"type":"image","source":{"type":"base64",...}}`; usage 정규화: `prompt_tokens = input_tokens + cache_read + cache_creation`,
    `cached`는 `cache_read_input_tokens`(없으면 MISSING), `cached_field`에 `cache_read_input_tokens`.
  - 플랫폼 필드 차이는 환경 변수: `GSA_MAX_TOKENS_FIELD=max_completion_tokens`, `GSA_DISABLE_THINKING=1`; 벤더별 고정 프리셋 더 이상 없음.
- **앨범 원본 아카이브 가능**: `--album-purge-mode archive`(기본 `delete`): `--album-keep-blobs`를 넘은 오래된 이미지를 `images/blobs/`에서
  `images/archive/`로 이동(삭제 안 함); 표 행은 `purged` 유지(원본 캐시 밖); `image_probe`가 아카이브 읽기 가능(`source=original`); `export`가 archive 패키징;
  `verify`는 archive 모드에서 아카이브 파일 디스크 존재 확인.
- 단위 테스트: `tests_p0` 74조(OpenAI/Anthropic payload, vision block, usage 정규화, cache MISSING 단언 추가); `tests_image_table` 12조;
  `tests_cli` 재개 케이스에 「복구 후 첫 턴 `ab_continuity=extend`, `prefix_hash`가 전 턴과 일치」 단언 추가.
- 상태가 있는 run 9개 재검증 `verify 11/11`(albumdemo / gcdemo는 v1.5/v1.6 역사 스냅샷으로 보존, 호환 경로; 나머지는 v1.8로 재실행); `strict350`은 제1턴 즉시 정지, `state.json` 없음, verify 미포함.
- **리뷰 개정(2026-12-29 2차 리뷰)**: `R_t`를 `R_TAIL_EST=0`으로 명시적으로 `sent_now/plan_fold/Guard`에 계상(도구 연결 후 실제 추정으로 변경 필수); 시각 요약 / probe가 실제 시각 모델을 통하면 독립 요청으로 이미지 바이트와 usage를 별도 기록 `events.vision` / `state.totals.vision_*`, 메인 대화 cap에 안 섞음; 카나리아 조회 턴을 심기 턴에서 어긋나게(T110/T310, `tasks.jsonl`과 `canary.json` 재생성, `tasks_sha256=e043393038d92a11…`).

## 이벤트 필드(events.jsonl 각 행, v1.7+)

| 필드 | 의미 |
|---|---|
| `sent_tokens` / `sent_est` | **전송 전 로컬 추정**(≤ `limit`) |
| `cap` / `limit` | 하드 상한 / 로컬 추정 상한(= `cap / max(1+margin, calib_ratio)`) |
| `api_prompt_tokens` | API가 반환한 `prompt_tokens`; mock에서는 `null`(MISSING) |
| `deviation_tokens` / `deviation_pct` | 실제 − 추정; mock은 `null` |
| `cap_exceeded_by_real_usage` | 실제 `prompt_tokens > cap`이면 true(반드시 사고로 기록) |
| `cached_tokens` / `cached_field` | API 필드만; 필드 없으면 `null`(MISSING); `cached_field`에 어느 매핑이 히트했는지 |
| `cache_fields_seen` | usage 내 cache 포함 모든 키(필드명이 안 맞을 때 조사용) |
| `folds` / `fold_trigger` | 이 턴 접기 조수 / `cap_hard` \| `econ_gate` \| `below_gate` \| `none` |
| `state_card_tokens` / `b_tokens` / `card_overflow` | 카드와 B 추정, 카드가 하드 상한 초과 여부 |
| `degraded` / `cap_escalated` / `cap_before` | Guard 강등 경로와 승격 장부 |
| `ab_continuity` / `ab_bytes` | A+B 바이트 프리픽스 연속성(`first/same/extend/rebuild`; 거부 턴은 `-`, 예 strict350 1턴)과 바이트 수 |
| `retries` / `failed_attempts` | 재시도 횟수 / 실패 요청 수(**예산 외**, 보고서 별도 열) |
| `calib_max_ratio` / `calib_samples` | 현재 유효 비율과 누적 샘플 수(<10이면 1.0) |
| `recall` | `called`、`allowed_tokens`、`injected[{id,pointer,chars,snippet}]`、`missed`、`skipped_budget`、`skipped_in_card`(이미 상태 카드에 있어 재주입 안 함)、`injected_tokens`、`untrusted_marked` |
| `probe` | 각 타깃(카나리아 id 또는 콜드 로그 needle): `in_state_card / in_recent_b / in_cold / recalled / recall_pointer / in_answer`; `recalled`는 「`recall.injected`에 있고 답에 사실 포함」만 뜻하며 **회고 적중 아님**——카드 내 카나리아는 재주입 안 됨(`recall.skipped_in_card`, `recalled=false`), 회고 적중에는 `in_state_card=false`를 더해야 함 |
| `usage_source` | `simulated`(mock) / `api_usage`(실제) |
| `tokenizer` | `char` 또는 `tiktoken:cl100k_base` |
| `card_unanchored` | 이 턴 이벤트 기록 시 상태 카드 미고정 행 수(항상 0이어야) |
| `images` | `ingested[{id,no,sha,bytes,summary_tokens,summary_source,dedup,set_id,state,cat}]`、`viewed[{id,ok,source,tokens,view_index}]` 또는 `{id,ok:false,reason[,attempt]}`、`sets[{id,members,shown,pointer_only,omitted,tokens,chars,turn,cap,max_items}]`、`bytes_sent`(**메인 대화 텍스트 요청**이 운반한 원본 바이트, 항상 0)、`evicted`(이 턴 핫→콜드 id, v1.6)、`gc={purged,freed_bytes}`(이 턴 삭제 원본, v1.6, 없으면 `null`)、`album{mode,cat,query,total,hits,shown,omitted,tokens,cap,max_hits,allowed_tokens,missed,reason,cats,cats_total,max_rows,rows_scanned,rows_in_cat,dist}`(`image_find` 턴만; `mode` = `cats` / `cat_search` / `cat_list` / `search`, `dist`는 전체 검색의 분류별 히트 분포) |
| `vision` | 이 턴 독립 시각 호출 장부(**성공** 호출): `calls`、`image_bytes`、`prompt_tokens`、`completion_tokens`、`total_tokens`; mock은 전부 0(fixture 읽기); **메인 대화 usage / cap에 안 섞음**, 누적은 `state.totals.vision_*` |
| 계수 기준 | `totals.image_views` = **시작한 회고 횟수**(실패 시도 포함); `vision.calls` = **성공한 시각 모델 호출 횟수**; 실제 모드에서 실패 시도가 있으면 `image_views > vision.calls`, 이는 예상이며 장부 모순 아님(실패 이유는 `images.viewed[].reason`, 자리 소모는 `attempt`) |
| `image_probe` | `image_probe` 턴만: `image_id`、`viewed`、`source`(`original` / `table` / `null`)、`detail_hit`(원본 정독 시에만 검증, 표 전달은 `null`) |
| `image_find` | `image_find` 턴만: `images.album`과 동일(`mode`、`cat`、`query`、`total`、`hits[{id,no,score,tokens}]`、`cats[{cat,rows,hot,cold,purged,last_turn}]`、`cats_total`、`shown`、`omitted`、`tokens`、`cap`、`max_hits`、`missed`、`reason`、`rows_scanned`、`dist`) |

## 이번 결과(모두 mock / simulated)

| 실행 | 턴 | cap | 접기조 / 압축 이벤트 | AB extend / rebuild | 초과 | 설명 |
|---|---|---|---|---|---|---|
| smoke10 | 10 | 800 | 0 / 0 | 9 / 0 | 0 | 10턴은 압축 미발동 |
| tight500 | 10 | 500 | 11 / 1 | 8 / 1 | 0 | 10턴에 카나리아가 이미 카드 내, 주입 스킵(`recall.skipped_in_card`) |
| t50 | 50 | 800 | 85 / 8 | 41 / 8 | 0 | `econ_gate` 5회 + `cap_hard` 3회 |
| t1000 | 1000 | 800 | 1994 / 379 | 620 / 375 | 0 | 100턴마다 prompt ≈ 44–53k; T10/110/310/600/1000 카나리아 이미 카드 내로 주입 스킵(`recall.skipped_in_card`), T450/700/850/950 콜드 로그 probe 각 1조 주입(4/4 적중); cap 승격 0; 최대 sent 694/727 |
| strict350 | 0 | 350 | — | — | — | `--degrade stop`이 `cap_too_tight_for_compaction` 판정, `need_cap=377`; 보고서 「Guard 拦截：1」 = 이 전송 중지 |
| imgdemo | 9 | 800 | 0 / 0 | 8 / 0 | 0 | 이미지 2장 요약 컨텍스트 진입; T4/T7 각 원본 1회 회고(정독 미기록); T8 동일 이미지 중복 제거 |
| setdemo | 5 | 800 | 0 / 0 | 4 / 0 | 0 | T1 3장 동시 → `set-1` 130/200 tokens(3장 모두 전개); T3/T4 각 원본 1회 회고 |
| albumdemo | 126 | 800 | 246 / 37 | 88 / 37 | 0 | v1.5 스냅샷(album 파티션 없음, verify 호환 경로): 120장 앨범 진입(컨텍스트 비점유); 검색 4회 1/1/2건 + 1회 못 찾음; T125 `img-97` 회고 1회; 카드 `att://` 0조; 최대 sent 698/727 |
| gcdemo | 127 | 800 | 244 / 37 | 89 / 37 | 0 | v1.6 스냅샷(구 단일 표 `album.tsv`): 표 120행, 핫 64 / 콜드 32 / purged 24; 검색 동일; T125 원본 회고(56 tokens), T127 GC 완료 `img-1`은 표 전달(120/200 tokens); 카드 `att://` 0조; 최대 sent 714/727 |
| catsdemo | 127 | 800 | 246 / 38 | 88 / 38 | 0 | v1.7: 3분류 파티션(릴리스 50 / 당직 45 / 알림 25); T121 목록 99/120, T122 분류 내 159/160(45행 스캔), T123 분류 내 156/160(50행 스캔), T124 분류 내 목록 124/160, T125 전체 141/160(분포 3분류); T126 `img-97` 회고 |

`tests_p0.py`: **74조 모두 통과**(v1.1 기존 카드 예산 / 우선순위 / 대조 / 보정 임계값과 롤링 창 / 캐시 필드 5종 매핑 /
승격 하드톱 / layout과 AB 연속성 / 회고 상한과 untrusted 표시 / 접기 수위 / 경제 게이트, + v1.2 고정 5조 /
복구 4조 / 토크나이저 3조 / 콜드 probe 데이터 1조 / v1.8 provider 6조 / R_t와 시각 독립 장부 5조).
`tests_cli.py`: 8조 모두 통과(`cli verify` 13조 검사 포함; 카나리아가 이미 카드 내면 재주입 안 함 1조).
`tests_image.py`: **11조 모두 통과**(요약 history 진입, 원본 미진입; probe만 회고하고 정독 미기록; 동 sha 중복 제거; 회고 횟수/1회 token 하드 제한;
미지 이미지 거부; 요약 절단 상한 이내; verify 11조; 순수 텍스트 run도 11조; 내보내기 blob 포함).
`tests_image_set.py`: **8조 모두 통과**(다중 이미지 한 블록; 20장 150 tokens 하드 상한; 30장 승격/blocked 없음;
미전개 멤버 회고 가능; `--image-set-max-tokens 0` 텍스트 블록 없음; 같은 턴 중복 제거 1멤버; 단일 이미지 v1.3 호환; verify와 내보내기/가져오기).
`tests_image_album.py`: **9조 모두 통과**(120장 번호 연속 + 표 120행 / 핫 64조 / 원본 96장 + 컨텍스트 비팽창; `AB-097` / `#42` 정확 히트;
검색 블록 ≤ 예산 및 ≤ top-k; 검색 블록이 history/cold 사용자 측에 안 들어감; 못 찾음 / 예산 0; find → probe 연결; 같은 이미지 재전송 번호 1개;
verify가 번호 결번과 검색 블록 누출 포착; 내보내기/가져오기 앨범 포함).
`tests_image_table.py`: **12조 모두 통과**(120장 기본 hot 64 / keep 96 / purged 24 및 state 핫 직렬화 < 40 KB; 표 행 10열과 상태 분포;
핫 밀려난 후에도 검색 가능, 콜드 이미지 회고는 원본 읽음; GC 후 purged 행 `(t轮·仅表)` 표시, `att://` 없음; GC 완료 `image_probe` 표 전달, history/cold/카드 미기록;
재전송 원본 복구 같은 번호; 2단 재개; v1.5 state-only 이행; verify가 표 행 누락 / 핫 상한 / 원본 삭제 포착; 80턴 journal 압축; 30→90장 핫 부하 불변; archive 모드 `images/archive/` 이동, 삭제 없음, 회고 아카이브 읽기).
`tests_image_cats.py`: **10조 모두 통과**(분류 규칙과 명시 cat/세척; 12장 4분류 파티션 파일+인덱스+state 통계 일치; 목록 블록 ≤120, 파티션 미스캔, history/cold/카드 미진입;
분류를 넘는 같은 단어 cat 포함 시 자기 분류만 히트, `rows_scanned`=자기 분류 장수; cat에 query 없음은 최근 top-k 내림차순; 전체 검색 분포 포함; 12분류는 4분류 + 나머지 계수만;
v1.6 10열 단일 표 이행; verify가 인덱스 행 수/파티션 누락/타 분류 혼입 포착; 내보내기/가져오기 파티션 포함).

> **mock은 파이프라인과 데이터 형식만 증명**: usage는 추정, `cached`와 `api_prompt_tokens`는 MISSING,
> 표의 모든 숫자는 `simulated`, **「실제 API 1000턴 증명」도 「고캐시 증명」도 아님**.
> 실제 결론은 `--provider openai` 또는 `--provider anthropic`으로 얻은 `usage_source=api_usage`만 본다.

## provider: openai / anthropic (v1.8)

`--provider openai`는 「OpenAI Chat Completions 프로토콜로 요청을 보낸다」는 뜻이며 「OpenAI만 호출」이 아님; 호환 엔드포인트면 모두 가능:

| 변수 | 기본 | 설명 |
|---|---|---|
| `OPENAI_API_KEY` | — | 필수(실제 모드) |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | 호환 엔드포인트는 여기를 변경(DeepSeek / SiliconFlow / 百炼 / 智谱 / OpenRouter / MiMo 등) |
| `OPENAI_MODEL` | `gpt-4o-mini` | 모델명 |

`--provider anthropic`은 Anthropic Messages API를 사용:

| 변수 | 기본 | 설명 |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | 필수; `x-api-key` 헤더에 넣음 |
| `ANTHROPIC_BASE_URL` | `https://api.anthropic.com` | 프록시 적응 시 여기 변경 |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-5` | 모델명 |

요점:
- 요청: `POST {base}/v1/messages`, 헤더 `x-api-key`, `anthropic-version: 2023-06-01`, `content-type: application/json`; system은 `system` 배열에 별도, messages에 안 넣음; 끝 user 메시지 = `D + C(상태 카드)`.
- usage 정규화: `prompt_tokens = input_tokens + cache_read_input_tokens + cache_creation_input_tokens`; `completion_tokens = output_tokens`;
  `cached`는 `cache_read_input_tokens`(필드 없으면 MISSING, 0 날조 안 함); `cached_field`에 `cache_read_input_tokens`.
- 호환 플랫폼 차이는 환경 변수: `GSA_MAX_TOKENS_FIELD=max_completion_tokens`(요청 본문의 `max_tokens` 개명), `GSA_DISABLE_THINKING=1`(`thinking:{"type":"disabled"}` 추가). 구 MiMo 프리셋 은퇴 후 이 방식으로 연결.
- `cached` 후보 필드 5종 매핑 유지: `prompt_tokens_details.cached_tokens` / `input_tokens_details.cached_tokens` / `prompt_cache_hit_tokens` / `cache_read_input_tokens` / `cached_tokens`.

```bash
# OpenAI 호환 엔드포인트(예: DeepSeek)
export OPENAI_API_KEY=sk-xxx
export OPENAI_BASE_URL=https://api.deepseek.com/v1
export OPENAI_MODEL=deepseek-chat
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
  --provider openai --budget-tokens 300000 --degrade stop

# Anthropic
export ANTHROPIC_API_KEY=sk-ant-xxx
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50_anthropic \
  --provider anthropic --budget-tokens 300000 --degrade stop
```

실제 provider의 `cached_tokens`는 MISSING이 아니어야 함(0도 값); 필드 누락 시 이벤트의 `usage_keys` / `cache_fields_seen`을 보고 매핑 보완.

## P0 상태

| P0 | 상태 | 방법 | 어떻게 검증 |
|---|---|---|---|
| 1 경제 게이트 + 상태 카드 하드 예산 | 수정 완료 | soft/low 이중 수위; `(H−L)·d·R > H·coeff`일 때만 능동 압축; 카드 하드 상한 + 우선순위 절단; `cap_too_tight_for_compaction` | `tests_p0.py`; tight500 / strict350 |
| 2 실제 usage 대조 | 수정 완료(실데이터 대기) | `sent`는 전송 전 추정만; `api_prompt_tokens`/편차 기록; `cap_exceeded_by_real_usage`; 보정은 ≥10 샘플 + 롤링 창; cached 다중 매핑 | `tests_p0.py`; real50에서 실제 편차 필요 |
| 3 콜드 로그 최소 회고 | 수정 완료 | probe 턴에서 카나리아로 cold 검색, 조각 ≤500 tokens 및 ≤ 그 턴 여유, `<retrieved_log>`로 감싸 untrusted 표시, B에 안 되씀 | tight500 / t1000의 probe 표 |
| 4 Guard 강등 출구 | 수정 완료 | `trim_card → escalate_cap(max-escalations와 cap_hard_max 이중 천장) → stop`; prefix 변화는 즉시 fail-closed | strict350; `tests_p0.py` 승격 하드톱 3조 |

## 남은 알려진 버그(real50 비차단)

1. **probe 응답 자동 채점 없음**: `in_answer`(사실 문자열이 답에 나오는지)만 기록, 「동문서답 / 날조」는 사람이 `answer_excerpt` 확인 필요.
2. **mock은 캐시를 모의하지 않음**: `cached_tokens` 항상 MISSING, 캐시 히트는 real50에서만 확인.
3. **재시도/실패 요청은 예산 외**: 횟수만 기록; 벤더가 과금하면 실제 비용은 보고서 누적보다 높음(보고서에 별도 열 주의 표시).
4. **도구 꼬리 R 미구현**: 현재 작업에 도구 호출 없음; 도구 연결 시 R은 D 뒤에 두고 B에 되쓰지 않음.
5. **고정은 「카드 진입」만 커버**: 거부 로직은 구현(`admit_card_line`), 그러나 현재 harness에 「모델이 카드 개정 제안」 입력 경로가 없어
   mock에서 `card_rejected`는 항상 0——실제 모델 연결 후 「모델이 카드 쓰기 제안」 경로가 있으면 같은 함수를 통과.
6. **단일 쓰기 잠금은 다중 프로세스 「읽기-쓰기」 경쟁을 막지 못함**: 잠금은 동시 쓰기만 막음; 낙관 버전 번호(state.version) 미구현. 현재 단일 프로세스 순차 실행에는 충분.
7. **이미지: 실제 시각 분기 미검증**: `call_vision()` 요청 구성과 강등 경로는 작성, 독립 장부 필드(`vision` / `totals.vision_*`) 추가, 로컬 모의 HTTP 서버로 요청 구성·usage·오류 강등을 실측함; 실제 시각 모델 출력 품질은 실제 key가 필요; mock 요약은 fixture로 시각 모델 효과를 대표하지 않음.
8. **이미지: 정독 캐시 없음, 요약은 history 진입 후 원본 갱신 미추종**: 같은 이미지는 `image_probe`마다 재정독(`--image-max-views` 제약);
   요약 오타는 텍스트와 함께 B 진입(손실 요약과 동성질). 또 원본 회고는 **시작 즉시 자리 소모**(`image_views` 먼저 +1, 실패 시도도 계산, `--image-max-views` 우회 폐지); 시각 호출 이상 시 `vision` 장부 미포함(실패 요청 예산 외, 3조 참조).
9. **이미지 세트: 같은 턴만 병합; 미전개 멤버는 id+포인터만**: 턴을 넘어 누적된 이미지는 자동으로 같은 세트가 안 됨; `omitted` 이미지는 컨텍스트에 요약 텍스트가 없어
   모델이 내용을 알려면 `image_probe` 턴에서 회고 필요(`--image-max-views` 제약).
10. **앨범: 키워드 검색은 의미 검색 아님**: 요약/태그/번호 키워드 점수만, 벡터 없음, 동의어 개작 없음;
    top-k(기본 5) 밖 히트는 안 나옴; 정확히 찾으려면 번호열 또는 `#연번` 제공.
11. **앨범 표는 추가만 + 요약만**: `album/<cat>.tsv` 1 이미지 1행, 이미지 삭제 / 「특정 이미지 잊기」 인터페이스 없음(원본은 `archive` 가능하나 표 행 유지; 이미지가 많으면 디스크 파일 선형 증가, 하지만 매우 작고 컨텍스트 미진입);
    표 전달(`source=table`)은 요약 한 문장뿐, 요약 밖 세부 답 못 함; GC는 파일 크기순 아님; 콜드/삭제 행의 `views` 미영속.
12. **분류는 규칙, 의미 아님**: `cat`은 키워드 먼저 히트 먼저(당직/알림/릴리스/모니터링/기타), 같은 요약을 원치 않는 분류로 넣을 수 있음;
    전체 검색(cat 없음)은 여전히 전 행 스캔; 목록 블록 기본 120 tokens / 8분류, 분류가 많으면 다 못 봄; 분류명=파일명, 계층 미지원.
13. **아카이브 모드 기본 꺼짐, 압축 안 함**: `--album-purge-mode` 기본은 여전히 `delete`(구 동작); `archive`는 원본을
    `images/archive/`로 옮길 뿐, 디스크는 원본 총수와 함께 증가(쿼터/압축 아카이브/run 간 중복 제거 없음); 구 run의 `state.album.purge_mode` 누락 시 delete로 검증.

## real50 준비 체크리스트(순서대로 체크)

기준 세칙은 `../docs/THOUSAND_TURN_PROTOCOL.ko.md` A.7. 사전등록 계획(세 비교군·하드 지표·통과 기준)은 [`../docs/REAL50_PREREG.ko.md`](../docs/REAL50_PREREG.ko.md).

- [ ] `OPENAI_MODEL` / 온도(harness는 0 고정) / provider / 가격표 고정, 중도 변경 금지
- [ ] 파라미터 고정: `--provider openai` 또는 `--provider anthropic`, `--cap 8000`, `--budget-tokens 300000`, `--degrade stop`, 출력은 `runs/real50`(mock 디렉터리와 분리). **`--budget-tokens`는 메인 대화 성공 응답 usage만 제약(시각 호출 제외)**; 시각 호출은 `vision{}` / `totals.vision_*`에 별도, 횟수 캡 = 새 이미지마다 요약 1회 + run 전체 정독 ≤ `--image-max-views`(기본 8), 실제 총계 = 메인 대화 + 시각, 보고서 분리 열거 합산(`--vision-budget-tokens` 미구현)
- [ ] 실행 전 `python3 tests_p0.py`, `tests_cli.py`, `tests_image.py`, `tests_image_set.py`, `tests_image_album.py`, `tests_image_table.py`, `tests_image_cats.py` 전부 녹색; 보고서에 `harness.py` sha256 기록
- [ ] 실행 후 5열 확인: `sent_tokens ≤ limit`(`api_prompt_tokens`와 대조), `deviation_pct` 분포(**T1–T10 보정 전 `calib=1.0` 별도 그룹, 과소 추정 위험; T11+ 다른 그룹**), `cached_tokens` MISSING 아님과 `cached_field` 기록, `cap_exceeded_by_real_usage=0`, `ab_continuity`의 `rebuild`가 압축 턴에만
- [ ] `deviation`이 크면: `calib_samples`가 10에 도달했는지, `cached_field`가 히트했는지; `cached`가 장기 0이면: 먼저 layout(rebuild 횟수)과 캐시 TTL(`ts_start` 간격), 다음 필드 매핑
- [ ] 연속 실행, `ts_start` 간격이 캐시 TTL을 넘지 않게
- [ ] **회고 진위 분리 기록**: `recall.injected` 비어 있지 않음 + `pointer`가 `cold://`로 시작 + `probe.in_state_card == false` + `in_answer == true`일 때만 진짜 회고; `in_state_card == true`로 정답은 상태 카드 히트만. cap 8000 50턴에서 압축이 발동하지 않으면 `recall.injected` 빈 것은 예상, 보고서에 「미검증」이라 쓰고 성공/실패로 쓰지 말 것
- [ ] **실패 요청과 시각 기준**: `--budget-tokens`는 **메인 대화** 성공 응답 usage만, 재무 하드 상한 아님; 보고서의 「실패/재시도 요청 N회(예산 외)」 반드시 유지, 벤더 과금 시 청구서로 보충하거나 미계상 명시; 시각 호출은 `totals.vision_*`에 별도, 보고서는 메인 대화 + 시각 합계 token과 비용 제시(이번에 이미지 없으면 `vision.calls=0`도 명시)
- [ ] probe 턴에서 `answer_excerpt` 수동 검수: 정답 / 못 찾음이라 답 / 날조
- [ ] 200/1000에서만 회고 수익 증명: 먼저 「상태 카드에 없고 콜드 로그에만 있는 구 경로/구 명령」 세부 probe 추가, `--recall-max-tokens 0` 절제 대조 첨부(주입 켬 정답 + 주입 끔 답 못 함)

실행 후 보정 창 분리 빠른 참조(`events.jsonl` 기준):

```bash
python3 - <<'PY'
import json, statistics as st
evs=[json.loads(l) for l in open('runs/real50/events.jsonl',encoding='utf-8')]
evs=[e for e in evs if e.get('usage_source')=='api_usage']  # mock의 calib_samples는 항상 0, 그룹핑에 쓰지 말 것
print('real events:', len(evs))
# 이벤트의 calib_samples는 "응답 후" 샘플 수; 요청 시 = 그 값-1,
# 따라서 T1-T10 요청은 모두 1.0으로 통과(샘플 수 <= 10은 보정 전).
for name,sub in [('T1-T10 标定前',[e for e in evs if (e.get('calib_samples') or 0) <= 10]),
                 ('T11+ 标定后',[e for e in evs if (e.get('calib_samples') or 0) > 10])]:
    d=[e['deviation_pct'] for e in sub if e.get('deviation_pct') is not None]
    print(name, 'n=',len(sub), 'dev% median=', st.median(d) if d else 'MISSING',
          'max=', max(d) if d else 'MISSING',
          'real_over=', sum(1 for e in sub if e.get('cap_exceeded_by_real_usage')))
PY
```
