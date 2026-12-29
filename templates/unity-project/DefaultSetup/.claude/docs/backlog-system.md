# Autonomous Backlog System

> Chuyển ra từ `CLAUDE.md` (mục cùng tên) để khỏi nạp vào mọi phiên và mọi subagent —
> `CLAUDE.md` chỉ còn con trỏ + các invariant. Link trong file này tương đối với `.claude/docs/`.

Cơ chế thực thi task tự động dựa trên backlog split-file (token usage phẳng dù backlog lớn cỡ nào).

**Backlog nằm NGOÀI worktree** — ở git common dir:

```bash
BACKLOG_ROOT="$(git rev-parse --git-common-dir)/backlog"   # tức <repo>/.git/backlog
bash .claude/scripts/bootstrap.sh                           # clone/generate mới: link view + git + backlog
python3 .claude/scripts/backlog-backup.py restore           # máy mới / mất clone: lấy backlog của mình về từ origin
```

Đây là bookkeeping **riêng từng dev**: không commit, không merge, không track được. Lý do: khi backlog nằm trong tree, mỗi nhánh dev mang một `BACKLOG.md` riêng → merge lên main là đụng index và trùng NNN. `.git/` được **mọi `git worktree` của cùng clone dùng chung**, nên agent chạy trong worktree thấy đúng hàng đợi của dev. Hệ quả: **KHÔNG BAO GIỜ `git add` / `git mv` / commit file trong backlog** — mọi transition đi qua `backlog-ops.py` (filesystem move); DONE summary vì thế không nằm trong commit, nên report cuối của `/run-backlog` là bản giao duy nhất cho user.

**Sao lưu ra remote (tự động):** riêng từng dev cũng có nghĩa là chỉ nằm trên một ổ đĩa, nên `.claude/scripts/backlog-backup.py` giữ một bản trên remote. Stop hook trong `.claude/settings.json` (có sẵn trong settings của base, `/update-ai` gộp vào project; bootstrap chỉ kiểm tra bằng `install --check`, không ghi settings) chạy cuối **mỗi lượt** Claude Code — phiên dev, phiên `/fix-bug --watch`, từng iteration headless của loop — và so git tree của backlog với lần push trước: không đổi → xong trong vài phần mười giây; đổi → commit qua index riêng (`<git-common-dir>/backlog-backup/`) rồi push lên nhánh `backlog/<dev>` trên `origin` (`--force-with-lease`, kèm `-o ci.skip` để project dùng CI config ngoài repo hay Auto DevOps không chạy pipeline; server không nhận push option → push lại không có nó). Một phép so bắt mọi stage (planning, promote, start/done của loop) nên không skill nào phải gọi nó. Không lấy phần riêng của máy: `runs/` (lease, claim, mutex), `state` (`PAUSED` / `EDITOR_REQUIRED`), `*.tmp`, `.DS_Store`; partial work của task bị park nằm ở `refs/backlog/parked/<NNN>`, không thuộc bản backup. Snapshot lấy dưới mutex của `backlog-ops.py`, nên không bao giờ chụp một transition dở dang. Backlog chưa có task nào → không push (không tạo nhánh rỗng). Checkout, index thật, HEAD và mọi nhánh code không bị đụng; mỗi dev chỉ push nhánh của mình, không merge, không checkout, nên tính riêng từng dev vẫn giữ nguyên; mọi worktree của clone dùng chung một bản backup. Không có `origin` → hook không làm gì (trạng thái hợp lệ), `status` báo. Hook không bao giờ chặn hay làm hỏng một lượt: luôn exit 0, không hỏi credential (không terminal, không askpass, ssh batch mode), mọi lệnh network nằm trong một ngân sách thời gian; lỗi → ghi `<git-common-dir>/backlog-backup/state.json`, báo **một lần** bằng system message, rồi chờ 5 phút mới thử lại (gấp đôi sau mỗi lần lỗi liên tiếp, tối đa 1 giờ). Nhánh đang giữ backlog của người khác (e-mail khác) hay của một clone khác của mình thì không bao giờ bị ghi đè — kể cả clone mới tạo lại đúng đường dẫn cũ mà backlog thiếu task so với nhánh. Lệnh: `status`, `list` (mọi nhánh `backlog/*` + lịch sử của mình), `push`, `restore [--name <dev>] [--commit <sha>] [--force]` (máy mới, mất clone, nhận queue của đồng nghiệp; từ chối khi loop / phiên khác đang giữ backlog, từ chối backlog đang có task trừ khi `--force` — khi đó folder cũ được dời sang `<git-common-dir>/backlog.before-restore-<time>/` trước; task `in-progress/` thuộc run của clone cũ → `resume` hoặc `demote`), `install [--check]` / `uninstall` (thêm / gỡ hook trong `.claude/settings.json` cho project không nhận settings của base, ví dụ đã pin — gỡ là tắt cho cả team). Config: `git config backlog.backupName <name>` (mặc định: slug của `user.name`), `backlog.backupRemote`, `backlog.backup false` hoặc `BACKLOG_BACKUP=0` để một clone không backup. Loop Codex/Gemini không bắn hook của Claude: thay đổi của chúng đi theo lượt Claude kế tiếp hoặc `push`. Test: `.claude/scripts/tests/test_backlog_backup.py`.

Index `BACKLOG.md` + chi tiết từng task nằm trong `$BACKLOG_ROOT/{planning,todo,in-progress,done}/`. Format task: dùng tier-specific template (`.claude/backlog-templates/_TEMPLATE_XS/S/M/L.md`) hoặc `_TEMPLATE_WF.md` cho task workflow-backed — xem index tại `.claude/backlog-templates/_TEMPLATE.md`. Mọi task có `**Tier:** XS|S|M|L`; `backlog-ops.py lint` enforce tier trong filename, body và bullet khớp nhau. Toàn cảnh các case planning: [.claude/docs/planning-task-flow.md](planning-task-flow.md).

**Giá trị per-project** (source root, base branch, threat surface, tên solution) nằm trong `.claude/project-profile.json`, KHÔNG viết cứng trong skill/agent — nhờ vậy các file đó giữ nguyên byte giữa mọi project và update được từ template. Thiếu file thì `project_profile.py` fallback về default:
```bash
python3 .claude/scripts/project_profile.py            # in toàn bộ key đã merge
python3 .claude/scripts/project_profile.py sourceRoot # một key
```

**Task lifecycle:** `planning → todo → in-progress → done`

**Field provenance:** `**Drafted by:**` (`task-planner` · `research-drafter (task-planner steps 1-7)` · `main-context (task-planner steps 1-7)` · `main-context` cho XS/S · `template (_TEMPLATE_WF.md)`) — `planning-audit.py` từ chối body M/L/HYBRID không đến từ nghiên cứu. Task M/L còn mang nhóm `**Scope control:**` + `**Mobile impact:**`, mọi criterion có `| Verify:`, path mới đánh dấu `[NEW]` / `[ASSUMED]` / `produced by <task>`.

**Field batch tùy chọn trong task:** `**Work item:**` (dòng mapping mà task sở hữu — `/planning-system`: mỗi work item đúng một task, đối chiếu với coverage map `TechSpec/<Name>-Coverage.md`), `**Context docs:**` (TechSpec cho implementer), `**Depends on:**` (promote cảnh báo dependency), `**Requires:** unity-editor` (không có Editor thì defer; nếu toàn queue cần Editor thì pause `EDITOR_REQUIRED`), `**Needs mockup:** yes` (task UI cần visual contract). Xóa field không dùng; không để placeholder sống.

**Workflow-backed routing (hybrid):** khi intent là scaffold thuần khớp một `/new-*` command (`/new-feature`, `/new-ui`), `/planning-task` (STEP 0a) BỎ QUA Plan subagent (tiết kiệm ~15–25K token) và ghi thin-spec `_TEMPLATE_WF.md` với field `**Backed by workflow:**` + `**Workflow args:**`. Khi thực thi, `/run-backlog` (STEP 5.0) nạp đúng command đó (và skill mà nó delegate, ví dụ `/new-ui` → `create-ui`) thay vì implement free-form. Task lai (scaffold + logic custom) dùng template M/L bình thường nhưng kèm `**Backed by workflow:**`, Plan subagent chỉ plan phần delta. WF KHÔNG phải tier — tier thật vẫn nằm trong filename/bullet để review-gating của run-backlog không đổi. **Loại trừ:** `/package-module` (đóng UPM package, push thẳng monorepo `ezg-packages` — out-of-band, không qua agent/dev; chạy tay qua skill cùng tên; ĐỪNG nhầm với `/new-package`, vốn là scaffold pack IAP trong game và CÓ đi qua routing này); `/publish-feature` + `/publish-unity-package` (publish lên Feature Hub — cũng out-of-band, ghi thẳng R2 + monorepo, chạy tay); `/setup-project` (setup project mới qua cửa sổ EzgKit — ghi PlayerSettings/asset cấu hình, out-of-band, chạy tay); AutoBuild (cài/upgrade CI build qua EZG MCP `autobuild_setup` / `autobuild_upgrade` — đụng nhánh build + biến CI/CD trên GitLab, out-of-band, chạy tay); `/new-class` (task S, Plan subagent vốn đã skip cho S + không có checklist → cứ làm task S thường); không có `/new-skill`/`/new-enemy-skill` trong project này.

| Command | Skill File | Description |
|---------|-----------|-------------|
| `/setup-project [id \| status \| all \| artstyle]` | [.claude/skills/setup-project/SKILL.md](../skills/setup-project/SKILL.md) | Setup project mới: mở cửa sổ `Ezg > EzgKit` đúng mục, in trạng thái từng mục (✅/🟡/⬜/⏸/➖), dry-run → diff → Apply khi dev đưa giá trị trong chat, và làm phần AI theo `requests` (soạn `ArtStyle.md`, kiểm tra link localize). Out-of-band, không qua backlog. |
| `/planning-task [intent]` | [.claude/skills/planning-task/SKILL.md](../skills/planning-task/SKILL.md) | Detect new-system → dispatch `/planning-system`; nếu task đơn thì triage workflow-backed / XS/S/M/L, ground bằng `task-planner` khi cần, rồi ghi `backlog/planning/<timestamp>-<TIER>-slug.md`. Parallel-safe, KHÔNG touch BACKLOG.md. |
| `/planning-system [doc \| --from-mapping ...]` | [.claude/skills/planning-system/SKILL.md](../skills/planning-system/SKILL.md) | Design-first pipeline cho hệ thống mới lớn: validate design qua [.claude/docs/design-pipeline/](design-pipeline/README.md), map ownership/dependency/topological order, rồi batch-ground thành N planning task. Resume được từ Implementation Mapping. |
| `/ui-mockup [task \| Feature: desc]` | [.claude/commands/ui-mockup.md](../commands/ui-mockup.md) | Spec-first visual contract: ui-kit của project → `.ui-spec.json` + HTML → **auto-approve** → frozen PNG. Dev chỉ vào cuộc khi drafter để lại câu hỏi cấm-bịa hoặc muốn sửa design. Không copy generated kit từ game khác. |
| `ui-kit` (skill, không phải command) | [.claude/skills/ui-kit/SKILL.md](../skills/ui-kit/SKILL.md) | Vòng đời contract mà mockup + `/new-ui` đọc: `ui-kit-sync.py` regenerate, `--check` báo stale (exit 1), `ui-kit-usage.json` giữ luật ghép template. Chạy lại mỗi khi prefab template đổi — preflight có rule `ui-kit-stale`. |
| `/add-to-backlog` | [.claude/skills/add-to-backlog/SKILL.md](../skills/add-to-backlog/SKILL.md) | List planning tasks → user pick → `promote --check` (tier/dependency/mockup blockers) → deterministic promote (gán NNN-TIER + git mv planning→todo + update BACKLOG.md). Serial operation. |
| `/campaign [status \| stop [--now] \| config k=v \| ask \| auto \| doctor]` | [.claude/skills/campaign/SKILL.md](../skills/campaign/SKILL.md) | Cả GDD chạy tự động (core `.claude/scripts/campaign.py`, Windows/macOS/Linux): một controller lặp PLAN (`/planning-system` headless, opus · effort xhigh · owner-delegated: thiết kế mọi stage còn thiếu, ground ĐÚNG MỘT phase) → PROMOTE (`planning-audit.py` + `promote --check` + `promote`, commit TechSpec/ + GDD/Final/) → EXECUTE (loop, opus · effort xhigh, tới khi hết queue) → phase kế … → DONE. Gọi trần = start/resume, không hỏi gì; bước kế được suy ra từ đĩa mỗi lượt nên dừng ở đâu cũng resume được. Xem § Campaign. |
| `/campaign-simple [status \| stop [--now] \| retry \| config k=v \| extract \| adopt \| gdd add \| followups \| backup \| doctor]` | [.claude/skills/campaign-simple/SKILL.md](../skills/campaign-simple/SKILL.md) | Bản gọn của `/campaign` (core `.claude/scripts/campaign-simple.py` + `campaign_simple_ledger.py`): GDD trích thành requirement ledger (không model), planner biến từng lát yêu cầu thành task prompt tự đủ kèm test spec (không TechSpec, không backlog), mỗi task một phiên mới; màn `new-ui` dùng lại mockup đã duyệt hoặc tự vẽ + tự duyệt mockup trước khi build; gate khách quan: compile Unity + cả bộ EditMode/PlayMode test + preflight + kiểm tất định từng yêu cầu, rồi phiên conformance chỉ đọc chấm phần còn lại trước DONE. Task kẹt thì tự xử lý (self-heal) thay vì dừng cả run. Không chạy cùng lúc với `/campaign` hay loop trên cùng clone. Xem § Campaign. |
| `/run-backlog` | [.claude/skills/run-backlog/SKILL.md](../skills/run-backlog/SKILL.md) | Pick TODO đầu → requires/defer gate → `agent/dev` → implement → compile + deterministic preflight + tiered reviewers + QA + runtime/visual gates khi áp dụng → DONE → commit theo style `/push-in-session` (chỉ file của task, `<prefix> Tag: <subject>`, không trailer), push nếu có remote. Block tokens: `COMPILE_BLOCKED`, `PREFLIGHT_BLOCKED`, `REVIEW_BLOCKED`, `VERIFY_BLOCKED`, `RUNTIME_BLOCKED`, `EDITOR_REQUIRED`, `NO_CHANGES`, `BASE_MERGE_CONFLICT`, `LOOP_BUSY`, `TASK_BUSY`, `RESUME_CONFLICT` (gate visual/mockup block qua `REVIEW_BLOCKED`, không có sentinel riêng; `BASE_UNKNOWN` đã bỏ) — dưới loop runner chúng KHÔNG dừng loop mà kích **self-heal** (xem đoạn loop bên dưới); `DEFERRED` và `TASK_CHECKPOINTED` (task cần nhiều iteration) không phải block. KHÔNG tạo PR. |

**Subagents dùng cho `/run-backlog`:**

| Agent | File | Role | Model | Spawn khi |
|-------|------|------|-------|-----------|
| `code-reviewer` | [.claude/agents/code-reviewer.md](../agents/code-reviewer.md) | Review diff theo conventions của project (FeatureBaseController, UIManager, UniTask, TigerForge, DOTween, localize, magic number). JSON verdict pass/warn/block. | opus | Mọi task trừ XS |
| `performance-reviewer` | [.claude/agents/performance-reviewer.md](../agents/performance-reviewer.md) | Audit mobile-perf của diff: GC alloc trên hot path, LINQ/string trong loop, Find/GetComponent không cache, thiếu pooling, canvas/layout rebuild mỗi frame, thuật toán O(n²). JSON verdict pass/warn/block. | opus | Khi `$PERF_SENSITIVE` (song song với code-reviewer) |
| `security-auditor` | [.claude/agents/security-auditor.md](../agents/security-auditor.md) | Audit threat model: credential leak, IAP integrity, save tampering, input validation. JSON verdict. | opus | Khi diff touches `Purchase*`, `IAP*`, `Receipt*`, `Auth*`, `Token*`, file có credential pattern, hoặc `DataPlayer*`/`SaveData*` **có cấp–tiêu tài nguyên giá trị**. Save tiến trình thuần (level, unlock flag, settings) KHÔNG kích — xem run-backlog STEP 6c |
| `qa-verifier` | [.claude/agents/qa-verifier.md](../agents/qa-verifier.md) | Cross-check từng item trong "Acceptance criteria" của task spec với diff. Output `manual_verify_steps` cho user. | opus | Chỉ M/L (spawn song song với reviewer ở STEP 6d; chỉ spawn lại khi fix của review làm đổi diff) |
| `ui-visual-reviewer` | [.claude/agents/ui-visual-reviewer.md](../agents/ui-visual-reviewer.md) | So live Unity UI với approved PNG + ui-spec hoặc clone-source, kèm hard rules của create-ui; phase D chấm designer pass (layout giữ nguyên theo lock report, art/FX/motion theo ArtStyle). | opus | Checkpoint Phase A/B/C + Phase D (designer pass) khi build UI |

**Subagents dùng cho planning:** `task-planner` (opus) ground spec M/L và batch item; `mockup-drafter` (opus) chỉ sinh spec+HTML khi current-project catalog/kit đã sẵn sàng. Cả hai không implement, approve hay promote task.

> **Model là một nguồn sự thật duy nhất:** cột Model ở trên phản chiếu `model:` trong frontmatter của `.claude/agents/*.md`. Nhánh **S** của `/run-backlog` override tường minh `model: "opus"` cho code/perf reviewer để ghim sàn — không còn hạ xuống sonnet (XS không spawn reviewer nào ngoài `security-auditor` khi `$SENSITIVE`). Map theo tier của loop (`--auto-model-by-tier`): **mọi tier → opus**, khai trong `.claude/scripts/run-backlog-loop.sh` và bản PowerShell tương ứng.
>
> **Sonnet đã bị loại khỏi toàn bộ pipeline** (2026-09-10) vì độ chính xác không đạt; opus là sàn ở mọi vai trò. Nâng L tier lên `fable` là **opt-in per run**, chưa phải mặc định — `--l-model fable` — vì nó làm chi phí L tăng ~70% mà chưa có số đo chứng minh chất lượng hơn opus.

**Hai mode thực thi (`--mode` / `-Mode`)** — hỏi dev trước khi chạy loop, đánh đổi là thật:

| | `current` (mặc định) | `worktree` |
|---|---|---|
| Thư mục | chính checkout này | `<repo>-agent-<base>` bên cạnh |
| Nhánh commit | nhánh đang checkout (KHÔNG checkout, KHÔNG merge) | `agent/dev-<base>` — dev tự merge |
| Dev làm việc song song | **không nên** (agent `git add -A` cho review → file dở lọt vào diff review/compile; commit chỉ lấy file của task, nhưng file hai bên cùng sửa thì commit nguyên file) | được |
| compile-check + runtime smoke | **có** | **không** (worktree không có `.sln` và không có Editor gắn vào) |

**Loop chạy thủ công khi muốn:**
```bash
# macOS / Linux — controller tự spawn 1 Terminal window mỗi task, model/effort map theo tier
bash .claude/scripts/run-backlog-loop.sh --auto-model-by-tier
bash .claude/scripts/run-backlog-loop.sh --auto-model-by-tier --mode worktree
```
```powershell
# Windows
powershell -ExecutionPolicy Bypass -File .claude/scripts/run-backlog-loop.ps1 -Mode Current -AutoModelByTier
```
> Pipeline tự pause (`PAUSED` ghi vào `$BACKLOG_ROOT/state`, nằm trong `.git/` nên không commit) khi TODO rỗng.
>
> Cửa sổ task tự đóng khi iteration kết thúc — task xong hay lỗi đều vậy (macOS: controller đóng cửa sổ Terminal; Windows: cửa sổ console tự thoát). Lỗi vẫn được controller xử lý + gửi noti như thường; chi tiết lỗi nằm ở `logs/backlog-loop/iter-*.log` và brief `recovery-*.md`.

**Unity RAM guard (mode `current`):** trước mỗi phiên agent (task mới, recovery, resume checkpoint, audit — sau `pick`, nên loop sắp dừng thì không restart gì) controller chạy `.claude/scripts/unity-ram-guard.ps1` (Windows) / `.claude/scripts/unity-ram-guard.sh` (macOS/Linux). Script đo Unity Editor của project này — Editor chính (khớp `-projectPath` như `restart-unity`) cộng các process của chính nó bên dưới (file chạy nằm trong thư mục cài Editor: AssetImportWorker của project này, shader compiler, package manager…; Unity Hub, IDE hay Unity của project khác bên dưới không tính); Windows đếm private bytes (Task Manager › Details › Commit size, vì Windows trim working set của Editor đang rảnh trong khi nó vẫn giữ bộ nhớ), macOS đếm footprint (cột Memory của Activity Monitor, gồm cả trang đã nén — `ps` bỏ sót phần này nên Editor giữ 48 GB chỉ hiện 3 GB), Linux đếm resident memory — chạm ngưỡng thì restart Editor hai bước bằng script của skill `restart-unity` (`.claude/skills/restart-unity/scripts/restart-unity.ps1` / `.sh`, kèm `-Project`/`--project`): `-NoLaunch`/`--no-launch` (kill cứng, **không save**) rồi `-OpenOnly`/`--open-only` (mở lại bản Unity ghi trong `ProjectVersion.txt` kèm `-ignoreCompilerErrors`, nên project đang lỗi compile không kẹt Editor mới ở dialog Safe Mode), rồi chờ tối đa 10 phút cho Unity MCP bridge của Editor mới đăng ký (project không có plugin `com.anklebreaker.unity-mcp`: chờ cố định 5 phút). Ngưỡng = biến môi trường `BACKLOG_UNITY_RAM_LIMIT_GB`, đơn vị GB (1024³ byte; không đặt/rỗng = `10`, `0` = tắt, cho phép số lẻ, sai định dạng = cảnh báo + `10`); controller in ngưỡng thực tế lúc khởi động. Không restart (exit 5, noti một lần mỗi lần chạy loop) khi chính loop chạy trong cây process của Editor, khi Unity của project khác hay IDE / terminal / phiên Claude mở từ Unity chạy trong cây đó (kill cả cây sẽ đóng luôn nó), khi Editor mới mở chưa tới 20 phút (có thể còn đang import), khi Editor này lên từ lần restart trước của guard mà đã vượt ngưỡng ngay (state ở `<git-common-dir>/unity-ram-guard.state`; restart lại khi nó phình thêm 50% hoặc khi nâng ngưỡng lên trên mức đó), khi `restart-unity --status` không liệt kê đúng Editor vừa đo (hai bên lệch nhau về việc kill process nào), hoặc khi Editor đang chạy không phải bản Unity của `ProjectVersion.txt` (đường dẫn không có thư mục `<m_EditorVersion>` — bước mở lại dùng bản đó từ thư mục Unity Hub, nên restart có thể bỏ project đóng hoặc mở nó bằng bản Unity khác). Process khác bên dưới Editor (Unity Hub, adb, build daemon) được ghi tên vào log trước khi restart đóng chúng. Guard không bao giờ dừng loop — mọi kết quả đều ghi log (stream trực tiếp), restart thì gửi noti (`UNITY_RAM_RESTART`; lỗi `UNITY_RAM_RESTART_FAILED`, bỏ qua `UNITY_RAM_RESTART_SKIPPED`, quá giờ `UNITY_RAM_GUARD_TIMEOUT`), controller kill guard chạy quá 20 phút, và task vẫn bắt đầu; probe Editor của skill xử lý Editor vắng mặt như cũ. Mode `worktree` không bao giờ chạy guard (Editor sống duy nhất là của dev). `/run-backlog` chạy tay tự chạy guard một lần sau `pick` (run-backlog STEP 1). Kiểm tay: `powershell -ExecutionPolicy Bypass -File .claude/scripts/unity-ram-guard.ps1 -DryRun` / `bash .claude/scripts/unity-ram-guard.sh --dry-run`. `/campaign-simple` chạy cùng guard trước mỗi task.

**Self-heal (mặc định bật):** iteration kết thúc mà task chưa xong — `*_BLOCKED` / `NO_CHANGES` / `manual intervention required` / crash / watchdog kill / silent end — KHÔNG dừng loop: iteration sau resume đúng task đó ở **recovery mode** (run-backlog §1f: brief lỗi `AGENT_RECOVERY_BRIEF` ở `logs/backlog-loop/recovery-*.md`, model mạnh nhất, budget fix mới cho mọi gate, cấm nới gate); quá `--max-recoveries`/`-MaxRecoveries` (mặc định 3) → **park** task (`backlog-ops.py park`: partial work cất vào `refs/backlog/parked/<NNN>` rồi gỡ khỏi tree, task xuống cuối TODO, lần `start` sau trả `parked_work` để khôi phục) và chạy tiếp task khác. Usage/session limit → ngủ tới giờ reset rồi chạy tiếp (tối đa `--max-usage-wait-minutes` 600); lỗi API tạm thời (rớt kết nối / 529) → retry 6 lần (30s nhân đôi, trần 15 phút) rồi chờ tiếp từng nấc 30 phút; 403 hết quota org (`organization has disabled Claude subscription access`) → retry cùng task tối đa `--max-quota-retries`/`-MaxQuotaRetries` 5 lần (30s nhân đôi) rồi mới dừng; `OAuth session expired and could not be refreshed` (một process claude khác vừa refresh login dùng chung trước — không phải sai credentials) → chạy lại cùng task bằng process mới, tối đa `--max-auth-refresh-retries`/`-MaxAuthRefreshRetries` 2 lần (30s, 60s) rồi mới dừng; `TASK_BUSY` → chờ session kia (`--busy-wait-minutes` 180); `EDITOR_REQUIRED` → tự mở/restart Unity qua skill `restart-unity` (tối đa 2 lần); DONE thiếu receipt reviewer → iteration audit hậu kiểm. Agent không dừng để hỏi: quyết theo *Autonomous decision policy* (ghi `[DECISION-REVIEW]`). Loop chỉ dừng khi backlog rỗng (`PAUSED`) / chỉ còn task đã park / auth hỏng / chờ limit quá budget / **push thất bại** (nhánh lệch là việc của dev — STEP 9e) / max iterations. `--no-self-heal`/`-NoSelfHeal` = hành vi cũ (dừng ở block đầu tiên). Task cần nhiều iteration (vd một đợt validation dài hơn watchdog 180 phút) kết thúc iteration bằng `TASK_CHECKPOINTED` — KHÔNG phải lỗi: work giữ staged + resume notes, iteration sau tự `resume`; prompt mỗi iteration mang `AGENT_ITERATION_DEADLINE` để agent checkpoint trước khi bị kill; quá `--max-checkpoints` (mặc định 6) iteration liên tiếp của cùng task → park (`CHECKPOINT_LIMIT`).

**Gate receipt (hook):** settings.json của base mang hook SessionStart / SubagentStart / SubagentStop → `.claude/scripts/gate-receipts.py hook` (`/update-ai` gộp vào project; bootstrap không ghi settings). Mỗi sự kiện thành một file ở `<git-common-dir>/backlog/runs/receipts/<session>/` (không commit, không backup, dọn sau 30 ngày). Hook im lặng, luôn exit 0, ~50 ms, không ghi gì khi checkout không có backlog. STEP 8.0 chạy `gate-receipts.py verify --task <NNN> --tier <T> [--gates …] [--no-diff]`: 0 = đủ receipt trong attempt này (gate dùng lại tính receipt của attempt đã chạy nó) · 5 = thiếu → chạy gate đó, vẫn thiếu → `REVIEW_BLOCKED` · 6 = hook không chạy trong phiên → luật cũ + ghi chú. Phiên Codex/Gemini không bị kiểm. Loop vẫn grep spawn trong log, gate dùng lại thì grep log của attempt đã chạy nó (`backlog-ops.py receipts`, `BACKLOG_ITER_LOG`).

**Một consumer / clone + resume có journal** (`$BACKLOG_ROOT/runs/`): loop controller giữ **lease** (`runs/loop.json`, khoá theo pid + start time của controller — crash/kill -9 tự nhả), iteration chứng minh thuộc loop bằng env `BACKLOG_LOOP_TOKEN`; `/run-backlog` chạy tay khi loop đang sống → `LOOP_BUSY`, loop thứ hai → từ chối khởi động. `start` ghi **claim** (`runs/<NNN>.json`, chủ = process claude/codex/gemini đang làm) + baseline file dirty sẵn có → session khác đụng task đó → `TASK_BUSY` (exit 4, không đổi gì). Run chết giữa chừng (hết quota, crash, watchdog) → claim chết theo process → lần chạy sau `resume` nhận lại, in `partial_work` (tách khỏi dirt có sẵn) + checkpoint journal → làm TIẾP, không làm lại mù; gate đã pass trên đúng staged tree + HEAD + định nghĩa gate + spec của file task (không tính các mục `## Block report` / `## Resume notes` / `## Autonomous decisions` / `## Parked` ghi thêm lúc chạy) hiện tại, và work tree không có thay đổi chưa stage / file untracked nào ngoài dirt có sẵn lúc `start`, thì `resume` liệt kê ở `reusable_gates` (iteration của loop: review/qa chỉ khi attempt đã chạy nó có log iteration) và được ghi lại bằng `checkpoint <NNN> --step <gate> --reused` (script tự kiểm, đổi gì là từ chối); smoke và compile chỉ `skipped` luôn chạy lại, gate còn lại chạy lại. `done` mà chưa `shipped` → task **ship-pending**, `pick` trả nó đầu tiên. Commit STEP 9 vẫn **không trailer**: ngay trước `git commit`, STEP 9e ghi tree đã stage (`checkpoint <NNN> --step commit --tree "$(git write-tree)"`), nên lần sau biết chắc đã commit hay chưa bằng nội dung (commit nào có đúng tree đó) — chưa → commit trước khi task sau `git add -A` cuốn mất; rồi → chỉ push, không commit lại. Resume khác checkout/nhánh → `RESUME_CONFLICT` (exit 5).

**Deterministic preflight:**
```bash
# macOS / Linux — bản port Python, JSON output giống hệt bản .ps1
python3 .claude/scripts/backlog-preflight.py -Pretty
```
```powershell
# Windows
powershell -ExecutionPolicy Bypass -File .claude/scripts/backlog-preflight.ps1 -Pretty
```

**Deterministic backlog bookkeeping (`backlog-ops.py` — Python, mọi nền tảng):** mọi chuyển trạng thái backlog + sửa `BACKLOG.md` phải qua script này, model KHÔNG hand-edit index (hand-edit đã từng làm hỏng index: leak tool-call markup, task dual-state, DONE bullet trái quy tắc). Mỗi lệnh mutate tự chạy `lint` sau khi ghi:
```bash
python3 .claude/scripts/backlog-ops.py lint                      # directory↔index + tier invariant
python3 .claude/scripts/backlog-ops.py pick                      # task kế tiếp cho run-backlog (JSON)
python3 .claude/scripts/backlog-ops.py start <NNN>               # todo → in-progress + bullet move
python3 .claude/scripts/backlog-ops.py done <NNN>                # in-progress → done + bullet removal
python3 .claude/scripts/backlog-ops.py demote <NNN>              # in-progress → todo (abandon task blocked)
python3 .claude/scripts/backlog-ops.py defer <NNN>               # move TODO bullet to queue tail
python3 .claude/scripts/backlog-ops.py promote --check <f.md>... # read-only tier/dependency/mockup preflight
python3 .claude/scripts/backlog-ops.py promote <planning.md>...  # planning → todo (gán NNN-TIER, preserve task order)
python3 .claude/scripts/backlog-ops.py timestamp                 # timestamp UTC cho filename planning
python3 .claude/scripts/backlog-ops.py resume <NNN>              # nhận lại task IN PROGRESS / ship-pending của run đã chết + in phần việc dở nó để lại
python3 .claude/scripts/backlog-ops.py checkpoint <NNN> --step implemented|compile|preflight|review|qa|smoke
python3 .claude/scripts/backlog-ops.py checkpoint <NNN> --step commit --tree "$(git write-tree)"   # STEP 9e, ngay trước git commit (ship fence không trailer)
python3 .claude/scripts/backlog-ops.py checkpoint <NNN> --step <gate> --reused          # resume: ghi lại verdict gate có trong reusable_gates thay vì chạy lại
python3 .claude/scripts/backlog-ops.py receipts <NNN> [--step review|qa]               # attempt nào đã chạy thật reviewer của gate (loop dùng cho gate dùng lại)
python3 .claude/scripts/gate-receipts.py verify --task <NNN> --tier <T> [--gates …] [--no-diff]   # STEP 8.0: 0 đủ receipt · 5 thiếu · 6 hook không chạy (luật cũ)
python3 .claude/scripts/backlog-ops.py shipped <NNN> --commit <sha> --push pushed|no-remote|failed   # sau commit STEP 9 (`--push skipped --note already-satisfied` chỉ cho task thỏa sẵn, không commit)
python3 .claude/scripts/backlog-ops.py park <NNN> --reason "..."  # self-heal hết budget: partial work → refs/backlog/parked/<NNN> + gỡ khỏi tree, task → cuối TODO (--keep-work giữ nguyên tree)
python3 .claude/scripts/backlog-ops.py task-commit <NNN>         # read-only: commit mang task (từ run record), null nếu chưa có
python3 .claude/scripts/backlog-ops.py lock status               # ai đang giữ lease loop / claim task (exit 4 = busy)
python3 .claude/scripts/backlog-ops.py lock break --yes [--task NNN]   # override tay khi holder chắc chắn đã chết
```
Regression test cho các script backlog (chạy trước khi sửa rule/transition nào): `python3 -m unittest discover -s .claude/scripts/tests -p "test_backlog_*.py"` (`test_backlog_park.py` chạy được cả Windows; `test_backlog_concurrency.py` cần process table POSIX).

**Sync `.claude/` → `.agents/`** (tạo junction/symlink một lần sau khi clone; `.agents/` chỉ là link views nên không cần chạy lại sau mỗi lần sửa file). `bootstrap` ở [§0](../../CLAUDE.md#0--bootstrap) làm cả link + backlog; hai script dưới là riêng bước link:
```bash
# macOS / Linux (symlink)
bash .claude/scripts/sync-to-agents.sh
```
```powershell
# Windows (junction)
powershell -ExecutionPolicy Bypass -File .claude/scripts/sync-to-agents.ps1
```

**Branch model:**
- Base branch = **nhánh đang mở** lúc bắt đầu loop, ghi vào git config `<gitConfigPrefix>.agentBaseBranch` (key lấy từ `project-profile.json`) để sống sót qua các vòng lặp.
- Mode `current`: KHÔNG tạo nhánh, KHÔNG checkout, KHÔNG merge — commit thẳng lên nhánh đang mở.
- Mode `worktree`: nhánh `agent/dev-<base>` là bắt buộc (git không cho checkout một nhánh ở hai worktree); lần đầu cắt từ base, các lần sau merge base vào trước khi implement (conflict → dừng pipeline, user resolve tay). User merge tay `agent/dev-<base> → base` sau khi chạy manual verify steps.
- `/run-backlog` **không** tạo PR ở cả hai mode, và **chỉ push khi repo có `origin`** — repo local-only vẫn chạy hết pipeline, chỉ bỏ bước push.

**Source of truth:** `.claude/` là canonical source (file thật, được track trong git); `.agents/` chỉ là link views trỏ ngược về `.claude/` (cho Codex/Gemini/Cline đọc) — gitignore, không track. Chỉ edit trong `.claude/`. Sau clone chạy `sync-to-agents` một lần để tạo link.

> ⚠️ **Bắt buộc chạy `sync-to-agents` sau khi clone / generate project mới.** Nếu `.agents/` là thư mục
> COPY thật (không phải symlink/junction) thì nó sẽ drift khỏi `.claude/` và agent đọc phải tài liệu cũ.
> Kiểm tra nhanh: `ls -la .agents` — mỗi entry phải là symlink (`->`) trên macOS/Linux, hoặc junction trên
> Windows. Nếu không phải, xoá `.agents/` rồi chạy lại script sync.

---

## Campaign — cả GDD chạy tự động (`/campaign`, `/campaign-simple`)

`/campaign` (skill) mở `.claude/scripts/campaign.py run` trong cửa sổ riêng — không bao giờ là process con
của phiên đang gọi — và controller đó dựng game mà GDD mô tả, từng phase một, không hỏi xác nhận. Mặc định:
planning `opus` / effort `xhigh` / `owner-delegated`, thực thi `opus` / effort `xhigh` / mode `current`; mọi
knob nằm trong file tùy chọn `.claude/project/campaign.json` (của project, `/update-ai` không đụng —
`campaign.py config`). GDD phải nằm trong repo (`gdd`, mặc định `GDD/`); thiết kế chỉ có trên Google Sheets
(skill `game-docs`) thì xuất ra `GDD/` trước.

**Bảng quyết định — tính lại từ đĩa mỗi lượt** (không nhớ "đang ở đâu"):

| # | Trên đĩa | Bước |
|---|---|---|
| 1 | `backlog-ops.py lock status` busy (loop khác / claim task còn sống) | chờ |
| 2 | TechSpec/, backlog/planning/ hoặc GDD/Final/ vừa bị người khác sửa trong `quietMinutes` | chờ (phiên planning khác) |
| 3 | `pick --probe` trả về task (TODO, IN PROGRESS, ship-pending) | EXECUTE: loop tới khi hết queue |
| 4 | file planning của hệ thống này (coverage map nêu tên, hoặc trỏ `TechSpec/<Feature>-`) | PROMOTE: `planning-audit.py <batch> --coverage … [--owner-delegated] [--final]` → `promote --check` → `promote` → commit `TechSpec/` + `GDD/Final/` (`+ Feat: Campaign …`) |
| 5 | chưa có coverage map, hoặc còn dòng coverage `pending` | PLAN: một lượt planning headless ground đúng một phase |
| 6 | còn lại | DONE |

**Phase được ground đúng lúc.** Lượt PLAN đầu thiết kế cả GDD (mọi module, coverage map, chia phase ≤20 work
item) và chỉ ground phase 1; mỗi lượt sau ground phase pending đầu tiên dựa trên code mà các phase trước đã
tạo. Lúc đó phase trước đã được promote: dòng coverage của chúng vẫn ghi tên file planning, `planning-audit.py`
/ `promote` nối sang bản trong queue `NNN-<TIER>-<slug>.md` (khớp bằng slug).

**Phục hồi.** Lượt planning chết, treo (watchdog `planning.inactivityMinutes` / `hardTimeoutMinutes`) hoặc
không đổi gì được chạy lại — planning-system resume từ artifact của nó; `planning.maxAttempts` lượt liền không
tiến triển → dừng (`stuck`). Usage limit thì ngủ tới lúc reset, 403 org-quota và lỗi API thoáng qua thì backoff,
OAuth refresh race thì mở process mới, lỗi đăng nhập thật thì dừng. Batch fail `planning-audit` / `promote
--check` quay lại planning kèm findings (sửa, không độn chữ); mockup còn pending được chạy một lần `ui-review.py
auto-approve` và tối đa hai lượt `/ui-mockup` owner-delegated. Loop được mở lại sau mọi lần dừng (usage limit,
crash, task bị park); `execute.loopRelaunches` lượt liền không xong task nào → `onStuck`: `stop` (mặc định —
không xây phase sau trên phase hỏng) hoặc `continue` (để task park trong queue, plan tiếp). Mỗi lần chạy
controller mới là một budget mới, nên sửa xong chỉ cần `/campaign` lại.

**Một controller mỗi clone:** lease `<git-common-dir>/campaign/lease.json` (pid + giờ start process + giờ boot
— crash hay mất điện là tự nhả). State (`state.json`: lịch sử, bộ đếm, câu hỏi/trả lời ask mode) nằm cạnh nó,
riêng từng dev, không commit. Log: `logs/campaign/` — `campaign-*.log` (controller), `plan-*.jsonl` /
`mockup-*.jsonl` (stream log headless), `loop-*.log` (output của loop). Notice Discord `CAMPAIGN_*` đi qua
`notify.ps1` / `notify.sh` (`DISCORD_*` trong `.env`, [discord-notification.md](discord-notification.md)).
`campaign.py status` cho xem hết; `stop` chờ task đang chạy, `stop --now` kill cây controller (task resume
từ claim ở lượt sau).

**Ask mode** (`campaign.py config set planning.decisions=ask`): lượt planning gặp quyết định thuộc bốn nhóm
cấm-bịa thì ghi `questions.md` và controller dừng (`waiting-answers`); `/campaign` hỏi owner, lưu câu trả lời
(`campaign.py answers`) rồi resume — lượt planning sau nhận chúng như quyết định bắt buộc.

**`/campaign-simple`** — cùng runtime (`campaign-simple.py` import `campaign.py` và `campaign_simple_ledger.py`:
giữ ba file cạnh nhau), bỏ TechSpec / design stage / backlog / reviewer, nhưng **không được sót yêu cầu nào của
GDD** (requirement ledger):
- **EXTRACT** (không model, mỗi lần start + trước mỗi vòng plan): entry JSON của ezg-gdd (`GDD/entries/*.json`,
  hoặc bundle `gdd.json` khi không có entries), Markdown, CSV → yêu cầu nguyên tử id ổn định; field / file chưa
  phân loại → dừng; JSON khớp từng phần tử, Markdown ≥ 98% ký tự; bản render / audit / bản dịch bị loại; Markdown
  trùng entry tự thành `duplicate`, khác số → `conflict`; thứ tự build theo `contract.requires`.
- **PLAN** (opus · xhigh): planner nhận lát yêu cầu nguyên văn kế tiếp, mỗi yêu cầu vào `covers` / `covers_data`
  của task hoặc một resolution có kiểm (`duplicate`, `na_gdd` trích nguyên văn GDD, `external_dependency`);
  criteria gắn `[R…]` + số nguyên văn, trần trọng số / task; `Decision D<nn>` gắn `resolves` / `deviates`
  (lệch GDD → `awaiting_owner`). `validate-plan` là gate, không model.
- **MOCKUP** (task `new-ui`): màn đã có mockup duyệt trong `TechSpec/Mockups/` thì dùng lại nguyên bản, không vẽ lại
  (`mockup.source`); chưa có thì một phiên (opus · high, theo `mockup-drafter`) viết `TechSpec/Mockups/<Feature>/<Screen>.ui-spec.json`
  + `.html`, controller tự duyệt (`ui-spec-validator --mode approve` + `ui-review.py approve`, PNG ở designResolution);
  phiên build bắt buộc đọc spec, prefab phải là Variant của `screen_template` có đủ template kit spec đặt. Task `new-ui`
  còn có cheat dev do planner chọn (gate `CHEAT_MISSING`) và designer pass + mở màn không khựng (`POLISH_MISSING`, chỉ hỏi
  một lần, không bao giờ làm park task).
- **EXECUTE**: mỗi task một phiên `claude -p` mới (opus; effort theo tier: XS/S medium, M / L và mọi lần thử lại high) ở lean context — chỉ MCP
  `unity` + `codegraph` (`<state>/mcp-lean.json`), không connector claude.ai, không listing skill, không subagent;
  thấy nguyên văn mọi yêu cầu nó cover, báo từng cái kèm `path:line`. Controller kiểm trong log: compile sau lần
  sửa C# cuối, test EditMode + PlayMode của chính task + boot smoke của scene build 0 xanh (`tests.perTask=own`),
  `backlog-preflight.py` không có finding critical/definite → commit **chỉ file phiên đó sửa** (không `git add -A`)
  `+ Feat: T012 <title>` (`+ UI:` / `+ Mon:`); id task nối tiếp mọi run. Sai thì thử lại trên large model kèm brief
  lỗi, hết budget thì park (`refs/campaign-simple/parked/<id>`).
- **REGRESS** (không model): cứ `tests.fullEvery` = 10 task và trước mỗi CONFORM / PLAN / DONE, controller tự chạy cả bộ test;
  đỏ (kể cả khi chạy lại riêng) → task sửa regression lên đầu hàng đợi, suite chạy lại trước khi round kết thúc.
- **SELF-HEAL** (`heal.enabled`): thiếu bằng chứng compile / test → controller tự compile + chạy phần test còn thiếu qua bridge Unity;
  task park → chạy lại từ phần đã làm, tối đa `heal.maxRounds` lần, rồi lên kế hoạch lại; yêu cầu partial 4 lần → để riêng cho
  owner (`external_dependency`), run đi tiếp; nhiều task park liên tiếp → chờ 1–6 giờ giữa các lần thử. Gate không nới. Cổng của
  GDD mà chỉ owner quyết (`owner_gate`) → `waiting-owner`, trả lời bằng `gate pass` / `gate reject`.
- **CONFORM**: kiểm tất định từng yêu cầu (param, event, save field, analytics, bảng / CSV, ngôn ngữ
  `LocalizationData/<lang>/`, reset theo giờ máy), phần còn lại do phiên conformance chỉ đọc (opus · high) chấm;
  thiếu → lên task lại; một lượt cuối trước DONE. Kết thúc `DONE` / `DONE_WITH_OWNER_ITEMS` (Decision chờ duyệt,
  giá trị owner cấp, `ledger.include`, follow-up) / `stuck`; báo cáo `CampaignSimple/GDD-Coverage.md` +
  `requirements.json` (commit `* AI: campaign-simple ledger round N`).
Test nằm ở `Assets/_Project/Tests/EditMode|PlayMode/` (assembly `CampaignTests.*`, tham chiếu `Ezg.Features` +
`UnityScreenNavigator.Runtime`). Việc phiên lean không làm được (key localize, art, model 3D) ghi `need …` vào
notes → follow-up trong ledger, đóng bằng `campaign-simple.py followups close`. State `<git-common-dir>/campaign-simple/`
(backup lên nhánh `campaign-simple/<dev>` khi `push` bật), log `logs/campaign-simple/`, config
`.claude/project/campaign-simple.json`. Không chạy cùng `/campaign` hay loop trên cùng clone; không chạy trên nhánh
AutoBuild.
