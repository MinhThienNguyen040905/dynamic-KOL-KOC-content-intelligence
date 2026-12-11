# Đề cương và phạm vi

**Bổ sung 11/12/2026 theo yêu cầu người dùng:** AI có thể tự thêm và kích hoạt nhánh
thử nghiệm theo policy evidence/review/version, không duyệt thủ công từng nhánh.
Xem [taxonomy tự động](18-automatic-taxonomy.md). Phạm vi này chưa được giảng viên
xác nhận; cây gốc vẫn draft. Chưa có backfill/profile streaming V2.

## Phạm vi được giảng viên giới hạn

Cập nhật ngày **25/11/2026**, theo thông tin nhóm cung cấp: **AI chỉ phân loại nội dung theo chủ đề dạng cây phân cấp**. Chỉ đạo riêng cho đề tài này thay thế hướng AI rộng hơn đã đề xuất từ tài liệu môn học chung.

Giảng viên chưa cung cấp cây chính thức. Nhóm đã có [thiết kế v0.2](14-topic-taxonomy-v0.2.md), đa nhãn và dừng tại node cha là chính sách đề xuất, chưa được xác nhận. Ngày **29/11/2026**, nhóm thống nhất đầu vào đa nền tảng/đa phương thức theo [thiết kế hệ thống](15-multimodal-system.md); phạm vi AI sản phẩm vẫn chỉ là phân loại chủ đề.

## Bài toán

Nội dung KOL/KOC thay đổi theo thời gian. Hệ thống thu thập nội dung mới, phân loại vào cây chủ đề và cập nhật hồ sơ phân bố chủ đề của KOL/KOC. Mỗi kết quả gắn với bài đăng nguồn và phiên bản taxonomy/model để kiểm tra và tái lập.

## Câu hỏi sản phẩm

1. Bài đăng/video thuộc chủ đề nào, từ nhóm tổng quát đến nhóm chi tiết?
2. KOL/KOC tập trung vào những nhánh chủ đề nào trong một khoảng thời gian?
3. Phân bố chủ đề thay đổi thế nào giữa các khoảng thời gian?
4. Những nội dung nào tạo nên số liệu của từng nhánh?

## Input và output mục tiêu

- **Đơn vị phân loại:** một bài đăng hoặc video gốc; bài có nhiều ảnh/video vẫn là một đơn vị.
- **Nguồn mục tiêu:** YouTube/TikTok cho video; Facebook/Instagram cho bài có text, ảnh/video hoặc carousel. Triển khai nguồn theo khả năng truy cập thực tế.
- **Input video:** title/description/caption, transcript từ STT bên ngoài và một thumbnail/ảnh bìa đại diện; không lấy chuỗi frame/keyframe.
- **Input bài viết:** text/caption và các ảnh đính kèm; mỗi video đính kèm bổ sung transcript và thumbnail. OCR hỗ trợ đọc chữ trong ảnh, không thay đặc trưng hình ảnh.
- **Dữ liệu thiếu:** mỗi media/extraction có trạng thái riêng; model dùng nguồn khả dụng, không bắt mọi nội dung có đủ text/audio/ảnh. ID KOL chỉ để liên kết, không suy nhãn.
- **Output mỗi nội dung:** đường dẫn chủ đề hợp lệ, trạng thái phân loại, phiên bản taxonomy/model và liên kết nguồn.
- **Output cấp KOL:** số lượng/tỷ lệ nội dung theo nút của cây và theo thời gian.

Ví dụ minh họa: “Review camera và pin điện thoại” → `Công nghệ → Thiết bị cá nhân → Điện thoại`. Đây chưa phải taxonomy được duyệt hoặc kết quả model.

## Phạm vi triển khai

| Giai đoạn | Phạm vi |
| --- | --- |
| Chốt taxonomy và dữ liệu | Đề xuất cây, định nghĩa từng nhãn, xác nhận với giảng viên; khảo sát khoảng 200 nội dung |
| MVP tích hợp đầu tiên | Một nguồn có cả dữ liệu nguồn/media khả thi, text/transcript/thumbnail, classifier phân cấp, profile cây và streaming/dashboard |
| Hoàn thiện phạm vi nhóm | Adapter bốn nền tảng theo quyền truy cập, bài nhiều ảnh/video, fusion text/ảnh và xử lý thiếu modality; cùng tác vụ chủ đề |

Mốc 200 nội dung và 2–3 kênh pilot là đề xuất khảo sát, không phải cỡ mẫu đủ cho huấn luyện/đánh giá hoặc yêu cầu của môn. Chọn dữ liệu bao phủ các nhánh thay vì mặc định chỉ chọn một lĩnh vực rất hẹp.

## Ngoài phạm vi AI hiện tại

Không triển khai ABSA, sentiment, trích xuất thương hiệu/sản phẩm như đầu ra riêng, phân tích uy tín, recommendation hoặc chatbot. Bình luận không phải đầu vào bắt buộc để phân loại bài đăng; engagement chỉ là metadata tùy chọn, không phải nhãn chủ đề. Việc phân loại riêng chủ đề bình luận chưa nằm trong kế hoạch.

## Giá trị kỹ thuật và đánh giá

- Xây dựng taxonomy và dữ liệu gán nhãn nhất quán theo cây.
- So sánh phân loại nhãn phẳng với phương án khai thác quan hệ cha–con, nếu dữ liệu cho phép.
- Đánh giá từng tầng, đường dẫn hoàn chỉnh, lỗi nhầm nhánh và khả năng từ chối khi thiếu thông tin.
- Duy trì kết quả/profile đúng khi input, model hoặc taxonomy được cập nhật.
- Đánh giá độ trễ, thông lượng và khả năng mở rộng pipeline Big Data.

## Trạng thái triển khai

Hạ tầng Kafka/Spark/PostgreSQL/Airflow đã có. Code `rules-v1` và dashboard hiện còn các trường brand/opinion/sentiment của prototype cũ; chúng không còn đại diện cho yêu cầu mục tiêu. Cần chuyển hợp đồng AI, profile, dashboard và test sang taxonomy đã chốt trước khi coi MVP đáp ứng phạm vi mới.

Code V2 đã có schema bài/media/extraction, hàm chuẩn bị đầu vào, validator kết quả theo cây và fixture đa nền tảng. Collector YouTube mới xuất thêm sidecar thumbnail reference. STT/OCR/encoder/fusion, V2 streaming sink và dashboard chủ đề vẫn chưa triển khai; đây chưa phải MVP đa phương thức hoàn tất.
