# Thiết lập và vận hành

**Refactor 11/12/2026:** runtime mặc định chạy hoàn toàn bằng `docker-compose.yaml`, Airflow 3 CeleryExecutor + Redis/worker/triggerer. Source ở `projects/kol_content_intelligence/src/kol/`, DAG ở `dags/`, Dockerfile ở `base/`. Xem [README](../README.md) cho lệnh hiện hành. Hướng dẫn/kết quả V1 lịch sử bên dưới cần bật profile `legacy`; launcher host nằm ở `scripts/local/`.

**Pipeline V2 — 11/12/2026:** dùng [hướng dẫn V2](19-v2-pipeline.md) cho service
vision, Drive import, worker, PostgreSQL, Spark V2 và dashboard mới. Script
`scripts/local/start-v2.ps1` chạy API/worker local tùy chọn; `docker-compose.yaml` là stack Docker mặc định.
Hướng dẫn prototype V1 bên dưới vẫn áp dụng riêng V1. Dashboard cũ ở `/legacy`.

**STT Groq (11/12/2026):** cấu hình `.env.stt`, restart service AI 8002, dùng
`/v2/transcribe` hoặc `python -m kol.stt`; xem [hướng dẫn](17-speech-to-text.md).
Không cần bật Kafka/PostgreSQL cho bước STT độc lập.

**Service AI Ollama độc lập (10/12/2026):** xem [hướng dẫn](16-ollama-served-ai.md).
Chạy bằng `scripts/local/start-ollama.ps1` và `scripts/local/start-ai-service.ps1`, API V2 cổng 8002,
không cần bật stack dưới đây. Worker/AI V1 cổng 8001 vẫn dùng `rules-v1`.

> **Phạm vi mới:** tài liệu mục tiêu đã chuyển sang phân loại chủ đề dạng cây theo chỉ đạo giảng viên. Runtime và các kết quả kiểm chứng bên dưới vẫn thuộc prototype `rules-v1` trước thay đổi; các trường brand/opinion/sentiment không còn là mục tiêu phát triển. Chưa có classifier phân cấp được triển khai hoặc đánh giá.

> **Cập nhật 29/11/2026:** đầu vào mục tiêu đa phương thức trên YouTube/TikTok/Facebook/Instagram; video dùng STT + thumbnail, post dùng text và ảnh/media đính kèm. Code V2 đã có preparation/validation độc lập V1; chưa có provider STT/OCR, encoder/fusion hoặc V2 streaming sink. Xem [thiết kế và giới hạn](15-multimodal-system.md).

## Trạng thái hiện tại

Đã có bộ khung Python, Docker Compose và luồng tích hợp dùng dữ liệu tổng hợp:

`Replay → Kafka → Spark → AI request → Worker → AI service → Result → Spark → PostgreSQL → API/dashboard`

Airflow đã được bổ sung để điều phối các lượt replay và kiểm tra hoàn tất. Xem [hướng dẫn Airflow](10-airflow.md); UI tại <http://localhost:8080>. Khi chạy toàn bộ stack gồm Airflow, đề xuất dành ít nhất 8 GB RAM cho Docker và điều chỉnh theo số liệu thực tế.

AI `rules-v1` là luật cố định để kiểm tra tích hợp cũ. Bước tiếp theo là chốt taxonomy, xây tập nhãn nội dung và chuyển schema/inference/profile/UI/test sang phân loại chủ đề phân cấp.

## Yêu cầu môi trường

- Docker Desktop chạy Linux containers và Docker Compose.
- Đề xuất cấp ít nhất 6 GB RAM cho Docker để thử toàn bộ stack; điều chỉnh theo số liệu thực tế.
- Internet cho lần build đầu và tải Spark Kafka connector từ Maven.
- Python 3.10–3.12 nếu chạy kiểm tra hoặc script ngoài container; container dùng Python 3.11.

## Chạy trên PowerShell

Từ thư mục gốc repository:

```powershell
Copy-Item .env.example .env
docker compose up -d --build
docker compose ps -a
docker compose logs -f spark worker
```

`setup` chạy migration và tạo topic, sau đó thoát với mã 0 là bình thường. Spark lần đầu cần tải connector; chờ log hai streaming query hoạt động trước khi kiểm tra demo. Có thể gửi replay trước: Kafka sẽ giữ sự kiện cho Spark đọc.

```powershell
docker compose run --rm replay
```

- Dashboard: <http://localhost:8000> — chọn run `demo`, bấm **Nạp danh sách** sau khi replay.
- API docs: <http://localhost:8000/docs>.
- AI docs: <http://localhost:8001/docs>.
- Kafka từ máy host: `localhost:9092`; từ container: `kafka:29092`.

Mẫu demo là dữ liệu tổng hợp ngày 25/11/2026, giữ timestamp nguồn; để trống bộ lọc thời gian khi xem lần đầu. Chạy lại cùng run ID dùng cùng định danh để kiểm tra không đếm trùng. Dùng run ID mới để tách lần thực nghiệm:

```powershell
docker compose run --rm replay python -m kol.replay --run-id experiment-01 --interval 0.5
```

## Kiểm tra code

```powershell
py -3.10 -m venv .venv
./.venv/Scripts/python.exe -m pip install -e '.[dev]'
./.venv/Scripts/ruff.exe check .
./.venv/Scripts/ruff.exe format --check .
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/python.exe scripts/smoke.py
```

`smoke.py` cần stack đang chạy; tạo run riêng, kiểm tra hoàn tất 4 phân tích, gửi lặp, dẫn chứng và mức tăng lượt xem giữa hai snapshot. Test unit/contract không cần Docker hoặc API key. CI hiện kiểm tra lint, format, unit/contract và cấu hình Compose; chưa chạy smoke toàn stack.

Kiểm tra SQL trên PostgreSQL local (mỗi test dùng run riêng và dọn dữ liệu test khi kết thúc):

```powershell
$env:RUN_DB_TESTS = '1'
./.venv/Scripts/python.exe -m pytest -q
Remove-Item Env:RUN_DB_TESTS
```

## Cấu trúc code

| Đường dẫn | Vai trò |
| --- | --- |
| `projects/kol_content_intelligence/src/kol/models.py` | Schema, timestamp, định danh nguồn và xác thực bằng chứng |
| `projects/kol_content_intelligence/src/kol/multimodal.py` | Hợp đồng V2, chuẩn bị text/ảnh, hash input version và kiểm tra analysis khớp input |
| `projects/kol_content_intelligence/src/kol/taxonomy.py`, `projects/kol_content_intelligence/src/kol/taxonomies/` | Load cây draft đóng gói, kiểm tra node/cha/con/path |
| `projects/kol_content_intelligence/src/kol/contracts_api.py` | `/v2/prepare`, `/v2/validate-analysis`, `/v2/taxonomy`, `/v2/capabilities` |
| `projects/kol_content_intelligence/src/kol/collector_adapters.py` | Chuyển metadata YouTube thật sang content/media reference V2 |
| `projects/kol_content_intelligence/src/kol/replay.py` | Phát JSONL vào các raw topic |
| `projects/kol_content_intelligence/src/kol/pilot.py` | Lấy mẫu title/description YouTube cho khảo sát taxonomy, chưa publish Kafka |
| `projects/kol_content_intelligence/src/kol/streaming.py` | Hai query Spark, archive, chuyển yêu cầu AI và sink database |
| `projects/kol_content_intelligence/src/kol/worker.py` | Gọi inference, retry và DLQ trước khi commit offset |
| `projects/kol_content_intelligence/src/kol/ai.py` | FastAPI và baseline luật |
| `projects/kol_content_intelligence/src/kol/db.py`, `projects/kol_content_intelligence/src/kol/sql/` | Kết nối, migration và lưu dữ liệu idempotent |
| `projects/kol_content_intelligence/src/kol/api.py`, `projects/kol_content_intelligence/src/kol/profiles.py` | Truy vấn profile hiện hành và snapshot |
| `projects/kol_content_intelligence/src/kol/static/` | Dashboard tích hợp API |
| `data/samples/` | Mẫu tổng hợp được commit |
| `tests/`, `scripts/smoke.py` | Kiểm tra hợp đồng và tích hợp |

## Dữ liệu và tính đúng

### Kiểm tra hợp đồng đa phương thức V2

```powershell
./.venv/Scripts/python.exe -m kol.multimodal --file data/samples/multimodal-v2.jsonl --output data/normalized/multimodal-demo-v2.jsonl
./.venv/Scripts/python.exe -m pytest -q tests/test_multimodal.py tests/test_pilot.py
```

Output phải là file mới; 6 mẫu đều là fixture tổng hợp, không phải kết quả model. CLI giữ text nguyên vẹn, xuất reference ảnh ready, không download/chunk/embedding hoặc gọi STT/OCR. HTTP endpoints V2 nằm trên cả API và AI service, có thể thử qua `/docs`; không cần DB cho các endpoint này. Rebuild image nếu service đang chạy bản cũ.

`kol.replay` và DAG chỉ nhận schema V1. Không publish `multimodal-v2.jsonl` hoặc sidecar V2 vào pipeline cũ. Các file fixture/metadata được dùng để kiểm tra hợp đồng, không phải minh chứng classifier đã phân loại đúng.

- Named volumes giữ PostgreSQL, Kafka, archive/checkpoint và cache Maven sau khi dừng container.
- Raw Kafka records được archive Parquet theo batch; sự kiện lỗi schema đi DLQ.
- PostgreSQL lưu lịch sử sự kiện và khóa canonical của phiên bản mới nhất. API chỉ tổng hợp phân tích gắn với phiên bản canonical và model đang cấu hình.
- Profile hiện được tổng hợp khi truy vấn, chưa phải aggregate materialized hay stateful window trong Spark. Dữ liệu muộn được giữ trong database, không bị watermark loại; triển khai watermark/window và đo hiệu năng sẽ là bước tiếp theo.
- Đây là cấu hình local hai Spark thread, một Kafka broker; chưa có xác thực ứng dụng, TLS, HA hoặc benchmark quy mô lớn. Các cổng chỉ bind localhost.
- `DATABASE_URL` dùng cho process host phải khớp credential Compose khi thay `.env`. URL-encode ký tự đặc biệt trong mật khẩu khi dùng URI.
- Worker/replay và các Python process khác không tự nạp `.env`; Compose đọc file để nội suy. Khi chạy worker/replay trên host, thiết lập biến môi trường rõ ràng. Riêng `kol.pilot` có đọc `YOUTUBE_API_KEY` từ `.env` nếu chưa có biến môi trường process.

## Dừng và xem lỗi

```powershell
docker compose logs --tail 100 spark worker api setup
docker compose stop
```

`docker compose down` gỡ container/network và giữ volumes. Không thêm tùy chọn xóa volume nếu còn cần dữ liệu/checkpoint. Nếu đổi schema streaming, dùng checkpoint version mới và lên kế hoạch replay; không xóa checkpoint như cách sửa lỗi mặc định.

## Bước tiếp theo

Công cụ lấy mẫu đã thu 206 video qua API thật ngày 29/11/2026; xem [pilot YouTube](12-youtube-pilot.md) và [kết quả khảo sát](13-pilot-findings.md). Chạy `python scripts/audit_pilot.py data/raw/youtube-pilot-01` để đối soát dữ liệu đã lưu. Chưa có nhãn được phân xử hoặc taxonomy được xác nhận.

1. Chốt taxonomy và chính sách nhãn với giảng viên; chọn nguồn nội dung bao phủ cây.
2. Gán nhãn nội dung pilot, khóa taxonomy/version và tách train/dev/test.
3. Chuyển hợp đồng `/analyze`, profile, dashboard và test sang đường dẫn chủ đề; thay baseline và version model.
4. Bổ sung metrics, window/watermark, backfill/reconciliation và kiểm thử lỗi.
5. Kiểm chứng media/audio, tích hợp STT/OCR và text/image encoder/fusion; nối V2 sink/profile, đánh giá chất lượng và benchmark theo `15-multimodal-system.md`.

## Kiểm chứng local ngày 25/11/2026

- Build image thành công; Kafka, PostgreSQL, API và AI healthcheck đạt; setup chạy lặp được và thoát mã 0.
- 11 test contract/database đạt khi bật `RUN_DB_TESTS=1`.
- `scripts/smoke.py` đạt trên stack thật: 6 sự kiện, 4 kết quả AI, gửi lặp không tăng đếm, 4 dẫn chứng và delta lượt xem bằng 60.
- Lint, format, cú pháp JavaScript và cấu hình Compose đạt.
- Chưa kiểm tra trực quan dashboard vì browser access host không khả dụng trong phiên làm việc. Chưa benchmark, đo chất lượng AI hoặc thử collector thật.

Tham khảo connector: [Spark 3.5.7 Kafka integration](https://spark.apache.org/docs/3.5.7/structured-streaming-kafka-integration.html), [Kafka Docker 3.9](https://kafka.apache.org/39/getting-started/docker/).
