# Dynamic KOL/KOC Content Intelligence

Đồ án môn **SE363 — Phát triển ứng dụng trên nền tảng dữ liệu lớn**: phân loại nội dung KOL/KOC theo cây chủ đề và cập nhật hồ sơ chủ đề theo thời gian.

**Dành cho chat mới/AI agent:** đọc [AGENTS.md](AGENTS.md) và [ngữ cảnh, tiến độ hiện tại](docs/PROJECT_CONTEXT.md) trước. Bản bàn giao cập nhật 30/11/2026 có phân biệt main V1/V2 với tool crawler bên ngoài và ghi kết quả thử API gán nhãn; các chức năng của tool chưa tự được tích hợp vào runtime main.

**Phạm vi mới ngày 25/11/2026:** theo chỉ đạo riêng của giảng viên mà nhóm xác nhận, AI chỉ phân loại chủ đề dạng cây. Chưa có cây chính thức; xem [bản thảo taxonomy](docs/11-topic-taxonomy.md). ABSA, sentiment và trích xuất thương hiệu như tác vụ riêng đã được bỏ khỏi kế hoạch.

**Đầu vào mục tiêu cập nhật 29/11/2026:** video YouTube/TikTok và bài Facebook/Instagram có chữ, ảnh hoặc video. Video dùng transcript từ model speech-to-text bên ngoài và một thumbnail/ảnh bìa; bài viết dùng text cùng ảnh đính kèm và transcript/thumbnail của từng video. Phân loại cả bài/video gốc vào cây chủ đề, không đếm từng media thành bài riêng. Xem [thiết kế đa phương thức](docs/15-multimodal-system.md).

**Trạng thái chức năng 11/12/2026:** V1 giữ bộ khung `rules-v1`. V2 đã có Drive import,
worker media/STT/OCR, Ollama text/vision và chunking cấp bài, Kafka/Spark/PostgreSQL,
profile/dashboard, tự mở rộng cây/phân loại lại và Airflow. Collector nguồn vẫn nằm
ở tool riêng. Xem [vận hành V2](docs/19-v2-pipeline.md) và context để biết cấu hình,
giới hạn và kết quả đã chạy; chưa coi chức năng đã có là chất lượng AI đã đạt.

Runtime streaming/dashboard V1 còn nhãn phẳng và brand/opinion; test V1 được giữ để kiểm tra tương thích. Test V2 kiểm tra hợp đồng đa phương thức và cây, chưa đo chất lượng model. `/v2/capabilities` liệt kê phần thực sự đã triển khai.

## Chạy nhanh

**Pipeline V2 (11/12/2026):** đã bổ sung nhập Drive, audio segmentation/STT, OCR,
Ollama vision, chunking cấp bài, PostgreSQL canonical, Kafka/Spark V2, profile/dashboard,
phân loại lại và DAG V2. Xem [vận hành toàn bộ V2](docs/19-v2-pipeline.md).
Dashboard mới ở `/`, prototype V1 ở `/legacy`. Chức năng có giới hạn tài nguyên và
cần cấu hình provider; không đồng nghĩa chất lượng AI đã đạt nghiệm thu.

**Taxonomy tự mở rộng (11/12/2026):** script AI service bật cơ chế tự thêm nhánh sau
ít nhất 3 bài collected từ 2 creator, kiểm tra cấu trúc/bằng chứng và lượt AI review.
Các request tiếp theo dùng cây mới, có snapshot/history/rollback; chưa backfill hoặc
nối profile V2. Đây là phạm vi người dùng bổ sung, chưa được giảng viên xác nhận.
Xem [vận hành taxonomy tự động](docs/18-automatic-taxonomy.md).

**STT Groq Whisper (11/12/2026):** có `/v2/transcribe` trên service AI cổng 8002 và
CLI để upload video local, cache và ghép transcript vào request V2. Điền key trong
`.env.stt`; xem [hướng dẫn STT](docs/17-speech-to-text.md). Chưa gọi Groq thật hoặc
nối media worker vào Kafka; giới hạn video trực tiếp 24 MB, chưa tách/chia audio.

**Served AI qua Ollama (10/12/2026):** đã bổ sung service V2 độc lập và client HTTP,
cấu hình `llama3.2:3b` chạy local cho text/transcript/OCR. Xem
[thiết lập Ollama](docs/16-ollama-served-ai.md). Cổng 8002 dành cho inference V2;
Kafka/dashboard bên dưới vẫn là V1. Chưa hỗ trợ ảnh hoặc sink/profile streaming V2.

Yêu cầu Docker Desktop chạy Linux containers. Từ thư mục gốc:

```powershell
Copy-Item .env.example .env
docker compose up -d --build
docker compose run --rm replay
```

Mở <http://localhost:8000>, chọn run `demo` và nạp danh sách sau khi pipeline xử lý xong. API docs tại <http://localhost:8000/docs>. Lần đầu cần tải image và Spark Kafka connector.

Xem [hướng dẫn phát triển](docs/09-development.md) để chạy kiểm tra, xem log, thay cấu hình và hiểu các giới hạn của bộ khung.

Airflow UI: <http://localhost:8080>, user `admin`, mật khẩu local mặc định `airflow_local_dev`. DAG `kol_replay_pipeline` mặc định pause; unpause để scheduler thực thi các lượt chạy, rồi pause lại sau khi demo hoàn tất. Xem [hướng dẫn Airflow](docs/10-airflow.md) về trigger, lịch và run ID.

## Phạm vi khởi đầu

- Xây và xác nhận cây chủ đề, độ sâu và chính sách một/nhiều nhánh mỗi nội dung.
- Pilot bài đăng/video trên các nền tảng mục tiêu theo quyền truy cập khả thi; khảo sát text, transcript, thumbnail và ảnh đính kèm cùng độ phủ nhãn.
- Phân loại nội dung vào đường dẫn hợp lệ và cập nhật profile theo node/thời gian; xem lại được bài nguồn.
- Bình luận và engagement không phải đầu vào bắt buộc của AI; ưu tiên dữ liệu nội dung.
- Xây pipeline near-real-time bằng Kafka, Spark Structured Streaming và AI service.
- Đánh giá chất lượng AI, độ trễ, thông lượng và tính đúng khi xử lý dữ liệu trùng hoặc đến muộn.

Các con số trên là **mốc lập kế hoạch**, chưa phải kết quả hay yêu cầu bắt buộc của môn học. Chi tiết được ghi trong bộ tài liệu dưới đây.

## Tài liệu

| Tài liệu | Nội dung |
| --- | --- |
| [Mục lục tài liệu](docs/README.md) | Cách đọc và tài liệu nguồn |
| [Đề cương và phạm vi](docs/01-project-proposal.md) | Bài toán, mục tiêu, phạm vi và quyết định còn mở |
| [Yêu cầu](docs/02-requirements.md) | Chức năng, yêu cầu hệ thống và điều kiện nghiệm thu |
| [Kiến trúc](docs/03-architecture.md) | Thành phần, luồng sự kiện và khả năng mở rộng |
| [Kế hoạch dữ liệu](docs/04-data-plan.md) | Thu thập, schema, gán nhãn và chia tập |
| [Thiết kế AI](docs/05-ai-design.md) | Tác vụ, baseline, bằng chứng và phiên bản mô hình |
| [Kế hoạch đánh giá](docs/06-evaluation-plan.md) | Thực nghiệm AI và hệ thống |
| [Lộ trình](docs/07-roadmap.md) | Mốc triển khai và sản phẩm bàn giao |
| [Quyết định và rủi ro](docs/08-decisions-and-risks.md) | Lựa chọn hiện tại, giả định và cách kiểm chứng |
| [Thiết lập và phát triển](docs/09-development.md) | Chạy local, kiểm tra và trạng thái triển khai |
| [Điều phối Airflow](docs/10-airflow.md) | Thành phần Airflow, DAG replay và cách vận hành |
| [Bản thảo taxonomy](docs/11-topic-taxonomy.md) | Cây minh họa và các quy tắc nhãn cần chốt |
| [Cây chủ đề mở rộng v0.2](docs/14-topic-taxonomy-v0.2.md) | 16 lĩnh vực, 279 node, tối đa 4 tầng; bản thiết kế chờ xác nhận |
| [Hệ thống đa phương thức](docs/15-multimodal-system.md) | Phạm vi đầu vào mới, STT/OCR/ảnh, hợp đồng V2 và cách chạy thử |

## Thử chuẩn bị đầu vào V2

Không cần API key/model hoặc Docker:

```powershell
./.venv/Scripts/python.exe -m kol.multimodal --file data/samples/multimodal-v2.jsonl --output data/normalized/multimodal-demo-v2.jsonl
```

Lệnh xuất 6 input từ fixture tổng hợp; output phải là file mới. Không chạy inference hoặc publish Kafka. Xem API `/v2/prepare`, `/v2/validate-analysis`, `/v2/taxonomy` trên service API/AI sau khi cập nhật image.

## Nguyên tắc triển khai

Đã bổ sung công cụ lấy mẫu nội dung thật `python -m kol.pilot` và thu 206 video từ ba kênh YouTube ngày 29/11/2026. Xem [hướng dẫn pilot](docs/12-youtube-pilot.md) và [kết quả khảo sát](docs/13-pilot-findings.md). Cần `YOUTUBE_API_KEY`; taxonomy chưa được duyệt. Công cụ chỉ lưu mẫu để khảo sát, chưa tự đưa vào pipeline.

Ưu tiên một luồng end-to-end hoạt động được trước khi mở rộng tính năng. Mọi kết luận trên dashboard cần gắn với dữ liệu nguồn, khoảng thời gian và phiên bản phân tích. Dữ liệu replay và dữ liệu thu thập trực tiếp phải được phân biệt rõ trong demo và báo cáo.
