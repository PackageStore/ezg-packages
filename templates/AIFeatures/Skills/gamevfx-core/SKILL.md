---
name: gamevfx-core
description: Cách làm VFX game mobile dùng được cho MỌI dự án Unity — gom từ skill game-vfx (quy chuẩn EZG) và các vòng Lab đã duyệt ở nhiều dự án thật. Gồm luật làm việc (≥ 3 bản khác hướng, video tốc độ thật, chỉ sửa đúng phần bị chê, đo không đoán, commit chia việc khi được bảo, không tên game khác), luật thẩm mỹ chung (lực của cú trúng, đế alpha + cộng sáng, glow / viền theo chất liệu, nhịp ms, hình 9 nguyên tắc tương phản, không lớp nào đứng yên, tan có thứ tự, cấp độ hiếm, vòng theo chất liệu, nước toả vẽ code, lửa đáy tròn erosion đi lên, tụ chiêu + muzzle, sparkle tự nhiên, vật mở ra bằng hydra + flare, 2.5D bóng đất), quy trình Lab → chốt → vào game → Trước | Sau → artifact, làm song song nhiều subagent + worktree + nhiều Unity, shader cookbook (cel, ring, water, shape erosion, proc), texture (vẽ code, img-gen, hydra, VFX Library), quay / ghép / đo bằng script, và bản chép bộ tạo flipbook game-vfx. Dùng khi làm, sửa, quay, duyệt hay đưa vào game FX của bất kỳ game nào — "làm fx cho …", "làm lại vfx chiêu …", "đòn thường / chiêu nộ / đại chiêu", "impact", "vòng toả", "nước nổ", "lửa", "làm vài bản rồi quay cho tôi xem", "cho vào game rồi commit", "quay trước sau", "làm hết các con còn lại", nhất là ở dự án MỚI chưa có skill style riêng. Dự án đã có skill style riêng (`gamevfx-<mã game>`) thì nạp skill đó kèm theo — luật riêng của dự án thắng. Không dùng cho tween UI, animation nhân vật, cut-in toàn màn.
---

# gamevfx-core — VFX game mobile, dùng cho mọi dự án

`<skill>` = thư mục chứa file này (`.claude/skills/gamevfx-core` khi cài qua Feature Hub, hoặc `~/.claude/skills/gamevfx-core`). Đây là phần **không đổi theo game**: cách làm việc với dev VFX,
luật thẩm mỹ đã được duyệt nhiều lần ở nhiều game, công cụ quay / đo, shader và code mẫu. Thứ chỉ đúng cho một game (bảng màu, sorting
layer, đường spawn, tên map, art nhân vật, bản đã chốt) nằm ở **style pack** của game đó (`styles/`) hoặc file của chính project.

## Đọc theo thứ tự
1. **`rules/working-rules.md`** — làm việc với dev: phương án, video, chốt, sửa đúng phần, đo, commit, báo cáo. BẮT BUỘC.
2. **`rules/aesthetic-rules.md`** — luật thẩm mỹ chung (lực, màu, glow, viền, nhịp, hình, lớp, hạt, tan, cấp độ hiếm, đại chiêu). BẮT BUỘC.
3. **`references/project-onboarding.md`** — vào một project: tìm style pack / ArtStyle / quy chuẩn, đo art nhân vật, dựng profile, hỏi dev gì.
4. **`references/recipes.md`** — công thức đã chốt, có code mẫu: cú trúng đòn thường, hào quang hỗ trợ, vòng theo chất liệu, nước toả vẽ
   code, lửa đáy tròn, tụ chiêu + muzzle, trail hút, sparkle tự nhiên, vật mở ra + flare, đại chiêu diện rộng.
5. **`references/workflow.md`** — Lab → ≥ 3 bản → quay → dev chốt → vào game → đối chiếu → Trước | Sau → artifact → commit khi được bảo.
6. **`references/parallel-production.md`** — làm cả loạt (hàng chục nhân vật): chia nhóm, brief subagent, worktree + nhiều Unity, tên
   không trùng, gộp nhánh, sửa lỗi gộp, dọn.
7. **`references/texture-design.md`** — 9 nguyên tắc hình, công thức vẽ code, img-gen, hydra, VFX Library, checklist 14 câu.
8. **`references/shader-cookbook.md`** — shader mẫu (`templates/shaders/`), khối dựng sẵn, preset theo chất liệu, bẫy keyword / stream / `_Time`.
9. **`references/capture.md`** — quay preview scene / trong Play, ghép video, đo (chuyển động, độ phủ, trọng tâm, hướng lửa), soi ref.
10. **`references/reference-study.md`** (+ `ref-notes/`) — bộ ref cartoon đã xem đủ mọi frame: nhịp ms, màu, cách tổ chức FX.
11. **`references/game-vfx-standard.md`** — quy chuẩn VFX EZG (prefab, pool, trần mobile, tên) + bộ tạo flipbook ở `vendor/game-vfx/`.

## Luật cứng (tóm)
- **Lời dev trong task > style pack / ArtStyle của project > file này.** Luật dev vừa nói ghi ngay vào nơi đúng (style pack của game; luật
  chung cho mọi game thì ghi vào `rules/` của skill này, kèm lý do).
- **Không commit / push tới khi dev nói.** Mỗi vòng **≥ 3 bản khác hướng** + bản hiện tại ở cột đầu; video **tốc độ thật**; tự soi ảnh
  trước khi gửi. Dev chê phần nào sửa đúng phần đó; chọn 1 bản + chỉnh 1 điểm → 1 bản sửa cạnh bản đó. Không đổi thứ dev chưa chê.
- **Không đụng FX đã chốt ở phiên trước** khi làm loạt mới, trừ khi dev cho phép đích danh (bộ chung mới chỉ áp cho phần đang làm).
- **Đòn có lực**: hình chạm màu thân nhân vật, to cỡ thân mục tiêu, đế alpha + cộng sáng + lõi trắng, nảy → co (không xoay), quầng + ✦ dư âm.
- **Không lớp nào đứng yên**; hết chuyển động là tan ngay. Glow / viền theo **chất liệu**, mạnh / nhẹ theo **cấp**. Cấp hiếm cao hoành tráng hơn rõ.
- **Đo, không đoán**: chuyển động, độ phủ so bản hiện tại, trọng tâm, hướng lửa — script ở `scripts/`.
- Commit **chia theo việc**, chỉ file mình làm, không file rác / cảnh quay tạm / `.meta` lạ. **Không tên game / hãng / nhân vật bên thứ ba**
  ở bất cứ thứ gì ghi ra (code, comment, file, commit, prompt gen ảnh, artifact).
- Bộ VFX Library / img-gen / hydra: hỏi dev trước theo luật của style pack (mặc định: đưa ảnh ra hỏi trước mỗi lần dùng thư viện; hydra để
  dành cho cấp cao / đòn kết).

## Đường đi nhanh
| Việc | Làm |
|---|---|
| Vào dự án mới, chưa có style | project-onboarding.md → tạo style pack (styles/README.md) → hỏi dev hướng VFX |
| Đòn thường một nhân vật | recipes §1 → đo màu sprite → Lab ≥ 3 bản quanh công thức (workflow §2–§4) |
| Chiêu nộ / chiêu hỗ trợ | aesthetic §L–§M · recipes §2–§3 |
| Đại chiêu / Huyền thoại / tối thượng | aesthetic §N · recipes §5–§9 · workflow §3b (vòng nhiều hướng kỹ thuật, bảng tick) |
| Nước / lửa / vòng / sparkle | recipes §4–§8 · shader-cookbook §2 |
| Cần texture | texture-design §3 (code) → §4 (img-gen / hydra / thư viện) → checklist §5 |
| Làm cả loạt nhân vật nhanh | parallel-production.md |
| "Cho vào game / commit / quay trước sau / update artifact" | workflow §5–§9 |
| FX đứng yên / bị cắt / vệt đen / vệt nối | shader-cookbook §Bẫy · capture §Tách lớp |
| Dev gửi ref video / GIF | capture §E — xem ĐỦ MỌI FRAME, ghi ref-notes, chỉ lấy nguyên tắc |
| Prefab flipbook vẽ code theo quy chuẩn EZG | game-vfx-standard.md → `vendor/game-vfx/GUIDE.md` |

## Thư mục
`rules/` luật · `references/` tài liệu · `scripts/` Python đo / ghép (chạy `python -X utf8 -I`) · `templates/shaders/` 5 shader mẫu
(tên `VfxCore/FX/*` — đổi tiền tố khi chép) · `templates/code/` code mẫu đã chạy trong game (`.cs.txt`, đọc rồi chép phần cần) ·
`styles/` style pack từng game · `vendor/game-vfx/` bản chép skill game-vfx của EZG (bộ tạo flipbook + quy chuẩn).
