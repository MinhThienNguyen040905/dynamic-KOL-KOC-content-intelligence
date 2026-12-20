# Nguồn đa nền tảng cho vòng phát triển model

Ngày20/12/2026 người dùng yêu cầu cào cả TikTok và các nền tảng khác. Trước mốc
này, bộ điều phối chỉ tự tìm/cào YouTube; không đồng nghĩa crawler thiếu adapter
TikTok/Facebook/Instagram. Đã đọc docs và code tool ngoài, không sửa source,
credential hoặc cấu hình của tool đó.

## Bằng chứng truy cập thật

Probe metadata-only, tối đa1 bài/nền tảng, không gọi teacher:

| Nền tảng | Kết quả20/12 | Phạm vi |
| --- | --- | --- |
| TikTok | completed,1 bài mới | Profile công khai `@haluatsu`, yt-dlp |
| Facebook | completed,1 bài mới | Page công khai KhoaiLangThang, DOM Playwright |
| Instagram | partial,0 bài | BadResponseException khi lấy metadata |

Root `%LOCALAPPDATA%/kol-phobert/platform-probes/20261220/{platform}/` có
raw/manifest/checksum của từng probe. Media giữ pending/not_downloaded; không
coi là đã tải video. Probe không tự nhập training hoặc gán nhãn. TikTok browser
session có sẵn nhưng không dùng nó làm cookie yt-dlp; không xuất/chuyển credential.
Facebook không có session local tại mốc kiểm tra, probe đọc bài công khai.
Instagram chưa được xác nhận thu được dữ liệu; không kết luận chắc chắn nguyên
nhân là auth. Có thể cần session hợp lệ nếu nguồn tiếp tục giới hạn truy cập.

## Lựa chọn nguồn tự động

- `kol.source_pool` kiểm HTTPS/host/profile và evidence. TikTok lấy từ sources.txt
  tool ngoài, chỉ nhận account có bài quan sát thật trong lịch sử raw local.
- Mở rộng pool từ các link TikTok/Facebook/Instagram trực tiếp trong mô tả bài
  YouTube đã cào: giữ URL bài làm evidence, không dùng tên creator để gán nhãn.
  Đây là **public_reference_link**, không xác nhận hai account cùng một người
  hoặc mọi account đều là KOL/KOC. Có thể là link tham chiếu/sponsor; cần kiểm tra
  chất lượng nguồn sau này. Không theo link rút gọn hoặc truy cập ngoài allowlist.
- Registry bổ sung `config/autotrain-social-creators.json` giữ profile/crosslink
  đã quan sát. Profile Instagram Khoai được [kênh YouTube](https://www.youtube.com/channel/UCZE88kYvCKUKjM-G0uc8Duw)
  liên kết công khai. Chủ đề registry chỉ là hint tìm nguồn, không là training label.
- Chọn phủ nền tảng trước rồi phủ nhóm thiếu mẫu; tối đa6 creator/lượt như cũ.
  Không ép đủ số bài từng nền tảng khi truy cập thất bại. Chuẩn hóa key profile
  xã hội để tránh lặp do www/case/dấu slash; giữ case channel ID YouTube.
- Instagram probe lỗi có cooldown24 giờ, loại ứng viên Instagram khỏi lần chọn
  trong khoảng đó. Chưa có cơ chế auto-login hoặc vượt yêu cầu truy cập.

Pool thực tế ban đầu sau bổ sung:14 TikTok,6 Facebook,0 Instagram khả dụng tại
mốc preflight (Instagram đang cooldown). Số này thay đổi theo raw mới. Preflight
chọn được1 TikTok+1 Facebook+4 YouTube, không trùng nguồn đã dùng. Đây là kiểm lựa
chọn, chưa phải cả6 nguồn đã cào thành công trong một campaign đa nền tảng.

## Tích hợp và giữ trạng thái cũ

Campaign lexical **mới** mặc định yêu cầu youtube/tiktok/facebook/instagram.
Có thể truyền `--platforms ...`. Identity ghi danh sách và SHA registry. Campaign
cũ không có field platforms vẫn giữ YouTube khi resume; không thay danh sách
nguồn/request đang chạy. Colab campaign mặc định cũ vẫn YouTube.

Supervisor đang chạy `kol-continuous-20261220-001` là campaign YouTube đã đóng
identity trước thay đổi, hiện tiếp tục gán nhãn. Campaign mới do supervisor tạo
sau đó tự nhận policy đa nền tảng; không cần restart supervisor hoặc reset quota.
API budget200/ngày giữ nguyên. Khoảng nghỉ cố định đã được bỏ hoàn toàn trong
cập nhật sau đó; xem [docs40](40-continuous-learning.md).

Crawler dùng adapter chung cho profile tương ứng; Facebook có giới hạn cuộn5,
stale2,delay2 giây. `source-results.json` ghi nền tảng, số record và trạng thái
completed/partial_or_blocked. Adapter trả lỗi thì các nguồn khác vẫn được xử lý;
timeout/cancel hoặc lỗi hệ thống vẫn có thể yêu cầu kiểm tra. Thiếu timestamp/ID
không bịa bổ sung. Pipeline quarantine/teacher text-only/dedup/locked split giữ nguyên.

Dashboard có bảng nguồn nền tảng, counts của vòng đang xem, trạng thái nguồn và
probe riêng; cột creator thêm platform và URL profile cho các host cho phép.
Không cộng bài probe vào campaign, không trả cookie/session hoặc raw payload.

Kiểm chứng:383 main tests passed/56 skipped; test source pool/evidence/URL giả,
platform diversity, legacy identity và counts/probe tách biệt đạt. Ruff/JS syntax,
HTTP/API và UI render bảng4 nền tảng kiểm bằng DOM stub đạt. Thành công probe một
bài không bảo đảm crawl đủ feed, nhãn tốt hoặc chất lượng model tăng.
