# Khảo sát YouTube để xây taxonomy

Chuẩn bị ngày **29/11/2026**. Đã chạy API thật và thu **206 video từ ba kênh** vào `data/raw/youtube-pilot-01/`. Xem [kết quả kiểm tra và khảo sát ranh giới](13-pilot-findings.md). Chưa có nhãn được xác nhận hoặc taxonomy được duyệt.

## Nguồn pilot đã chọn

Chọn ba kênh để khảo sát nhiều miền và trường hợp giao giữa chủ đề. Đây là lựa chọn lấy mẫu có chủ đích, không phải đánh giá chất lượng hay quan hệ hợp tác với các kênh.

| Kênh và nguồn xác minh | Channel ID | Mục đích khảo sát dự kiến |
| --- | --- | --- |
| [Vật Vờ Studio](https://www.youtube.com/channel/UCEeXA5Tu7n9X5_zkOgGsyww) | `UCEeXA5Tu7n9X5_zkOgGsyww` | Thiết bị, phần mềm và nội dung công nghệ |
| [Call Me Duy](https://www.youtube.com/channel/UC6yS-UcEfIyVbrgGJMMt2kw) | `UC6yS-UcEfIyVbrgGJMMt2kw` | Chăm sóc da, làm đẹp và nội dung lifestyle khó xếp vào cây ban đầu |
| [Khoai Lang Thang](https://www.youtube.com/channel/UCZE88kYvCKUKjM-G0uc8Duw) | `UCZE88kYvCKUKjM-G0uc8Duw` | Ranh giới du lịch, ẩm thực và văn hóa địa phương |

Danh tính và liên kết kênh được đối chiếu qua trang YouTube công khai. Các miền trong bảng là giả thuyết chọn nguồn; không gán nhãn video theo tên kênh. Chọn tối đa 70 mục uploads/kênh, tối đa 210 mục trước khi loại video không truy cập được. Lượt 01 thu 70/66/70 video và giữ cả 206 để khảo sát. Nếu quá ít mẫu hoặc thiếu nhánh, bổ sung nguồn; không kết luận đủ dữ liệu huấn luyện.

Một kênh mỗi miền gây tương quan mạnh giữa creator và nhãn. Mẫu này chỉ dùng khám phá cây; dataset huấn luyện/đánh giá sau này phải bổ sung nhiều creator mỗi miền và kiểm tra rò rỉ nội dung.

## Chạy thu thập

Yêu cầu Python và dependency project đã được cài theo `09-development.md`. Bật **YouTube Data API v3** trong Google Cloud project và thiết lập API key trên máy cá nhân. Không gửi key vào chat hoặc commit. Collector đọc `YOUTUBE_API_KEY` từ biến môi trường process trước; nếu biến chưa tồn tại, đọc dòng này trong `.env` ở thư mục chạy lệnh. Chỉ key này được đọc, các cấu hình khác không được tự nạp vào process.

Cách đơn giản: mở `.env` tại gốc repository và điền key sau dấu `=` trên một dòng, không thêm chú thích cuối dòng:

```dotenv
YOUTUBE_API_KEY=YOUR_API_KEY
```

Sau khi lưu, chạy lệnh `python -m kol.pilot` bên dưới từ thư mục gốc, bỏ qua phần nhập key PowerShell. `.env` đã được gitignore. Không dùng nguyên giá trị minh họa `YOUR_API_KEY`.

Trong PowerShell, có thể nhập key mà không ghi vào lịch sử lệnh:

```powershell
$pilotKey = Read-Host 'YouTube API key' -AsSecureString
$env:YOUTUBE_API_KEY = [System.Net.NetworkCredential]::new('', $pilotKey).Password
Remove-Variable pilotKey

./.venv/Scripts/python.exe -m kol.pilot `
  --channel UCEeXA5Tu7n9X5_zkOgGsyww `
  --channel UC6yS-UcEfIyVbrgGJMMt2kw `
  --channel UCZE88kYvCKUKjM-G0uc8Duw `
  --limit-per-channel 70 `
  --output data/raw/youtube-pilot-01

Remove-Item Env:YOUTUBE_API_KEY
```

Lượt chạy khác phải dùng thư mục mới. Có thể thay `--channel` bằng `@handle`. Collector đi qua `channels → uploads playlist → playlistItems → videos`, có phân trang và retry tối đa ba lần cho lỗi mạng/429/5xx. HTTP 403 dừng ngay, cần kiểm tra API/key/quota ở Google Cloud. Log lỗi không in URL chứa key hoặc response body.

Đây là tác vụ lấy mẫu hữu hạn; chưa có checkpoint để tiếp tục giữa chừng. Khi lỗi API trước bước ghi, không xuất bộ dữ liệu một phần. Chạy lại sẽ gọi API lại từ đầu. Không có bước publish Kafka hoặc kích hoạt DAG tự động.

## File đầu ra

- `content.jsonl`: event `source=youtube`, `mode=live`, giữ thời gian xuất bản và thời điểm quan sát; chỉ có title/description/URL, không thu bình luận hoặc engagement. Dùng channel ID làm creator ID ở pilot, chưa ánh xạ creator đa nền tảng.
- `manifest.json`: checksum nội dung, cấu hình lấy mẫu, thời điểm thu thập, số mẫu mỗi kênh, khoảng thời gian xuất bản, mô tả thiếu và video không lấy được.
- `annotations.jsonl`: nội dung cùng ID nguồn, `status=unlabeled`, `taxonomy_version=null`, `topic_paths=[]`, người gán nhãn và ghi chú. Không có nhãn tự động suy từ tên kênh.

**Từ cập nhật code đa phương thức 29/11/2026**, các lượt `kol.pilot` mới còn xuất `multimodal.jsonl` V2: một content/video với reference video và thumbnail được chọn từ snippet nếu có. Manifest ghi checksum/count riêng; `scripts/audit_pilot.py` kiểm tra cả sidecar khi có. Asset ở trạng thái pending, chưa tải ảnh/audio và chưa gọi STT/OCR. Pilot lần 01 đã thu trước cập nhật này không được sửa hoặc tự thêm sidecar; số liệu báo cáo cũ vẫn là metadata-only. Chi tiết ở [thiết kế V2](15-multimodal-system.md).

Thư mục `data/raw/` đã được gitignore. Giữ bản gốc và manifest; khi gán nhãn, làm trên bản sao của annotations. Thống kê trùng ở đây dựa vào event ID; chưa phát hiện cross-post, video cắt lại hoặc trùng nội dung ngữ nghĩa. Chưa thu file media/transcript; trường hợp title/description không đủ cần ghi rõ.

`content.jsonl` tương thích reader replay hiện tại. Muốn kiểm tra pipeline prototype local (không phải classifier cây), chạy khi stack đã sẵn sàng:

```powershell
./.venv/Scripts/python.exe -m kol.replay `
  --file data/raw/youtube-pilot-01/content.jsonl --run-id youtube-pilot-01
```

Replay đổi mode sang `replay`, giữ timestamp nguồn và định danh nội dung. File lấy trên host không tự có trong image Docker; lệnh trên chạy producer host với Kafka ở localhost.

Chỉ `content.jsonl` V1 dùng được với replay/DAG cũ. Sidecar `multimodal.jsonl` phải dùng `python -m kol.multimodal --file ... --output ...` hoặc `/v2/prepare`; V2 chưa được nối Kafka/sink/model.

## Quy trình khảo sát và gán thử

1. Kiểm tra manifest, số mẫu thiếu/không truy cập được và xem khoảng thời gian thu được.
2. Đọc 10–15 nội dung mỗi kênh, ghi chủ đề thực tế, trường hợp giao nhánh, ngoài cây và thiếu thông tin. Không mặc định video thuộc miền dự kiến của kênh.
3. Dùng đề xuất cây/chính sách trong `11-topic-taxonomy.md` để thảo luận; chưa điền `taxonomy_version` như một phiên bản đã duyệt.
4. Soạn định nghĩa và ví dụ thực tế cho mỗi nhãn ứng viên, kèm ID nguồn. Gán thử độc lập một phần nếu có hai người; ghi bất đồng và phân xử.
5. Báo số mẫu mỗi node/tầng, số ngoài cây/thiếu thông tin/đa chủ đề; đề xuất gộp hoặc thêm nhánh. Chưa báo F1 từ mẫu khảo sát.
6. Trình giảng viên xác nhận cây và chính sách. Sau đó mới khóa version, tạo dataset và chuyển hợp đồng AI/runtime.

Đầu ra để trình: cây dự thảo, bảng định nghĩa nhãn kèm ví dụ/phản ví dụ thật, thống kê độ phủ và danh sách quyết định còn mở. Lượt 01 đã thu và audit metadata, đọc lướt 206 tiêu đề và khảo sát 36 ca ranh giới. Các bước gán độc lập, phân xử và xác nhận giảng viên chưa hoàn thành.

## Tài liệu API

- [Channels.list](https://developers.google.com/youtube/data/reference/rest/v3/channels/list): tra channel và uploads playlist.
- [PlaylistItems.list](https://developers.google.com/youtube/data/reference/rest/v3/playlistItems/list): đọc các trang mục uploads.
- [Videos.list](https://developers.google.com/youtube/data/reference/rest/v3/videos/list): lấy snippet của video còn truy cập được.
