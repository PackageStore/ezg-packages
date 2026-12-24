# Quy trình một FX — Lab → chốt → vào game → Trước | Sau → artifact → commit (khi được bảo)

Khung chung cho mọi dự án. Đường dẫn cụ thể (thư mục Lab, builder, runner quay, nhánh, cổng Unity) lấy từ style pack / project profile.

## 0. Chuẩn bị
- `unity_list_instances`: nhiều Editor đang mở → chọn đúng instance của project (hỏi dev nếu không rõ), luôn truyền `port`.
- Session chạy trong worktree mà Unity mở ở checkout gốc: soạn ở worktree rồi chép sang gốc; trước khi đè file đã có ở gốc thì `diff`.
  Thư mục gốc có việc dở của người khác → không đè.
- Đọc: code chiêu (kiểu aim, bán kính / tầm, thời lượng, hướng, lực đẩy, lúc gọi FX), dữ liệu chiêu (JSON / CSV: độ hiếm, giá trị), art
  nhân vật + vật cầm / món (đo màu PIL), art quái (màu thân để tách phe), map sáng nhất + đậm nhất.
- Đọc mục cùng hệ trong fx-log của style pack (đã chốt / đã bị bác gì).

## 1. Thiết kế phương án
- ≥ 3 bản khác nhau rõ, mỗi bản một câu: ý tưởng hình, motif, chất liệu từng lớp (→ viền / glow theo aesthetic §C–§D), cấp (→ số lớp,
  độ mạnh), nhịp ms từng pha (§F), có mặt cute không (§E, nếu game cute).
- Khớp nhịp gameplay thật (thời gian bay, lúc trúng, bật lùi, thời lượng vùng). FX không chạy nhịp riêng.

## 2. Texture
Thứ tự nguồn (texture-design): vẽ code → img-gen (hình khó) → sprite-gen / hydra (chuyển động khó; cấp cao, hỏi dev) → VFX Library (đưa ảnh
hỏi dev trước mỗi lần). Mọi texture qua checklist 14 câu.

## 3. Lab
- Prefab / spec Lab ở thư mục Lab riêng (không vào thư mục chính thức, không vào catalog). Material cel mới: tạo xong đọc lại
  `shaderKeywords`; build Lab HAI lần khi vừa tạo material mới.
- FX vẽ bằng code: cờ tĩnh `Lab<Tên>` (0 = hiện tại) trong một file Lab riêng + móc tạm có comment "LAB tạm … xoá khi chốt". Cảnh quay Lab
  `random seed` cố định mỗi cảnh (so được cạnh nhau), `finally` trả cờ về 0.
- **Bản mới đánh số tiếp** (vòng 2 = 4–6, vòng 3 = 7–9, sửa 1 điểm = 10…), không đè bản cũ — để so lại và làm "Trước" về sau.
- File `.cs` / `.shader` mới → Refresh → chờ compile → lỗi compile = 0 → `ShaderUtil.GetShaderMessages` = 0.

## 3b. Vòng duyệt nhiều bản (FX lớn: đại chiêu, cả loạt nhân vật)
- Mỗi vòng nhiều bản khác **hướng kỹ thuật**; video `{ 0 hiện tại, <bản dev chọn>, <bản mới> }`.
- Bảng tick / artifact duyệt (working-rules A11). Con đã chốt rút khỏi vòng sau.
- **Cổng đo trước khi gửi** (capture §D): độ phủ ≥ 1,2× bản hiện tại (trừ khi đẩy phủ thành tường đặc — khi đó ưu tiên thoáng và nói rõ),
  lửa / khói đi lên ≥ 0,6, trọng tâm cùng độ cao bản hiện tại, ngân sách, tờ khung soi từng ý dev đã sửa chưa.
- Quay Lab 30 fps cho nhanh (chụp mỗi 2 khung, game vẫn bước 1/60 s → ghép 30 fps vẫn đúng tốc độ thật).

## 4. Soát → quay → gửi
1. Ảnh tĩnh từng mốc → nhìn. Lỗi hình → tách lớp.
2. Quay: ≥ 3 bản + bản hiện tại cột đầu; map theo working-rules A3.
3. Đo chuyển động — không khung nào đứng khựng giữa đời.
4. mp4 tốc độ thật → `SendUserFile`; trả lời bảng mỗi bản khác gì + điều chưa sửa + "chưa commit gì".
5. Dev chê một phần → sửa đúng phần đó, bản mới cạnh bản cũ, quay lại so.

## 5. Vào game (khi dev chốt)
- Prefab: spec / builder chính thức giữ đúng toán + số của bản chốt; thêm key catalog đúng chỗ (key mới thêm cuối, không đổi thứ tự dòng khác).
- FX vẽ code: lần theo **đúng đường gọi khi cờ = bản chốt** (biến tĩnh, bảng màu, helper ở file vòng trước), chép gọn vào file chính thức mỗi
  nhân vật, bỏ mọi nhánh / bản khác; tên không còn chữ Lab / bản N / vòng / cờ. Comment đầu file: nhân vật, bản chốt + ngày + câu chốt nguyên
  văn, từng lớp làm gì.
- Gỡ móc Lab xong `git diff` các file chỉ có móc phải **trống**; xoá dòng bằng Edit dễ dính dòng kế (comment nuốt `return`) — đọc lại diff.
- Kiểm bằng reflection rằng mọi hàm `partial` đã có thân (partial thiếu thân bị bỏ im lặng, không lỗi compile).
- Shader mới lần đầu vào game: shader-cookbook §1. Xoá material / texture / shader chỉ bản bỏ đi dùng; liệt kê hình còn dùng / không dùng.

## 6. Đối chiếu + dọn Lab
- Quay bản chính thức đúng khung Lab → `.claude/scripts/vfx-motion-check.py <chính thức> --ref <Lab>`; khác chỉ do seed là đạt.
- Xoá thư mục Lab, file Lab, cảnh quay Lab. Compile 0 lỗi, Console sạch khi Play.

## 7. Quay Trước | Sau
- Còn khung "bản 0" ở Lab cùng seed / crop → dùng làm Trước.
- Không còn (FX sửa qua nhiều commit): quay ở 2 commit bằng 2 worktree detach (`<commit trước khi sửa>` và `HEAD`) + 2 Unity
  (parallel-production §3 cách chép Library + mở Unity), cùng một cảnh tạm (`templates/code/FxScenes.BeforeAfter.cs.txt`), Play, quay song
  song → `scripts/ba_pair.py`. Xong tắt Unity, `git worktree remove --force`. Cảnh quay không commit.

## 8. Artifact Trước | Sau
- Project có artifact duyệt FX (vd "Skill FX Review"): **đọc bản mới nhất trước** (`Artifact read`; phiên khác có thể
  đã sửa bố cục), giữ nguyên bố cục + mọi clip cũ, chỉ thêm / thay mục của mình. Xếp theo cách artifact đang xếp (vd theo độ hiếm, có jump bar +
  số đếm); nhóm mới (vd "Tối thượng", "Nước nổ mới") thêm thành phần riêng cùng kiểu.
- Clip: Trước | Sau tốc độ thật, nhãn map; poster jpg; publish chỉ các file đổi.

## 9. Ghi lại + commit
- fx-log của style pack: hệ / key / bản chốt / bảng màu hex / luật hình / "Lý do:" trích nguyên câu dev.
- ArtStyle của project: chỉ ghi khi project dùng ArtStyle cho VFX và dev đồng ý.
- Commit + push: working-rules §D.
