# Style pack theo game

`game-vfx-craft` giữ phần chung (cả review lenses lẫn production core). Mỗi game nên có một skill riêng (`gamevfx-<mã game>`) chứa phần **chỉ đúng cho game đó**; làm FX game nào thì
nạp `game-vfx-craft` + skill của game đó. Mâu thuẫn → skill riêng của game thắng, lời dev trong task thắng tất cả. Style pack không ship kèm bộ này.

| Hướng mẫu | Đặc điểm | Kỹ thuật hợp |
|---|---|---|
| Cute, nền pastel sáng | hình tròn mềm, cel 3–4 tông, viền sticker cho đồ vật | FX vẽ code + shader cel / Shape / Ring / Water, đế alpha đậm dưới lớp cộng |
| Mực, nền tối | viền mực cho vật rắn, nước mềm trong | một-quad-mỗi-lớp, hình vẽ hoàn toàn trong shader (shader-cookbook §3) |
| Mềm sáng, nhìn từ trên | đệm alpha dưới mọi lớp cộng, mở đầu ngả trắng rồi chuyển màu, va chạm một texture gai mảnh | texture đóng gói kênh (tông · quầng · ăn mòn · dáng), ParticleSystem |

Thêm game mới: theo `references/project-onboarding.md` §3, rồi ghi một dòng vào bảng của project.
