<!-- EZG base: file này thuộc template EZG (Feature Hub item `Config/AGENTS.md`) — /update-ai thay bằng bản mới. Project KHÔNG sửa file này: chỉ dẫn riêng của project ghi vào CLAUDE_PROJECT.md. -->
# AGENTS.md

Chỉ dẫn cho **Codex** (và mọi agent CLI đọc `AGENTS.md`) trong project sinh từ EZG Unity game template.
Claude Code đọc `CLAUDE.md`; file này chỉ nối agent khác vào cùng hợp đồng đó — nội dung thật của project
nằm ở `CLAUDE.md` + `CLAUDE_PROJECT.md`, không chép lại ở đây.

## Đầu mỗi phiên — đọc trước khi lên kế hoạch hay sửa bất cứ gì

Codex không tự nạp những thứ Claude Code nạp sẵn, nên tự đọc theo thứ tự:

1. **`CLAUDE.md`** (root repo) — chỉ dẫn dùng chung: kiến trúc, nơi đặt code, quy ước, branch, backlog. Đọc
   hết. Dòng `@CLAUDE_PROJECT.md` ở cuối là cú pháp import của Claude Code — Codex không tự mở rộng nó.
2. **`CLAUDE_PROJECT.md`** (root repo) — chỉ dẫn riêng của game này; **thắng `CLAUDE.md`** khi mâu thuẫn.
   Thiếu file → chạy bootstrap (mục cuối) rồi đọc.
3. **Mọi file `.claude/rules/*.md`** — luật luôn áp dụng. Đọc lại rule liên quan trước một task trong phạm
   vi của nó.
4. **Override + trạng thái base** (Claude Code nhận qua hook SessionStart, Codex phải tự chạy):
   ```bash
   python3 .claude/skills/update-ai/scripts/ezg_base.py session-context   # Windows: py -3 (hoặc python) thay python3
   ```
   Không in gì = không có override. Có override cho một skill / agent / rule / doc → đọc file override đó
   trước khi làm theo item đó; override thắng bản base khi mâu thuẫn.

`.claude/docs/*` không đọc sẵn — chỉ đọc khi task, skill hoặc `CLAUDE.md` trỏ tới.

## Không sửa file của base

Mọi file AI mà base EZG ship (`CLAUDE.md`, `AGENTS.md`, skill, command, agent, rule, docs, script trong
`.claude/` — danh sách ở key `files` của `.claude/ezg-base.lock.json`) là **của base**: lần cập nhật sau ghi
đè phần sửa tại chỗ. Claude Code có hook chặn; **Codex không có hook đó**, nên trước khi sửa hoặc tạo file
trong `.claude/`, hay sửa `CLAUDE.md` / `AGENTS.md`, tự kiểm (path tương đối root repo, dùng `/`):

```bash
echo '{"tool_input":{"file_path":".claude/rules/code-style.md"}}' | python3 .claude/skills/update-ai/scripts/ezg_base.py guard
```

- Không in gì → được sửa.
- In JSON có `"permissionDecision": "deny"` → file của base: **không sửa** (kể cả bằng `sed`, `cat >`, copy
  đè); ghi phần riêng vào chỗ `permissionDecisionReason` chỉ, rồi làm tiếp task.

Phần riêng của project (chi tiết: rule `base-ownership`):

| Muốn | Ghi vào |
|---|---|
| Chỉ dẫn chung cho project — kể cả khi được bảo "sửa `AGENTS.md`" hay "sửa `CLAUDE.md`" | `CLAUDE_PROJECT.md` |
| Chỉnh cách một skill / command / agent / rule / doc của base làm việc | `.claude/project/overrides/<kind>/<tên>.md` |
| Skill / command / agent / rule riêng của project | `.claude/<skills\|commands\|agents\|rules>/local-<tên>` |

`.claude/` là nguồn chuẩn; `.agents/` chỉ là link trỏ về nó — luôn sửa trong `.claude/`.

## Skill, command, subagent

- **Skill**: bản gốc ở `.claude/skills/<tên>/SKILL.md`. Codex liệt kê skill qua `.agents/skills` (link về
  `.claude/skills` do bootstrap tạo). Danh sách skill của project trống → `.agents/` thiếu hoặc đã thành thư
  mục thật: chạy bootstrap rồi mở lại phiên Codex. Trước khi làm một feature, đọc `SKILL.md` của mọi hệ thống
  task đụng tới.
- **`/<tên>`** (user gõ hoặc skill nhắc tới): dùng `.claude/skills/<tên>/SKILL.md` nếu có, không thì
  `.claude/commands/<tên>.md` — đọc hết file rồi làm theo đúng các bước.
- **Tên tool trong skill là của Claude Code** — dùng tool tương đương của bạn, đừng bỏ bước vì tên tool khác:
  `Read` / `Grep` / `Glob` = đọc, tìm file bằng shell · `Edit` / `Write` / `MultiEdit` = sửa file (apply_patch)
  · `Bash` = shell · `TodoWrite` = plan · `AskUserQuestion` = hỏi bằng text (phiên headless / backlog loop:
  theo "Autonomous decision policy" của skill, không dừng lại để hỏi).
- **Subagent** `.claude/agents/<tên>.md`: khi skill bảo spawn subagent `<tên>` — phiên có tool tạo subagent
  (vd `spawn_agent`) thì giao cho subagent, lấy nội dung file agent làm chỉ dẫn kèm đúng prompt skill mô tả;
  không có thì tự làm ngay trong phiên: đọc file agent, áp đúng tiêu chí chặn của nó, trả kết quả / verdict
  đúng format skill chờ. Không bao giờ coi một gate (review, security, QA) là đã qua khi chưa thực sự chạy nó
  (gate mà `resume` cho dùng lại qua `checkpoint --reused` đã chạy thật ở attempt trước).
- Tên model trong skill / agent (`opus`, `sonnet`, `haiku`, `model:` ở frontmatter) là của Claude: bỏ qua,
  dùng model của phiên Codex.

## MCP, hook, cấu hình

- `.mcp.json` và `.claude/settings.json` chỉ Claude Code đọc. MCP server của project (`unity`, `codegraph`,
  `gitlab`, `ezg`, `bughub`…) muốn dùng trong Codex thì khai ở `~/.codex/config.toml` (`[mcp_servers.<tên>]`).
  Skill cần tool MCP (`unity_*`, `codegraph_*`…) mà phiên không có → nói rõ bước nào không chạy được (vd
  compile check), không đoán hay giả kết quả.
- Hook của Claude Code không chạy trong Codex: bước 4 ở đầu phiên và mục "Không sửa file của base" thay cho
  chúng.

## Bootstrap

Sau khi clone, hoặc khi `.agents/` thiếu / là thư mục thật, hoặc thiếu `CLAUDE_PROJECT.md` (idempotent —
chạy lại luôn an toàn):

```bash
bash .claude/scripts/bootstrap.sh                                          # macOS / Linux
```
```powershell
powershell -ExecutionPolicy Bypass -File .claude/scripts/bootstrap.ps1     # Windows
```
