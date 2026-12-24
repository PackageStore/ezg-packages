# Làm cả loạt nhanh — nhiều subagent + worktree + nhiều Unity

Đã chạy thật với 27 nhân vật + 4 đại chiêu, 5 nhóm song song (mỗi nhóm một worktree + một Unity), gộp thành 7 commit.
Dùng khi dev bảo "làm hết các con còn lại", "spawn subagent", "bật thêm worktree / unity cho nhanh".

## 1. Chia việc
- Chia theo **nhóm cùng độ hiếm** (Hiếm · Sử thi đợt 1 · Sử thi đợt 2 · Huyền thoại · tối thượng…): cùng cấp = cùng mức lớp, dễ soát đều tay.
- Số nhóm = số Unity máy chịu được: mỗi Editor ~3–5 GB RAM khi Play + quay; giữ ~8 GB cho hệ thống và Editor chính. Hỏi dev nếu không chắc.
- Việc dùng chung (kit FX mới, shader mới) làm **trước** ở một nhóm / tự làm, merge vào base rồi mới cắt worktree cho các nhóm — tránh mỗi nhóm
  tự chế một bộ.

## 2. Brief cho subagent (mỗi nhóm một brief đầy đủ — subagent chỉ biết những gì brief nói)
- Danh sách nhân vật + độ hiếm + file code chiêu + art cần đo; đường dẫn worktree + **cổng Unity** của nhóm.
- Đọc bắt buộc: `rules/working-rules.md`, `rules/aesthetic-rules.md`, `references/recipes.md`, style pack của game, fx-log mục liên quan.
- **Tiền tố tên riêng cho nhóm** (vd `Rk`, `E1`, `E2`, `Lg`) cho mọi hàm / biến / bảng màu / file kit của nhóm → khi gộp không trùng tên.
  Tên file mỗi nhân vật kiểm trùng với nhóm khác trước (hai nhân vật cùng loài khác món → đặt tên theo món, vd `RoastLion`).
- Phạm vi: chỉ file của nhóm + nhánh id trong file hook dùng chung; **không đổi hành vi nhân vật khác**; không commit (hoặc commit trên nhánh
  worktree nếu orchestrator cần cherry-pick — nói rõ).
- Đầu ra: video Lab / Trước | Sau ở thư mục chung, tờ khung, bảng mỗi con làm gì, danh sách file đổi.
- Cổng tự kiểm trước khi báo xong: compile 0 lỗi, đo (capture §D), tự soi tờ khung từng con.
- Agent hết hạn mức / lỗi API / Unity tắt → mở lại Unity, gửi tiếp cho agent đó (SendMessage), không làm lại từ đầu.

## 3. Worktree + Unity phụ
```bash
git worktree add -b claude/fx-<nhóm> ../<proj>-fx-<nhóm> <base>
robocopy <gốc>\Library <wt>\Library /E /MT:16 /XF EditorInstance.json /XD ScriptAssemblies   # mã 0–7 là thành công; khỏi import lại
```
- Mở Unity bằng PowerShell `Start-Process "<Editor>\Unity.exe" -ArgumentList '-projectPath "<wt>"'` (xoá `Temp/UnityLockfile` +
  `Library/EditorInstance.json` nếu có). Đợi MCP thấy instance mới (`unity_list_instances`), ghi cổng.
- Unity phụ hay bị tắt (hết RAM, dev đóng) → mở lại đúng lệnh trên rồi tiếp. Trước khi mở lại xoá luôn `<wt>\Temp\__Backupscenes`
  (Unity chết ngang để lại backup scene → lần mở sau hiện hộp hỏi khôi phục, dev phải bấm; Unity phụ chỉ để quay, không cần backup).
- Đóng / mở lại session chỉ giết cây tiến trình của session đó,
  còn Unity mở bằng `Start-Process` đã tách khỏi cây (cha powershell thoát ngay). Đừng mở Unity phụ bằng lệnh chạy nền / chờ Unity thoát
  (`run_in_background`, `Start-Process -Wait`, `&` trong Bash) — khi đó nó nằm trong cây session và chết theo.
- Compile check theo dll: Refresh → chờ `Library/ScriptAssemblies/Assembly-CSharp.dll` mới hơn file vừa sửa → đọc lỗi; dll không đổi = có lỗi compile.

## 4. Gộp
1. Mỗi nhóm commit trên nhánh worktree của mình (chia commit theo nhóm).
2. Tạo nhánh gộp từ base, `cherry-pick` lần lượt. Conflict ở file hook dùng chung (switch theo id, chuỗi `if (!A(...) && !B(...))`) → **giữ
   nhánh của cả hai nhóm**, không chọn một bên.
3. Compile nhánh gộp. Lỗi trùng tên (hàm / biến hai nhóm cùng đặt) → đổi tên ở nhóm sau, sửa bằng `git commit --fixup <commit nhóm đó>` rồi
   `GIT_SEQUENCE_EDITOR=true git rebase -i --autosquash <base>` để lỗi nằm đúng commit.
4. Phiên khác đã push lên nhánh base trong lúc làm → rebase nhánh gộp lên remote mới nhất, compile lại; hàm dùng chung bị phiên kia xoá / đổi →
   chép phần mình cần vào file của mình (không sửa file của phiên kia).
5. Kiểm nhân vật cũ không đổi: diff các file hook — nhánh mới đều gated theo id.
6. Push `HEAD:<nhánh VFX>`, rồi fast-forward checkout chính, compile ở checkout chính.

## 5. Dọn
`git worktree remove --force` từng worktree nhóm, xoá nhánh tạm `claude/fx-*`, tắt Unity phụ (giữ Editor chính). Không đụng worktree / nhánh
của phiên khác; worktree lạ có file chưa commit → hỏi dev.
