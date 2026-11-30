# Kế hoạch dữ liệu

## Đơn vị dữ liệu và nhãn

Theo phạm vi giảng viên giới hạn, tập nhãn phục vụ **phân loại chủ đề dạng cây**. Theo cập nhật nhóm ngày 29/11/2026, đơn vị là một bài/video gốc trên YouTube/TikTok/Facebook/Instagram; nhiều ảnh/video trong một bài không tạo thêm đơn vị nhãn. Bình luận và engagement không phải điều kiện bắt buộc.

Video dùng text nguồn, transcript từ STT bên ngoài và một thumbnail; post dùng text cùng ảnh đính kèm và transcript/thumbnail của từng video. Không lấy frame/keyframe. Hợp đồng, trạng thái thiếu, provenance và cách chuẩn bị nằm ở [thiết kế đa phương thức](15-multimodal-system.md).

Giảng viên chưa cung cấp taxonomy. Phải chốt cây, độ sâu, đơn nhãn/đa nhãn và quy tắc nhãn ở node cha trước khi gán nhãn quy mô lớn; xem [taxonomy](11-topic-taxonomy.md).

## Pilot

Đã chạy [công cụ lấy mẫu YouTube](12-youtube-pilot.md) ngày 29/11/2026: thu 206 video, có content JSONL, manifest và mẫu khảo sát nhãn. [Báo cáo lần 01](13-pilot-findings.md) ghi audit metadata và 36 ca ranh giới. Nguồn cuối cùng, độ phủ cây và nhãn chuẩn vẫn cần xác nhận.

1. Thu thập nội dung từ nguồn có quyền truy cập, khảo sát độ phủ chủ đề và dữ liệu thiếu.
2. Lấy khoảng 200 nội dung để xây/điều chỉnh định nghĩa nhãn và ví dụ ranh giới.
3. Thử gán nhãn độc lập một phần, phân xử bất đồng, xác định các nhánh quá hẹp hoặc chồng lấn.
4. Xác nhận taxonomy với giảng viên rồi đóng băng phiên bản cho thực nghiệm.
5. Chốt quy mô tập train/dev/test theo số lớp, phân bố và tài nguyên.

Mốc 200 là khảo sát, chưa chứng minh đủ dữ liệu để train. Không mặc định giữ phạm vi chỉ một lĩnh vực nếu taxonomy cần phân biệt nhiều nhóm cấp cao.

## Trường dữ liệu mục tiêu

| Nhóm | Trường chính |
| --- | --- |
| Creator/account | ID KOL, nền tảng, ID tài khoản nguồn và liên kết ánh xạ đã xác nhận |
| Content | ID nguồn, loại nội dung, tiêu đề/caption/text/mô tả, URL, thời gian và input version |
| Media theo loại bài | Media ID, thứ tự, image/video, attachment/thumbnail, parent video, source/storage URI, checksum và availability |
| Extraction | Media ID, transcript/OCR, provider/model version, checksum nguồn, ngôn ngữ, trạng thái và lý do lỗi/thiếu |
| Topic label | Content ID/version, taxonomy version, đường dẫn node ID, annotator, trạng thái và kết quả phân xử |
| Analysis | Input/model/taxonomy version, đường dẫn dự đoán, trạng thái, thời gian xử lý |
| Engagement tùy chọn | Snapshot theo nền tảng và thời điểm quan sát; tách khỏi nhãn AI |

Giữ text nguồn và text chuẩn hóa riêng; đoạn transcript/OCR phải gắn đúng media. Metadata API không đồng nghĩa có file video/audio/transcript; xác minh nguồn media riêng. Schema V2 đã có trong code và fixture, nhưng streaming/database V1 vẫn dành cho prototype cũ. Sidecar V2 của collector YouTube mới chỉ chứa reference, không phải media đã tải.

## Quy tắc gán nhãn

- Phân loại nội dung thực sự có trong input; không gán theo danh tiếng, lịch sử hoặc tên KOL.
- Dùng node ID ổn định; lưu toàn bộ đường dẫn và taxonomy version.
- Không tự tạo nhãn mới trong lúc gán nhãn; đánh dấu đề nghị bổ sung để rà soát.
- Tách thiếu thông tin, ngoài taxonomy và đang chờ phân xử.
- Nội dung nhiều chủ đề hoặc chỉ đủ bằng chứng ở node cha phải theo chính sách được chốt; chưa tự ép về một lá.
- Khi dùng nhãn lá, nhãn tổ tiên được suy ra từ cây; không gán thủ công thành các nhãn độc lập mâu thuẫn.
- Với transcript/OCR, lưu nguồn và nhận diện dữ liệu trích xuất lỗi hoặc thiếu.

## Chất lượng và chia tập

- Thống kê số mẫu mỗi node/tầng, độ dài text, ngôn ngữ, media và tỷ lệ chưa gán được.
- Có một phần được hai người gán độc lập; báo agreement ở từng tầng và đường dẫn, kèm phân xử. Ghi rõ nếu thiếu nhân sự.
- Chia theo content gốc và thời gian; bài đăng lại/cắt từ cùng video phải ở cùng một split.
- Nếu đa nền tảng, rà soát cross-post để tránh cùng nội dung ở train và test.
- Ảnh, transcript, thumbnail và video của cùng bài phải ở cùng split. Nhóm cả bản cắt lại/tổng hợp trước chia tập; không chia media thành mẫu độc lập.
- Giữ danh sách modality khả dụng và nguồn được annotator xem. Phân biệt ground truth theo nội dung đầy đủ với nhãn chỉ suy được từ metadata, tránh đánh giá model thiếu input bằng một đáp án không thể quan sát.
- Tạo creator holdout riêng nếu cần đánh giá sang KOL chưa thấy; không coi temporal split tự chứng minh điều này.
- Không lựa chọn taxonomy hoặc tinh chỉnh model theo lỗi của test cuối. Nếu taxonomy đổi, version dataset và đánh giá lại theo phiên bản mới.
- Không ép đủ mọi lớp vào mọi split bằng cách phá quy tắc chống rò rỉ; ghi rõ lớp không có support.

## Replay và lưu trữ

Lưu raw JSONL/Parquet và manifest có nguồn, thời gian, bộ lọc, số mẫu, version, checksum. Giữ timestamp gốc; replay có run ID và mode riêng. Nội dung sửa tạo input version mới, tránh cộng cả kết quả cũ lẫn mới vào profile.

Collector dùng biến môi trường cho secret, lưu tiến độ phân trang và lỗi/quota. Chỉ thu dữ liệu cần cho tác vụ. Dữ liệu/comment tồn tại từ prototype cũ không tự trở thành dataset gán nhãn cho phạm vi mới.

## Nguồn kỹ thuật

- [YouTube Data API reference](https://developers.google.com/youtube/data/reference/rest).
- [Videos: list](https://developers.google.com/youtube/data/reference/rest/v3/videos/list).

Khả năng truy cập nền tảng, quota và media được xác minh khi triển khai collector.
