# TikTok: đọc nguồn công khai và hiển thị lỗi thu thập

Cập nhật 15/12/2026. Code adapter thuộc main repo: `kol.tiktok_source` và
`kol.crawler_runtime`; không sửa source/snapshot tool crawler bên ngoài.

## Luồng nguồn mới

Collector gọi `python -m kol.crawler_runtime crawl ...`. Wrapper giữ nguyên CLI,
checkpoint, kiểm soát pause/cancel, checksum và validator của tool; chỉ thay adapter
TikTok trong process hiện hành, khôi phục các hook khi kết thúc. YouTube và các
adapter khác giữ luồng cũ.

1. Đọc trang nhúng công khai `/embed/@handle`, kiểm tra handle và tác giả từng ID.
   Chỉ dùng tối đa **10 video trong cửa sổ công khai gần đây**, không giả định đã
   phân trang toàn lịch sử. Private/rate limit/challenge được báo riêng, không
   giải challenge, giả chữ ký hay retry dồn.
2. Dùng Chromium headless thông thường mở URL video để đọc JSON metadata nguồn.
   Kiểm tra ID video và author.uniqueId đúng nguồn. `creator_id` lấy secUid/ID
   nguồn, ngày đăng lấy createTime của video; thiếu thì giữ null để quarantine.
   Không suy ngày đăng từ video ID hoặc thời gian thu thập.
3. Video và một thumbnail có ID ổn định. source_revision bỏ URI CDN hết hạn và
   thời điểm quan sát khỏi fingerprint, vẫn phản ánh caption/tác giả/ngày đăng.
   Raw metadata nguồn được giữ riêng. Không có frame/keyframe.
4. Video được stream bằng User-Agent/Referer và cookie của chính phiên duyệt vừa
   đọc metadata. Cookie chỉ dùng trong bộ nhớ; không export, in hoặc đưa vào raw.
   Không lấy cookie từ trình duyệt cá nhân. Chỉ dùng credential người vận hành đã
   cấu hình dưới `/data/collector-auth` nếu có. Mẫu thật đã chạy không cần cookie
   đăng nhập của người dùng.
5. Chỉ cho HTTPS tới domain CDN TikTok đã cho phép, kiểm tra redirect, content
   type, độ dài và ngân sách byte trong lúc stream. File `.part` không thành ready;
   chỉ đổi tên/checksum sau khi tải đủ. Các giới hạn 50 MB/file và 10 phút/video
   của collector vẫn áp dụng. Khi resume, refresh URI từ cùng video; nếu revision
   thay đổi thì dừng thay vì âm thầm ghi metadata mới vào bản cũ.

Wrapper này dùng một download worker như cấu hình Compose hiện tại. Không hỗ trợ
chạy nhiều download worker chung browser session; báo lỗi rõ nếu cấu hình khác.
Media pending/failed và nguyên tắc bàn giao từng bài vẫn theo [docs 23](23-streaming-handoff.md).

## Trạng thái và giao diện

`source-access.json` lưu provider, cửa sổ nguồn, số ID phát hiện, metadata đã đọc và
mã lỗi an toàn; không chứa header/cookie. Collector đưa bản tóm tắt vào task report,
kèm số media ready/failed/unavailable. API watch hiện có trả report này, không cần
migration mới hoặc sửa migration 001–006.

Dashboard phân biệt collector online với nguồn đã có dữ liệu; hiển thị thời điểm
lượt tiếp theo, cập nhật gần nhất, số video phát hiện/đã đọc và media. Các lỗi
rate limit, private, sai tác giả, quyền truy cập hoặc parse có thông báo cụ thể;
không đưa body lỗi hoặc signed URL vào giao diện.

## Lỗi AI phát hiện trong smoke thật

Sau khi sửa feed, AI trả 502 do model sinh node cha cùng node con. Adapter inference
chuẩn hóa tập path (bỏ trùng và tổ tiên đã có trong path con), giữ raw terminal nodes
trong processing_details. Policy hash đổi sang `coded-nodes-flat-schema-path-set-v4`;
prompt không đổi. Validator bên ngoài vẫn từ chối path sai/root/node lạ/trạng thái
mâu thuẫn và modality không có. Không ép nhãn hoặc thay lỗi thành classified.

Chuẩn hóa path không xác nhận ngữ nghĩa. Mẫu thật có nhiều nhánh khá rộng, chưa
được người duyệt xác nhận. STT vẫn chưa cấu hình nên bài dùng image/OCR/text;
không tạo transcript giả hoặc suy rằng đã hiểu toàn bộ audio video.

## Kiểm chứng ngày 15/12

- Hai lượt thu có giới hạn một bài, cùng một video nguồn. Lượt đầu thu metadata và
  thumbnail, video HTTP 403; sau sửa session tải, lượt thứ hai `completed`, accepted=1,
  quarantined=0, hai media ready. Video **25.926.257 byte**, thumbnail **67.648 byte**,
  checksum bytes local đều khớp. Lịch đăng ký vẫn 6 giờ/10 bài, không đổi cấu hình
  hoặc dồn nhiều lượt theo dõi.
- Run hoàn tất `auto-133a301161dc445ebd4a178b4fa4aedc`, source video
  `7719273080622763272`. Sau sửa path-set, reprocess riêng một bài có job
  `1a1834597a06a6de402bd5e2599ed40b5709b27e105cc6bfde150092f14631e2` completed,
  analysis classified và profile person/account có **một bài gốc**, không cộng hai
  lượt thu hoặc các job cũ. Lịch sử lỗi giữ nguyên.
- Test mock kiểm tra tác giả, timestamp thiếu, private/rate limit, URL CDN, session
  download/budget/cleanup, resume và restore hook. Test inference giữ nhãn lạ/sai
  trạng thái thành lỗi, chuẩn hóa ancestor/duplicate và giữ output gốc. Kết quả
  chạy cụ thể và artifact ở context.

Khả năng truy cập nguồn có thể đổi hoặc bị rate limit; thành công một bài không
chứng minh thu được mọi video/nền tảng hay chất lượng nhãn. Mở rộng phân trang và
đánh giá model là công việc riêng, không giải quyết bằng bỏ validator.
