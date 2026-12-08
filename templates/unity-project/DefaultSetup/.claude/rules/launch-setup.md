# LAUNCH SETUP — phần NGOÀI gameplay (định danh, key, ads, tracking, Firebase, IAP, build, QA, lên store)

Task chạm tới bundle id / store app, key SDK / AppSecrets, quảng cáo, tracking, Firebase / Remote Config, gói IAP + receipt
(tangle), ký app / build / AutoBuild, BugHub / cheat, chuẩn bị ship → **đọc `.claude/docs/LAUNCH-SETUP.md` trước khi làm**
(bản đầy đủ, tách khỏi rule để khỏi nạp vào mọi phiên).

Tối thiểu luôn nhớ: không dùng lại key của game khác, key chưa có thì để rỗng + ghi "còn thiếu" vào `CLAUDE_PROJECT.md`;
không commit / in keystore, cert, token; mỗi build tăng version, chỉ lên TestFlight / Play `internal` trừ khi người duyệt yêu cầu rõ;
mua IAP trong Editor không chứng minh gì — cần tangle đúng app + mua thử trên máy thật.
