---
name: planning-system
description: Design-first pipeline cho HỆ THỐNG MỚI LỚN (GDD/design doc nhiều phần) — validate thiết kế qua các stage trong .claude/docs/design-pipeline/ (04-feature-analysis → 05-tech-spec → 06-implementation-mapping, kèm 03-gdd-final khi economy chưa validated), rồi batch-ground mapping thành N task trong backlog/planning/ theo dependency order (mockup UI được draft + auto-approve ngay trong batch). Mọi body task M/L/HYBRID đến từ subagent task-planner (không bao giờ sinh hàng loạt bằng script/template, kể cả khi owner ủy quyền); mỗi batch lặp .claude/scripts/planning-audit.py (provenance, độ sâu, trùng lặp, NN/deps/ownership/work-item/GDD coverage) + backlog-ops lint tới khi sạch; >20 work item khi quyết định đã được ủy quyền thì tự chia phase ≤20. /campaign chạy skill này headless, mỗi lượt một phase. Được dispatch tự động bởi /planning-task STEP 0b khi phát hiện new-system; user cũng có thể gọi trực tiếp với một doc, hoặc resume bằng "--from-mapping TechSpec/{Name}-Implementation.md". KHÔNG touch BACKLOG.md, KHÔNG tạo todo, KHÔNG commit.
---

# Planning System — Design-first Batch Orchestrator


> **Where the backlog lives.** Every `backlog/...` path in this document is relative to
> the backlog root, which is **NOT in the worktree**:
>
> ```bash
> BACKLOG_ROOT="$(git rev-parse --git-common-dir)/backlog"   # i.e. <repo>/.git/backlog
> ```
>
> It is per-developer bookkeeping — never committed, never merged (tracking it made every
> dev branch carry its own index and collide on merge), and shared automatically by every
> `git worktree` of the clone. So: **write task files to `$BACKLOG_ROOT/planning/`, glob
> from there, and NEVER `git add` / `git mv` / commit anything under it.** If the
> directory does not exist yet, run `python3 .claude/scripts/backlog-ops.py init` first.

Biến một **hệ thống mới lớn** (GDD / design doc) thành N task file grounded trong `$BACKLOG_ROOT/planning/`, qua 4 stage:

```
[0] INTAKE   → normalize input, FeatureName, PROFILE detection (LITE|STANDARD|EPIC), idempotency probe, guards
[1] DESIGN   → subagent per stage (docs/design-pipeline/), theo profile:
               LITE:     04 → 05(trim) → 06                       (bỏ 03)
               STANDARD: (03-gdd-final?) → 04 → 05 → 06
               EPIC:     (03?) → 04 + Decomposition Gate → per-module: 05 → 06 (theo build order)
               mỗi stage trả {status: OK|QUESTIONS|ABORT, profile_escalation?} — QUESTIONS: hỏi user rồi re-spawn stage đó
[2] PLAN     → parse mapping §10.1/10.2/10.3/10.4/10.5/10.6/10.7 (EPIC: merge các mapping per-module) → work-item list + ownership map
               + coverage map + topo order (+ phase ≤20 item khi danh sách dài hơn)
[3] GROUND   → 1 batch timestamp (mỗi phase) + NN index → task-planner fan-out cho MỌI item M/L/HYBRID → orchestrator TỰ viết
               N file từ JSON của planner → mockup-drafter fan-out cho UI item → ui-review.py auto-approve (freeze PNG)
               → gate: planning-audit.py + backlog-ops lint, lặp tới khi sạch → git add
[4] REPORT   → danh sách task + promote order + câu hỏi/giả định còn lại → trỏ /add-to-backlog
```

Đầu ra cuối **giống hệt** `/planning-task` thường: file `backlog/planning/<batchTS>-<NN>-<TIER>-<slug>.md`, tier XS/S/M/L thật trong filename, đi tiếp qua `/add-to-backlog` → `/run-backlog`. Khác biệt: thêm bộ artifact `TechSpec/<Name>-*.md` và các field `**Context docs:** / **Depends on:** / **Requires:**` trong body.

---

## Guards (đọc trước, áp dụng xuyên suốt)

- **Depth cap = 1:** skill này KHÔNG bao giờ dispatch chính nó, và mọi lần tái sử dụng drafting path của `/planning-task` phải mang flag `origin: planning-system` để STEP 0b/0a-dispatch bên đó bị tắt (chống đệ quy).
- **Không chạy đè loop:** nếu `backlog/in-progress/` có task (run-backlog đang chạy) → cảnh báo user và chỉ tiếp tục khi user xác nhận. `git add` cuối Stage 3 đụng index chung với loop. Owner-delegated: cứ tiếp tục, nhưng bỏ `git add` đó khi đang có task in-progress và ghi nó ở STAGE 4 là bước duy nhất còn phải chạy.
- **Câu hỏi — chỉ 4 nhóm cấm-bịa:** pipeline chỉ dừng hỏi user cho quyết định thuộc: **giá trị economy/reward · save-migration · backend/IAP/security · UX flow cốt lõi** (đúng nhóm STEP 1 của `/planning-task` cấm đoán). Mọi thứ khác (path, class, pattern, tier, thứ tự) tự quyết và ghi thành assumption. Hỏi tối đa 3 câu/lượt.
- **Owner-delegated mode** (owner nói rõ tự quyết hết / đừng hỏi): không gì dừng lại để hỏi — mọi quyết định lẽ ra phải hỏi, kể cả 4 nhóm trên, đều tự quyết và ghi vào task cần nó dưới dạng `Assumption (owner-delegated): <giá trị> - <lý do>`, rồi liệt kê ở STAGE 4. Ủy quyền chỉ bỏ câu hỏi: KHÔNG nới luật soạn task (STAGE 3.0), gate (3.5) hay giới hạn phase (2.7), và không bao giờ biến việc sinh hàng loạt thành chấp nhận được.
- **Campaign mode** (prompt có dòng `campaign:` — `/campaign` chạy skill này headless, mỗi lượt một phase): ground ĐÚNG MỘT phase mỗi lần chạy — phase đầu tiên còn dòng coverage `pending` — rồi gate nó (3.5) và dừng; campaign promote batch đó, chạy hết, rồi mở lượt sau. Vì vậy phase trước có thể đã được promote hoặc đã xong: dòng coverage của chúng vẫn ghi tên file planning, còn bản trong queue `NNN-<TIER>-<slug>.md` nằm ở todo/in-progress/done (`planning-audit.py` và `promote` tự nối bằng slug) — giữ nguyên các dòng đó, gọi task upstream như vậy trong `**Depends on:**` bằng tên file planning của nó, và lên kế hoạch dựa trên code mà các phase trước đã tạo ra. Không ai trả lời câu hỏi: làm theo dòng `decisions:` của prompt (owner-delegated → tự quyết; ask → ghi câu hỏi vào chỗ prompt chỉ rồi dừng, không ground). Kết thúc bằng dòng `CAMPAIGN_PLAN_RESULT:` prompt yêu cầu.
- **KHÔNG touch `BACKLOG.md`, KHÔNG tạo file trong `backlog/todo/`, KHÔNG commit.** Duy nhất một ngoại lệ bookkeeping: `git add` (không commit) ở cuối Stage 3 — bắt buộc để `backlog-ops.py promote` không chết `git mv` trên file untracked.
- **Timestamp:** chỉ orchestrator mint (Stage 3), đúng MỘT lần cho mỗi batch (chạy theo phase = mỗi phase một batch, 2.7). Cấm mọi subagent tự gọi `backlog-ops.py timestamp` — timestamp riêng lẻ phá dependency order khi promote sort theo `(timestamp, index)`.

---

## STAGE 0 — Intake

1. **Input:** một file doc (GDD concept/production/final, hoặc design doc tự do), hoặc `--from-mapping TechSpec/<Name>-Implementation.md` (bỏ qua Stage 1, vào thẳng Stage 2).
2. **FeatureName:** PascalCase, lấy từ tên file/heading doc. Đây là khóa cho mọi artifact path.
2b. **Profile detection** (predicate máy-đọc-được — bảng đầy đủ ở [design-pipeline/README.md](../../docs/design-pipeline/README.md)):
   - **LITE:** doc KHÔNG có economy/monetization/competitive/backend-write (không IAP/currency/ads-reward/shop/leaderboard/PvP) VÀ ước lượng ≤5 sub-feature.
   - **EPIC:** doc có backend write / PvP / social / guild, HOẶC >15 sub-feature, HOẶC nhiều bounded context rõ rệt.
   - **STANDARD:** còn lại — và là **mặc định khi không đủ tín hiệu** (an toàn hơn LITE).
   - Ghi profile đã chọn + lý do vào report. Mọi stage prompt từ đây mang dòng `profile: <LITE|STANDARD|EPIC>`.
   - **Escalation giữa chừng:** stage trả `profile_escalation` (vd LITE chạy 04 lộ ra economy/12 sub-feature) → nâng profile, chạy **bổ sung đúng stage/độ sâu còn thiếu** (vd LITE→STANDARD sau 04: chạy predicate gdd-final; nếu cần thì chạy 03 rồi re-spawn 04 với Final GDD, không thì chỉ nâng audit 05 lên 4 lens). KHÔNG bao giờ tự hạ profile.
3. **Idempotency probe:** Glob `TechSpec/<FeatureName>-*.md`:
   - Có `-Implementation.md` (không mang banner STALE) → đề nghị resume từ Stage 2 (đỡ chạy lại design đắt đỏ).
   - Có `-Architecture.md`/`-TechSpec.md` nhưng thiếu mapping → resume Stage 1 từ stage đầu tiên còn thiếu.
   - Artifact có banner `<!-- STALE: aborted ... -->` → coi như không tồn tại (chạy lại stage đó).
   - Đồng thời Glob `backlog/planning/*-<slug-của-feature>*.md` — nếu batch cũ còn dở, liệt kê và hỏi user: tiếp tục phần thiếu / làm lại. `TechSpec/<Name>-Coverage.md` còn dòng `pending` = một lượt chạy theo phase đang dở → resume ở phase pending đầu tiên (owner-delegated: không hỏi).
4. **Loop guard** (xem Guards).

## STAGE 1 — Design-validate (subagent per stage, tuần tự)

Spawn **một general-purpose subagent cho mỗi stage**, tuần tự (stage sau ăn artifact của stage trước). Stage file nằm tại [.claude/docs/design-pipeline/](../../docs/design-pipeline/) (xem README của thư mục đó). Model per stage theo [.claude/docs/design-pipeline/model-assignment.md](../../docs/design-pipeline/model-assignment.md): feature-analysis → `opus`, tech-spec → `opus`, mapping → `opus`, gdd-final → `opus`.

**Stage list theo profile (từ STAGE 0):**
- `LITE`: 04 → 05 → 06 — **KHÔNG chạy 03** (đã chứng minh không có economy/competitive); 05 tự trim audit theo dòng `profile: LITE`.
- `STANDARD`: (03 theo predicate dưới) → 04 → 05 → 06.
- `EPIC`: (03 theo predicate) → 04 (Decomposition Gate bật, trả Module Split Plan) → **lặp per module theo build order**: 05 → 06 cho từng module, `[FeatureName]` truyền dạng `<Name>-<Module>`, prompt module sau kèm đường dẫn TechSpec các module trước (interface chéo khớp nhau) + danh sách tên module khác (cho §10.6 cross-refs `[<Module>] ...`). Kết quả: mỗi module một bộ `TechSpec/<Name>-<Module>-{TechSpec,Implementation}.md`.

**Stage tùy chọn — gdd-final (predicate cụ thể, không cảm tính; chỉ STANDARD/EPIC):** chạy TRƯỚC stage 04 khi thỏa CẢ HAI:
- Doc có nội dung economy/monetization (IAP/shop/currency/ads-reward), VÀ
- Doc CHƯA validated: không nằm trong `GDD/Final/` VÀ không chứa marker `<!-- validated: gdd-final -->` ở đầu file.
Khi chạy: subagent theo [.claude/docs/design-pipeline/03-gdd-final.md](../../docs/design-pipeline/03-gdd-final.md); output `GDD/Final/<Name>-Final.md` (có marker) **trở thành input** cho stage 04.

**Ba stage chính** — mỗi subagent nhận prompt gồm:
1. Dòng đầu: `invoked-by: planning-system` + `profile: <LITE|STANDARD|EPIC>` (bật stage-result contract + độ sâu audit trong stage file).
2. Lệnh đọc và tuân theo đúng stage file:
   - [.claude/docs/design-pipeline/04-feature-analysis.md](../../docs/design-pipeline/04-feature-analysis.md) → input: doc (hoặc Final GDD); output: `TechSpec/<Name>-Architecture.md` (EPIC: kèm `## Module Split Plan`)
   - [.claude/docs/design-pipeline/05-tech-spec.md](../../docs/design-pipeline/05-tech-spec.md) → input: Architecture **+ đường dẫn GDD gốc** (bắt buộc truyền — coverage check cần nó); output: `TechSpec/<Name>-TechSpec.md`
   - [.claude/docs/design-pipeline/06-implementation-mapping.md](../../docs/design-pipeline/06-implementation-mapping.md) → input: TechSpec; output: `TechSpec/<Name>-Implementation.md`
3. Nhắc lại 4 nhóm cấm-bịa: giá trị thiếu thuộc nhóm đó = marker `[DECISION NEEDED]` + `status=QUESTIONS`, không phải chỗ sáng tác. Section không áp dụng = `N/A — <lý do>`, hợp lệ.

**Xử lý stage-result:**
- `OK` → stage kế. Có kèm `profile_escalation` → nâng profile theo STAGE 0.2b rồi mới đi tiếp.
- `QUESTIONS` → gom câu hỏi, hỏi user (≤3 câu/lượt), rồi **re-spawn ĐÚNG stage đó** với câu trả lời nối vào prompt ("USER DECISIONS: ..."). Không restart pipeline. Tối đa 2 vòng hỏi/stage — còn thiếu nữa nghĩa là doc chưa chín: dừng, báo user bổ sung doc. **Owner-delegated:** tự trả lời (Guards) rồi re-spawn với "OWNER-DELEGATED DECISIONS: <giá trị> - <lý do> ..."; mang từng quyết định vào các task nó định hình.
- `ABORT` với `abort_reason` bắt đầu `suggest EPIC split:` (từ 05 khi đang STANDARD) → nâng profile EPIC, re-spawn 04 chỉ để bổ sung `## Module Split Plan` (input: Architecture hiện có), rồi tiếp tục nhánh EPIC per-module. KHÔNG dừng hẳn.
- `ABORT` dạng **"Yêu Cầu Tối Giản Hóa GDD"** (scope vô cứu, hoặc 1 module đơn lẻ của EPIC vẫn vượt năng lực) → đảm bảo artifact dở có banner `<!-- STALE: aborted at <stage> -->`, báo user nguyên văn Warning + lý do, DỪNG toàn pipeline. Không ground gì cả.
- Subagent trả JSON sai format → re-spawn 1 lần với nhắc contract; vẫn sai → dừng, báo user.

## STAGE 2 — Plan (parse mapping, chuẩn bị batch)

Đọc `TechSpec/<Name>-Implementation.md`, parse **đủ các section** (thiếu section nào phải nêu rõ, không âm thầm bỏ).

**EPIC — merge trước khi parse:** đọc TẤT CẢ `TechSpec/<Name>-<Module>-Implementation.md`, ghép thành một work-list chung: (a) §10.1/10.4 nối theo build order của Module Split Plan; (b) dependency chéo module (format `[<Module>] <SubFeature>` trong §10.6) resolve thành edge thật giữa các item; (c) một item trùng deliverable giữa 2 module = lỗi merge → dừng hỏi user (ownership map bên dưới là công cụ kiểm). NN đánh liên tục xuyên toàn hệ thống (module 1 trước, trong module theo §10.6 nội bộ; bắt đầu lại từ 01 ở mỗi phase khi 2.7 chia phase), batch-ground chạy theo **wave = module**.

1. **§10.1 Sub-Features** → mỗi dòng = 1 work item code. Route:
   - **Existence probe (bắt buộc, trước khi cho route pure-WF):** Glob/`codegraph_search` folder `<featuresRoot>/<SubFeature>/` + class `<SubFeature>Manager|Controller`. **Có hit → CẤM pure-WF**: hạ xuống HYBRID M (task-planner sẽ chạy check de-dup 2a của nó) hoặc nêu collision cho user quyết.
   - Không hit + mapping không kèm logic ngoài scaffold → **pure-WF** `/new-feature` (exec tier M; L nếu save field + cross-system events per registry 0a).
   - Có logic/wiring/balance ngoài scaffold → **HYBRID M/L** (task-planner plan delta).
2. **§10.4 UI Screens** → mỗi screen = 1 work item `/new-ui`-backed riêng (exec tier S–M), **kể cả root screen**: task `/new-feature` tương ứng sẽ ghi rõ trong Custom delta "SKIP workflow step 8 (UI prefab) — prefab do task <NN> đảm nhận". Mọi UI item: `**Requires:** unity-editor`, `depends_on` feature sở hữu nó, và xếp **cuối batch** (sau toàn bộ code item) để loop headless chạy hết phần code trước.
   - **groundTruth (mockup pipeline)** — probe idempotent trước khi gán: `TechSpec/Mockups/<Feature>/<Screen>.png` đã có → `groundTruth=<png>` (approve từ trước); chỉ có `.html` → `PENDING-APPROVAL:<html>`; chưa có gì → tạm `PENDING-MOCKUP`, Stage 3.4b sẽ draft; mapping nói rõ screen chỉ clone layout prefab có sẵn → `clone:<Prefab>` (khỏi mockup). Giá trị ghi vào `**Workflow args:**` dạng `<Feature> | groundTruth=<value>`.
3. **§10.2/10.3/10.5/10.7** → cắt đúng các dòng thuộc từng sub-feature, sẽ paste vào body task tương ứng (đường dẫn số liệu từ TechSpec vào task — implementer không phải bịa lại).
4. **§10.6 Dependency Graph** → thứ tự topo cho code items; UI items nối đuôi. Gán `NN` = 01..N theo thứ tự này. UI screens cũng phải nằm trong graph — thiếu thì tự suy từ "screen thuộc feature nào".
5. **Ownership map:** mỗi deliverable (class/CSV/prefab/EventName) thuộc đúng MỘT item; item khác chỉ *reference*. Map này inject vào mọi prompt task-planner và dùng cho sweep cuối Stage 3.
5b. **Work item + coverage map:** mỗi item có id cố định — `10.1 <SubFeature>`, `10.4 <Screen>` (EPIC: `<Module> 10.1 <SubFeature>`) — ghi vào task của nó dưới dạng `**Work item:**` (mỗi work item đúng một task). Viết `TechSpec/<Name>-Coverage.md`: bảng `GDD section | Work item | Phase | Task`, mỗi section của GDD gốc một dòng; section không item nào phủ thì ghi `N/A — <lý do>` hoặc là lỗ hổng mapping phải sửa ngay, không bao giờ âm thầm bỏ. Cột `Task` điền ở Stage 3 (`pending` cho phase sau).
6. **Localize:** KHÔNG bao giờ là task riêng (đăng ký key không tạo git diff → run-backlog chết `NO_CHANGES`) — fold thành criterion trong task feature sở hữu string.
7. **Fan-out cap:** >10 item M/L/HYBRID → task-planner chạy theo wave ≤10, wave tuần tự. >20 work item tổng → **phase**: hỏi user có chia không; **owner-delegated → tự chia**: phase theo thứ tự dependency (EPIC: theo build order của Module Split Plan, giữ trọn một module khi vừa), ≤20 work item mỗi phase, MỘT batch timestamp mỗi phase với NN bắt đầu lại từ 01 (promote sort theo timestamp trước) và UI item của phase ở cuối phase đó, mỗi phase được ground + audit (3.5) xong mới tới phase sau; cột `Phase` của coverage map ghi lại cách chia. Không bao giờ quay về sinh hàng loạt / theo template để "đỡ công" — hệ thống lớn tốn nhiều lượt planner hơn; đó là giá của một backlog dùng được.

## STAGE 3 — Ground (batch-write)

0. **Luật soạn task (CỨNG — không ngoại lệ, kể cả owner-delegated):** body của mọi task M/L và mọi task HYBRID đến từ JSON của chính subagent `task-planner` của nó (3.2) — hoặc một research drafter tương đương chạy đủ bước 1–7 của task-planner (nghiên cứu code qua `codegraph_explore`/Grep, de-dup, kiểm path thật + không phantom, gate scope-control, guardrails, quyết định cheat + polish rõ ràng) cho đúng item đó. Orchestrator viết file nhưng **không bao giờ sinh body task hàng loạt bằng script hay template**; script chỉ được điền các field header tất định (`**Tier:**`, `**Work item:**`, `**Context docs:**`, `**Depends on:**`, `**Requires:**`, `**Required skills:**`, tag `**Guardrails:**`). Soạn pure-WF từ `_TEMPLATE_WF.md` (3.3) là đường template duy nhất. Mọi file ghi `**Drafted by:**` (`task-planner` · `research-drafter (task-planner steps 1-7)` · `template (_TEMPLATE_WF.md)`) — `planning-audit.py` từ chối mọi giá trị khác trên task M/L/HYBRID.
1. **Mint MỘT batch timestamp (mỗi phase):** `python3 .claude/scripts/backlog-ops.py timestamp` → `batchTS`. Pre-assign toàn bộ filename: `<batchTS>-<NN>-<TIER>-<slug>.md` (NN từ Stage 2 — `promote` sort `(timestamp, index)` nên NN **chính là** thứ tự thực thi).
2. **Item M/L + HYBRID — task-planner fan-out (mỗi item một planner):** orchestrator (chính context này) spawn các `task-planner` subagent trong **một tool-use block song song** (≤10/wave). Mỗi prompt gồm: `origin: planning-system`, TIER + USER INTENT (từ mapping), id `Work item`, các dòng §10.x của riêng sub-feature đó, ownership map, `decisions: owner-delegated` khi áp dụng, và clause: *"Artifact do task <NN'> trong batch này tạo ra được phép reference như 'produced by a named upstream task' — KHÔNG tính là phantom; ghi rõ nguồn."* Task-planner chỉ trả JSON — **orchestrator là người viết file** (task-planner không có quyền Write; đây là chủ đích). Planner lỗi hoặc trả JSON hỏng → re-spawn một lần; không bao giờ thay bằng template.
3. **Pure-WF items:** orchestrator draft trực tiếp bằng `_TEMPLATE_WF.md` (không subagent) — lift checklist của `/new-feature` thành criteria; `**Drafted by:** template (_TEMPLATE_WF.md)`.
4. **Viết N file tuần tự** (orchestrator, không ủy quyền). JSON của planner map 1:1 vào template — `files_to_touch` → Related files (giữ dấu `[NEW]`/`[ASSUMED]`/`produced by`), `scope_control` → `**Scope control:**`, `mobile_impact` → `**Mobile impact:**`, `completion_criteria` (mỗi cái kèm `| Verify:`) → criteria, `verify_steps` → các bước kiểm tay, `phases`/`risks` → các section của L, `assumptions` → dòng `Assumption (owner-delegated): …`, `polish_rows` → criterion `[POLISH]`; chỉ chỉnh format, không bao giờ độn thêm boilerplate dùng chung. Xoá mọi comment và placeholder của template. Mỗi file bắt buộc có:
   - `**Tier:**` khớp TIER trong filename; `**Drafted by:**` (3.0); `**Work item:**` (2.5b).
   - `**Backed by workflow:**` + `**Workflow args:**` (WF/HYBRID).
   - `**Context docs:**` → `TechSpec/<Name>-Implementation.md`, `TechSpec/<Name>-TechSpec.md`.
   - `**Depends on:**` → filename planning của (các) task upstream, hoặc `none`.
   - `**Requires:** unity-editor` — CHỈ trên UI item.
   - Description/Custom delta có paste sẵn các dòng mapping §10.x liên quan (Manager Type, CSV columns + 6 resource fields, event rows, registration points) — số liệu economy lấy nguyên văn TechSpec.
   - `**Guardrails:**` tags per quy tắc `/planning-task` STEP 4.
   - **Cheat decision (mọi item code sở hữu một feature):** feature có state tester không với tới trong vài tap (time gate/daily reset/cooldown, ngưỡng progression/unlock, yêu cầu resource, flow hiếm hoặc one-shot, thứ cần reset để test lại) → tag `[CHEAT]` + liệt kê cheat cụ thể + một criterion; ngược lại ghi `**Guardrails skipped:** cheat (<lý do>)`. Chrome `CheatMenu` là prefab có sẵn (instantiate một lần vào gốc prefab của feature) nên chi phí chỉ là `Cheat_*` + 2–5 nút — pattern: [.claude/skills/feature-cheat/SKILL.md](../feature-cheat/SKILL.md).
     **Chia việc theo ownership, KHÔNG tách task cheat riêng:** method `Cheat_*` (Controller/Manager) thuộc task code sở hữu class đó; nút trong `CheatMenu/Menu` thuộc task `/new-ui` sở hữu prefab. Khi cả hai tồn tại, task `/new-ui` phải mang cùng danh sách cheat trong `**Custom delta:**` (tên nút · nhãn · method) và task code là `**Depends on:**` của nó — nếu không, nút sẽ được wire vào method chưa có.
4b. **Mockup-drafter fan-out (UI item còn `PENDING-MOCKUP`):** spawn [`mockup-drafter`](../../agents/mockup-drafter.md) song song ≤10/wave (cùng cap 3.2) — prompt gồm featureName/screenName/branch + outputPath `TechSpec/Mockups/<F>/<S>.html` + path task file + `**Context docs:**`. Chỉ `created`/`recovered`/`exists` (validated v1 pair) hoặc `legacy-exists` (validated legacy HTML), sau khi confirm HTML tồn tại, mới được đổi `PENDING-MOCKUP` → `PENDING-APPROVAL:<path.html>`; `error` giữ `PENDING-MOCKUP`. Drafter chỉ ghi đúng cặp của screen đó (parallel-safe — không dashboard/shared state).
4c. **Auto-approve (mặc định phê duyệt):** sau khi toàn bộ drafter xong, chạy MỘT lần `python3 .claude/scripts/ui-review.py auto-approve` — freeze mọi draft pass validation thành PNG contract + flip `groundTruth` → `.png` + stage. Screen còn `pending` (câu hỏi cấm-bịa / `[?]` / thiếu Chrome) giữ `PENDING-APPROVAL` và được liệt kê ở STAGE 4 để dev xử lý qua `/ui-mockup`.
5. **Gate chất lượng của batch** (thay cho STEP 2b/5 per-task của `/planning-task` — batch mode KHÔNG check-in user từng draft). Bắt buộc sau MỖI batch/phase; **lặp tới khi sạch** — task fail thì soạn lại từ nghiên cứu (re-spawn planner của nó kèm findings), không vá bằng chữ độn, và không bao giờ được promote khi còn fail:
   - **Per-file:** đúng bộ check tier tương ứng trong `/planning-task` STEP 5 (WF/M/L).
   - **Gate độ sâu** (tách khỏi check cấu trúc): mọi completion criterion có recipe `| Verify:` inline; task M/L có nhóm `**Mobile impact:**` (GC alloc, APK size, draw calls, save data, localize, backend write, CSV — mỗi trục `none — <vì sao>` hoặc `<rủi ro> — mitigation: <cách>`) và nhóm `**Scope control:**`; task L có `**Phases:**` (≤4, mỗi phase có `Checkpoint:`) và `**Risks:**`; ≥3 bước kiểm tay riêng của task; mọi path có sẵn là path thật và mọi path mới đánh dấu `[NEW]` (task này tạo), `[ASSUMED]` hoặc `produced by <task file>`; quyết định cheat và polish rõ ràng; quyết định owner-delegated viết dạng `Assumption (owner-delegated): <giá trị> - <lý do>`; không còn placeholder, `[DECISION NEEDED]`, TBD hay comment template.
   - **Gate trùng lặp:** loại và soạn lại batch khi các task lặp lại nhau — một task fail khi hơn ~10% chữ không tầm thường của nó (dòng > 30 ký tự, trừ field header/guardrail và các dòng cố định của template) trùng nguyên văn với ≥20% batch. Chữ dùng chung nghĩa là body bị dập khuôn, không phải nghiên cứu.
   - **Gate cơ học:** `backlog-ops.py lint` · sweep ownership (không deliverable nào `[NEW]` ở hai file) · mọi `**Depends on:**` trỏ tới file có thật và trỏ về TRƯỚC (không cạnh xuôi, không vòng) · NN liên tục 01..N · mỗi work item đúng một task · coverage map đủ (GDD section → work item → task).
   ```bash
   python3 .claude/scripts/backlog-ops.py lint
   python3 .claude/scripts/planning-audit.py <batchTS> --coverage TechSpec/<Name>-Coverage.md [--owner-delegated]
   ```
   `planning-audit.py` (chỉ đọc) chạy các check độ sâu, trùng lặp, provenance, cheat/polish và cơ học ở trên, liệt kê từng finding kèm file:dòng; sweep ownership cho class/EventName không path nào nêu tên vẫn là việc đọc tay ownership map. **Sau phase cuối** (hoặc batch duy nhất): chạy audit xuyên batch trên mọi phase, rồi promote preflight chỉ-đọc — cả hai phải sạch trước STAGE 4:
   ```bash
   python3 .claude/scripts/planning-audit.py <batchTS-1> <batchTS-2> … --coverage TechSpec/<Name>-Coverage.md --final [--owner-delegated]
   python3 .claude/scripts/backlog-ops.py promote --check <mọi file planning của hệ thống>
   ```
   Blocker duy nhất của promote-check được phép còn lại là `mockup_warnings` của screen mà 4c để `PENDING-*` (báo ở STAGE 4 cho `/ui-mockup`).
6. **`git add TechSpec/ GDD/`** (thêm vào index, KHÔNG commit) — để artifact không thành rác vương vãi cho `git add -A` của run-backlog quét nhầm về sau. **KHÔNG `git add` task file**: chúng nằm trong `$BACKLOG_ROOT` (bên trong `.git/`), không track được, và promote chỉ move bằng filesystem.

## STAGE 4 — Report

Báo user, theo thứ tự:
0. **Profile** đã chọn (LITE/STANDARD/EPIC) + lý do (predicate nào match) + escalation giữa chừng nếu có.
1. Bảng N task: `NN · TIER · slug · work item · drafted-by · backed-by · depends-on · requires` (EPIC: nhóm theo module; chạy theo phase: nhóm theo phase + batch timestamp của nó).
1b. **Gate:** kết quả `planning-audit.py` cuối (xuyên batch, `--final`), `backlog-ops.py lint` và `promote --check` — sạch, hoặc chỉ còn mockup `PENDING-*` — kèm số vòng soạn lại; đường dẫn coverage map `TechSpec/<Name>-Coverage.md`.
2. **Promote order** (campaign mode: bỏ qua — campaign tự promote từng batch): một lệnh `/add-to-backlog` chọn cả batch (mọi phase) là đủ — `promote` sort `(timestamp, NN)` tự giữ đúng thứ tự. Promote lẻ tẻ có thể đứt dependency.
3. **UI tasks:** cần Unity Editor sống; loop headless sẽ tự `defer` chúng về cuối TODO — mở Editor rồi chạy tiếp là xong. Kèm bảng **mockup state** từng screen (approved / `PENDING-APPROVAL` / `PENDING-MOCKUP` / `clone:`). Đa số screen đã **approved** tự động (STAGE 3.4c); screen còn `PENDING-*` cần dev xử lý qua `/ui-mockup` (trả lời câu hỏi cấm-bịa hoặc draft lại) trước khi promote.
4. **Revalidation:** batch dùng ngay theo thứ tự → không cần; nếu để lâu hoặc promote từng phần sau khi code base đổi → chạy `.claude/backlog-templates/_REVALIDATION-PLAYBOOK.md` trước khi promote.
5. Câu hỏi đã hỏi + trả lời, và mọi assumption đã tự quyết (owner-delegated: mọi `Assumption (owner-delegated)` kèm task chứa nó, 4 nhóm cấm-bịa trước).
6. Artifact design: `TechSpec/<Name>-Architecture.md` / `-TechSpec.md` / `-Implementation.md` (+ `GDD/Final/<Name>-Final.md` nếu có) để user review thiết kế.

DO NOT commit. DO NOT touch `BACKLOG.md`. DO NOT create anything in `backlog/todo/`.
