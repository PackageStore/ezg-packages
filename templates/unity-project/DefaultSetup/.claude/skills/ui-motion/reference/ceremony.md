# Màn diễn theo kịch bản (rương, gacha, lên cấp, kết quả…)

Luật đầy đủ: quy chuẩn mục 12 (kịch bản, dựng, luật) và 13 (VFX UI). File này là trình tự làm.

**Người dùng không phải nghĩ ý tưởng.** Giao "làm màn mở rương", "màn gacha chán quá", "thêm hiệu ứng lên cấp" là đủ để làm. Không
hỏi lại "muốn diễn thế nào", không đưa ba phương án. Chỉ hỏi khi thiếu thứ chỉ người dùng biết (màn nào, phần thưởng lấy ở đâu).

## 1. Chọn kịch bản

1. Tra bảng 12.1 theo **tình huống**, không theo tên màn. Có dòng khớp: dùng kịch bản đó.
2. Không khớp: viết kịch bản theo năm nhịp ở 12.4, trả lời đủ câu hỏi của từng nhịp.
3. **Nhận thưởng ("Chúc mừng nhận được", claim, reward popup) là màn diễn dải băng**, `UIMotionClaimCeremony`: băng tràn hai mép màn,
   không khung hộp, không header, không nút X. Người dùng gọi nó là "popup nhận thưởng" thì vẫn làm dải băng. Chỉ làm popup hộp khi
   người chơi phải chọn hoặc đọc kỹ (quy chuẩn 12.1).
4. **Màn bán gói IAP (starter pack, special offer, thẻ tháng, cửa hàng gói) là màn chào gói**, `UIMotionOfferCeremony`, quy chuẩn 12.5.
   Tự chọn bố cục theo số gói: một gói hoặc vài gói khác loại → một gói; cùng gói nhiều mức giá → nhiều mức; 2–3 gói để so → kệ thẻ.
5. Nói với người dùng **một câu**: chuyện gì xảy ra, vì sao hợp màn này. Rồi làm luôn.
6. Người dùng chỉ hỏi cách làm, chưa cho sửa file: trả lời một kịch bản, các bước dựng, hình còn thiếu, chỗ cộng thưởng. Khảo sát bằng
   `survey --out <folder ngoài project>`, không chạy `init`.

Khảo sát (`survey`) in dòng "Màn nên diễn theo kịch bản mà chưa có": đoán theo tên prefab, mở prefab ra xem rồi mới kết luận. Không
tự làm lại màn người dùng chưa nhắc tới; nêu ra là đủ.

## 2. Xem màn đang có

- Màn đã có animation riêng (Animator, tween tay, coroutine): đọc xem nó đang làm gì, code nào chờ nó xong. Thay bằng màn diễn thì
  bỏ hẳn phần cũ, không để hai bên cùng chạy một khối.
- Tìm chỗ game **quyết định và cộng phần thưởng**. Phải cộng và lưu trước khi gọi `Play`. Code cũ cộng ở cuối animation thì dời lên.
- Tìm sprite dùng được: rương thân / nắp rời, mặt sau thẻ, khung độ hiếm, icon món. Thiếu nắp rời hay mặt sau thẻ thì nói rõ
  thiếu hình gì, cỡ nào (bảng hình cần có, quy chuẩn 12.2); `art.Sprite` trả null cho hình đó thì khung giữ khối màu.

## 3. Dựng

1. `UIMotionCeremonyScaffold.Create(kind, parent, art)` (code editor, chạy qua MCP Unity hoặc batch), hoặc nhờ người dùng bấm
   **GameObject/UI Motion/Màn diễn/…**. `art.Sprite` nhận tên hình trong khung (`chest_body`, `chest_lid`, `chest_lid_open`,
   `chest_interior`, `card_back`, `card_frame`, `level_core`, `lock_body`, `wheel_disc`…) trả sprite của game; `art.Text` gán
   font; `art.SafeArea` gắn component vùng an toàn của project.
2. Chỉnh cỡ và chỗ khối theo bố cục của game. Giữ thứ tự con và khối `Visual`.
3. Tạo `UIMotionCeremonyConfig` của project (một game một cái, để cạnh RoleMap), gán vào mọi màn diễn. Màu độ hiếm lấy theo bảng màu
   độ hiếm của game.
4. Code game: cộng và lưu thưởng → `Play(…, onClosed)` → `onClosed` chuyển màn. Không gắn thêm motion lên khối bên trong.
5. Có prefab hạt riêng: đưa vào bảng prefab của config, chỗ nào màn nào đọc xem 13.4.
6. Màn chào gói: tìm chỗ game gọi cửa hàng, nối `BuyRequested`; **mọi** nhánh trả lời (thành công, huỷ, lỗi mạng, hết giờ chờ) phải tới
   `CompleteBuy` hoặc `CancelBuy`. Giá lấy chuỗi cửa hàng; không tự điền giá cũ, %, đồng hồ khi game không có số thật.
7. Tiếng: map key `ui.ceremony.<mốc>` trong sink, hoặc gán clip trong config.

## 4. Màn chưa có component

Viết class con của `UIMotionCeremony` trong **code của project** (không sửa folder module). Đọc `UIMotionUnlockCeremony` trong module
làm mẫu. Bắt buộc:

- `Evaluate(t)` chỉ phụ thuộc `t`: không tween, không coroutine, không cộng dồn theo khung, không `Random` không hạt giống.
- `Play`: `Prepare(onClosed)` → ghi nội dung → `Track` từng khối → `Mark` từng mốc → `Run(tổng thời gian)`.
- `NextStop(t)`: lần chạm đầu tới cao trào, lần sau tới cảnh cuối.
- Cần nhịp ra lúc đóng: ghi đè `OutroSeconds`, đọc `LeaveProgress` trong `Evaluate`.
- `CollectProblems`: khai khối bắt buộc để gate M-14 bắt.
- Giảm chuyển động (`Reduced`): đứng ở cảnh cuối, không rung, không loé.

## 5. Kiểm rồi gửi

- [ ] Gate sạch (M-14 báo thiếu khối, motion giành khối)
- [ ] Bấm thử từ nút thật của game: chạy hết; chạm giữa chừng; chạm dồn; đóng rồi mở lại; tắt màn giữa chừng
- [ ] Thưởng đã cộng kể cả khi tắt màn giữa chừng
- [ ] Đủ độ hiếm: thường, hiếm, huyền thoại. Màn kết quả: cả thắng lẫn thua
- [ ] Màn chào gói: huỷ mua, mua xong nối sang màn nhận đồ, đổi gói rồi bấm mua ngay, hết giờ lúc đang mở, mở lại lần hai; giá dài nhất
- [ ] Tên dài nhất, số lớn nhất, nhiều quà nhất không tràn
- [ ] Vùng an toàn ở tỉ lệ project quy định
- [ ] GIF nhẹ gửi người dùng. Quay **ngoài Play mode** (scene tạm, trên bản chép): `Play(…)`, rồi mỗi khung `Advance(1f / fps)` →
  `Canvas.ForceUpdateCanvases()` → `camera.Render()` vào RenderTexture. Đúng nhịp dù máy chậm; trong Play mode đồng hồ tự chạy thêm nên
  sai nhịp

Người dùng chê "chán", "nhạt": chỉnh theo thứ tự nhịp **Nén** (dài hơn, lực rõ hơn) → khựng trước Bùng → chênh lệch giữa các độ hiếm.
Thêm hạt là việc sau cùng.
