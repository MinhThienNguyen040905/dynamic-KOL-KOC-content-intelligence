# Kiến trúc hệ thống đề xuất

**Cập nhật triển khai 11/12/2026:** đã bổ sung luồng V2 riêng: nhập Drive → raw topic
V2 → Spark → job/request → worker media/STT/OCR → Ollama text/vision → result topic
V2 → Spark canonical PostgreSQL → profile/dashboard. Local có thể dùng DB queue
với cùng worker/sink. Có auto reprocess và DAG V2. Xem [vận hành V2](19-v2-pipeline.md);
các sơ đồ/mốc "chưa có" cũ bên dưới cần đọc theo ngày ghi nhận.

**Cập nhật 11/12/2026:** thêm bước STT HTTP/CLI độc lập qua Groq trước inference,
trả request V2 có transcript và provenance; xem [STT](17-speech-to-text.md).
Đây chưa phải media queue/worker Kafka trong sơ đồ mục tiêu bên dưới.

**Cập nhật 10/12/2026:** Served AI có thêm service độc lập `kol.ollama_service` cổng
8002: client HTTP → `/v2/analyze` → Ollama → validator → response V2. Cấu hình local
dùng `llama3.2:3b` cho text; chưa xử lý ảnh và chưa nối Kafka/sink/profile V2.
Xem [hướng dẫn Ollama](16-ollama-served-ai.md). Luồng runtime V1 bên dưới được giữ nguyên.

> Phạm vi AI mới: chỉ phân loại chủ đề theo cây. Giữ hạ tầng và Served AI; kết quả mục tiêu là đường dẫn node/taxonomy version và profile chủ đề. Prototype hiện còn logic bình luận/sentiment của hướng cũ, chưa được chuyển đổi. Comment và engagement không phải dữ liệu bắt buộc cho classifier. Xem [thiết kế mới](05-ai-design.md).

> Bộ khung local đã hiện thực luồng V1 Kafka/Spark → AI service → database/API và collector pilot metadata YouTube riêng. Profile V1 tổng hợp lúc truy vấn; stateful window/watermark và model nghiên cứu chưa triển khai. V2 đã có schema/preparation/validation API, chưa nối streaming sink. Xem [trạng thái](09-development.md).

## Kiến trúc mục tiêu cập nhật 29/11/2026

[Thiết kế đa phương thức](15-multimodal-system.md) là căn cứ đầu vào hiện hành: YouTube/TikTok video; Facebook/Instagram post nhiều ảnh/video. Một bài gốc là một đơn vị. Video dùng transcript từ STT ngoài và thumbnail, không dùng chuỗi frame. Ảnh bài viết dùng đặc trưng ảnh và có thể OCR. Text encoder/image encoder/fusion phục vụ cùng classifier cây.

Luồng mục tiêu: collector → Kafka/Spark → lưu raw/media → worker STT/OCR riêng → ghép artifact theo revision → chuẩn bị text/ảnh với modality mask → classifier → kiểm tra cây/version → canonical DB → profile. Các worker media không chặn từng dòng Spark. Lỗi vận hành, trạng thái artifact và trạng thái phân loại được lưu riêng.

`ContentRecord` V2 chưa phải envelope Kafka: khi tích hợp phải bổ sung run/mode/ingestion time và chọn version/topic/checkpoint phù hợp. V1 hiện vẫn sử dụng hợp đồng bên dưới. Tài liệu 15 có sơ đồ đầy đủ và bảng phần đã/chưa triển khai.

## Tổng quan

```mermaid
flowchart LR
    AF[Airflow: lịch / retry / kiểm tra hoàn tất] -.-> R
    AF -.-> C
    Y[Nguồn có adapter đã kiểm chứng] --> C[Collector]
    R[Replay dữ liệu đã lưu] --> K[Kafka: raw events]
    C --> K
    K --> S[Spark: chuẩn hóa và loại trùng]
    S --> O[Raw/normalized storage]
    S --> Q[Kafka: inference requests]
    Q --> W[Inference worker]
    W --> A[AI service]
    A --> W
    W --> E[Kafka: enriched events]
    W --> D[Retry / DLQ]
    E --> P[Spark: cập nhật profile]
    P --> DB[(PostgreSQL)]
    DB --> API[Application API]
    API --> UI[Dashboard]
```

**Lựa chọn hiện tại:** Served AI với hàng đợi inference. Spark tạo yêu cầu; worker gọi AI service và phát kết quả. Luồng này tránh giữ một lời gọi model chậm trong từng hàng xử lý Spark. Bộ khung local đã nối được luồng này bằng baseline luật; chưa có benchmark để khẳng định hiệu năng ở quy mô lớn.

## Trách nhiệm thành phần

| Thành phần | Trách nhiệm |
| --- | --- |
| Collector | Poll dữ liệu, phân trang, lưu tiến độ, backoff khi lỗi/quota, xuất sự kiện có version |
| Kafka | Đệm tải, giữ sự kiện để replay và tách tốc độ thu thập khỏi tốc độ inference |
| Spark chuẩn hóa | Kiểm tra schema, chuẩn hóa, loại trùng, lưu dữ liệu, tạo yêu cầu AI |
| Media worker mục tiêu | Audio → STT, ảnh → OCR, lưu URI/checksum/provenance và trạng thái; chưa triển khai provider |
| Inference worker/service | Text/image encoder và fusion theo thiết kế V2; timeout/retry và output có version; worker đang chạy vẫn dùng rules-v1 |
| Spark profile | Tổng hợp theo KOL/thời gian, cập nhật kết quả và kiểm soát trùng |
| PostgreSQL | V1 còn tuple AI/snapshot; mục tiêu V2 lưu content/media/artifact và đường dẫn cây canonical |
| Storage | Giữ raw/normalized data và dữ liệu thực nghiệm; bắt đầu bằng file Parquet/JSONL |
| API/dashboard | Truy vấn profile, thay đổi theo thời gian, trạng thái xử lý và dẫn chứng |

FastAPI, PostgreSQL và Docker Compose đã có trong bộ khung. Airflow điều phối replay qua DAG kiểm tra service, xác thực đầu vào, publish, chờ pipeline và tổng kết; collector, backfill và đánh giá model sẽ được nối vào workflow sau. Xem [hướng dẫn Airflow](10-airflow.md).

## Hợp đồng sự kiện

Mỗi event có `schema_version`, `event_id`, `event_type`, `source`, `source_id`, `creator_id`, `event_time`, `observed_at`, `ingested_at`, `run_id`, `mode` và `payload`.

- `event_time`: thời gian nội dung/sự kiện ở nguồn; snapshot tương tác dùng thời gian quan sát.
- `observed_at`: thời điểm collector quan sát; `ingested_at`: thời điểm nhận vào pipeline.
- `mode`: `live` hoặc `replay`; `run_id` tách các lần thực nghiệm.
- `event_id`: định danh ổn định cho cùng sự kiện hoặc cùng phiên bản nguồn khi retry; không tạo UUID mới cho mỗi lần gửi lại.
- Output AI thêm `input_version`, `model_version`, `taxonomy_version`, `processed_at` và `status`.

Topic đề xuất: `content.raw`, `comments.raw`, `engagement.raw`, `ai.requests`, `ai.results`, `pipeline.dlq`. Tách topic thêm chỉ khi thực nghiệm cho thấy cần thiết.

## Tính đúng và phục hồi

1. Không giả định exactly-once xuyên Kafka, service và database. Thiết kế theo hướng at-least-once với idempotent sink.
2. Unique key theo nguồn/nội dung/phiên bản; kết quả AI theo đầu vào và phiên bản model. Retry dùng cùng khóa.
3. Lưu kết quả canonical trước khi cập nhật aggregate. Khi phân tích lại hoặc sửa bình luận, thay thế đóng góp cũ hoặc tính lại cửa sổ liên quan; không cộng dồn mọi phiên bản.
4. Dùng checkpoint riêng cho từng query; checkpoint không nằm trong thư mục tạm bị xóa khi restart.
5. Đề xuất thử cửa sổ 1 giờ, 1 ngày và profile 7 ngày. Chốt watermark sau khi đo phân bố độ trễ; kiểm tra cách timestamp output AI ảnh hưởng đến sự kiện đến muộn.
6. Lưu raw events độc lập với aggregate. Sự kiện quá muộn được ghi nhận để reconciliation/backfill; không tuyên bố watermark đảm bảo thu nhận mọi sự kiện.
7. Retry có giới hạn, backoff và DLQ có mã lỗi. Không retry vô hạn lỗi schema hoặc input không hợp lệ.

## Snapshot tương tác

Lưu `video_id`, `observed_at`, `view_count`, `like_count`, `comment_count` nếu có. Mức tăng là chênh lệch giữa hai snapshot, kèm độ dài khoảng đo. Giá trị thiếu không đổi thành 0; chênh lệch âm được giữ và đánh dấu để xem xét điều chỉnh từ nguồn.

## Khả năng mở rộng

- Tăng partition và worker theo số liệu tải; theo dõi lệch tải nếu một KOL có lượng comment vượt trội.
- Tách tài nguyên Spark và inference; batch inference và cache theo nội dung/phiên bản.
- Dữ liệu media đi qua storage URI; không đưa file video lớn trực tiếp vào Kafka.
- Khi tăng tải, đo bottleneck ở collector/quota, Kafka, Spark, model và database. Chỉ khẳng định khả năng mở rộng trong phạm vi cấu hình đã đo.
