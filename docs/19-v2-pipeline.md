# V2: Drive → media → phân loại → profile và dashboard

Cập nhật 11/12/2026, triển khai theo yêu cầu người dùng hoàn thành các chức năng còn
thiếu. Luồng V2 có topic, worker, bảng PostgreSQL, checkpoint và API riêng. V1 vẫn
giữ nguyên giao thức; không đưa request V2 vào `kol.replay` hoặc worker `rules-v1`.

**15/12/2026:** thêm [bàn giao từng bài streaming](23-streaming-handoff.md),
`outbox-v2`, profile bucket cập nhật theo canonical, số liệu `/streaming` và
CLI replay V2 có nhịp. Bảng bucket hiện hành bổ sung API hồ sơ/lịch sử đang có.

**Refactor Docker 11/12/2026:** runtime mặc định dùng một `docker-compose.yaml`; API/AI/Ollama/worker chạy trong container. Airflow dùng CeleryExecutor, Redis, worker và triggerer. DAG ở `dags/`, Dockerfile ở `base/`, source ở `projects/kol_content_intelligence/src/kol/`. Các lệnh host bên dưới là lựa chọn phát triển. Xem [README](../README.md).

**Tùy chọn 12/12/2026:** có [Served AI qua Tailscale](20-remote-ai-tailscale.md),
chuyển riêng Ollama/model sang máy đồng đội; FastAPI AI/media/taxonomy vẫn local.
Đã kiểm tra cấu hình offline, chưa kiểm chứng kết nối hai máy thật.

## Các chức năng

**Bổ sung 14/12/2026:** [theo dõi creator tự động](22-collection-automation.md)
thêm đầu vào link tài khoản → collector local → cùng Kafka V2, không cần vòng
Drive. Dashboard mặc định hồ sơ person với các tài khoản đủ bằng chứng liên kết;
chế độ account/run và nhập Drive vẫn được giữ. Lượt TikTok thật đầu tiên chưa
thu được bài do lỗi đọc feed; không coi code/test là bằng chứng end-to-end thật.

| Chức năng | Vị trí |
| --- | --- |
| Nhập run crawler từ Drive, giữ raw/provenance, quarantine metadata thiếu | `kol.drive_import`, `kol.media_io` |
| Tải media theo ID Drive và SHA-256, kiểm tra root/budget/file local | `kol.media_io` |
| Tách audio, chia WAV mono 16 kHz từng 600 giây, cache từng đoạn, ghép transcript | `kol.audio`, `kol.stt` |
| OCR bằng vision model Ollama, cache theo checksum/model | `POST /v2/ocr` |
| Phân loại text + ảnh/thumbnail, image-only và nguồn thiếu | `kol.ollama_service` |
| Chia text/ảnh dài, gộp paths cấp bài gốc và bỏ tổ tiên dư thừa | `POST /v2/analyze-content`, `kol.content_inference` |
| Công việc bền vững, lease/heartbeat, trạng thái/lỗi và outbox | `kol.v2_store`, `kol.v2_worker` |
| Kafka raw/request/result/DLQ và hai query Spark riêng | `kol.v2_events`, `kol.v2_streaming` |
| Canonical PostgreSQL, profile theo cây/thời gian, lọc cha và bài nguồn | `kol.v2_store`, `kol.v2_api` |
| Dashboard V2, nhập Drive, tiến độ, lọc phiên bản và phân loại lại | `/`, `projects/kol_content_intelligence/src/kol/static/v2.html` |
| Tự phân loại lại khi digest model/prompt/cây đổi | `kol.v2_worker.reconcile` |
| Airflow nhập Drive → chờ hoàn tất profile | `dags/kol_v2_pipeline.py` |

Đây là chức năng được lập trình, không phải tuyên bố chất lượng AI hoặc nghiệm thu
toàn hệ thống. Không cần train/fine-tune để gọi model pretrained. Cây gốc vẫn draft;
cây tự mở rộng vẫn experimental, chưa có phê duyệt của giảng viên.

### Phân biệt hoàn tất xử lý và có nhãn — 12/12/2026

`completed` là trạng thái job; kết quả `needs_review` vẫn có thể hoàn tất nhưng không
có đường dẫn chủ đề. Trạng thái này không tự đổi khi chờ hoặc làm mới dashboard.
Từ 15/12/2026, prompt `ollama-topics-content-v4` thêm route/refine và citations
nguồn; proposal thiếu bằng chứng/chọn quá rộng chuyển review. Xem
[phân loại có bằng chứng](27-grounded-topic-classification.md).
Prompt dùng text và ảnh đã cung cấp, cho dừng ở node cha
khi chỉ rõ chủ đề rộng; trạng thái draft của cây không phải lý do để từ chối phân loại.
Schema sinh JSON được làm phẳng; validator vẫn bắt buộc paths hợp lệ, có nhãn khi
classified và paths rỗng khi từ chối. Không ép mọi bài phải có nhãn.

Worker lưu mã lỗi extraction và HTTP status an toàn trong `stages`: ví dụ
`stt_not_configured`, `provider_rate_limited`, `provider_timeout`, hoặc
`provider_failed`. Không lưu body lỗi provider/credential. Key STT rỗng vẫn không
gọi Groq; cần cấu hình `.env.stt` để có transcript thật. Kết quả cũ giữ nguyên lịch sử;
phân loại lại tạo job/version mới và chỉ kết quả hiện hành đóng góp profile.

## Phát triển local Windows (tùy chọn)

Tại main repository:

```powershell
.\.venv\Scripts\python.exe -m pip install -e '.[dev,drive,media]'
docker compose up -d postgres kafka
.\.venv\Scripts\python.exe -m kol.setup
```

Khởi động Ollama, tải cả model text và vision một lần:

```powershell
.\scripts\local\start-ollama.ps1
# Trong PowerShell khác, tại repository:
.\.venv\Scripts\python.exe -m kol.ollama_prepare
.\scripts\local\start-ai-service.ps1
```

API AI ở `127.0.0.1:8002`; script bật `OLLAMA_VISION_MODEL=qwen3-vl:2b-instruct`. Đặt
`-VisionModel ''` để chạy cấu hình text-only. Ảnh chỉ được dùng khi vision đã cấu hình
và model có trên Ollama; không coi OCR là thay thế ảnh. Máy CPU có thể xử lý chậm.

Trong PowerShell khác, mở API và worker V2:

```powershell
.\scripts\local\start-v2.ps1 `
  -DriveConfig 'D:\Data\Project\tool\crawl-data-for-se363\.auth\google-drive.json'
```

Script chạy migration, API `8000`, worker background ẩn, in PID và URL dashboard.
Drive config là file kết nối crawler đã được người dùng cấu hình; không copy key/token
vào chat hoặc source. Token phải còn hiệu lực; đăng nhập lại bằng `drive-login` của
crawler khi cần. API/worker chỉ đọc dữ liệu Drive, không upload/xóa/chia sẻ. Việc refresh
OAuth có thể cập nhật file token local như kết nối bình thường.

Mặc định local dùng hàng đợi PostgreSQL để không cần Spark cho từng lần phát triển.
Đây vẫn là cùng module xử lý và canonical sink V2. Dùng `-Transport kafka` khi đã khởi
động Spark V2: raw → Spark normalize → request → media worker → result → Spark sink.
Logs tại `.local/logs/v2-api.*.log`, `.local/logs/v2-worker.*.log`. Không tự khởi động
lại sau reboot. Không chạy hai worker với cấu hình filesystem/model không tương thích.

## Nhập Drive và đưa bài vào hàng đợi

Dashboard: bấm **Nhập nội dung** để mở hộp nhập, chọn lượt cào, phiên dữ liệu,
giới hạn số bài, bật/tắt STT và OCR rồi bấm
**Nhập và xử lý**. Import chỉ tải metadata; media worker materialize từng file khi xử lý.
Lượt nhập sau bỏ qua source/revision đã có trong cùng phiên, lấy các bài tiếp theo.
Raw, collection warnings, Drive metadata và audio track chưa được schema main nhận
được giữ trong provenance. `duration_seconds` đã được schema main hỗ trợ. Không sửa
metadata Facebook bị thiếu để ép qua validator; các bài đó vào quarantine.

CLI nhập riêng mà chưa gọi model:

```powershell
.\.venv\Scripts\python.exe -m kol.drive_import `
  --drive-config 'D:\Data\Project\tool\crawl-data-for-se363\.auth\google-drive.json' `
  --source-run tiktok-3-12-5-18 --run-id kol-v2 --limit 10 `
  --output data/raw/drive-import-example
```

Output phải mới. Có `--download-media --max-download-mb 100` để tải có giới hạn,
`--submit` để đưa vào pipeline, `--transport database|kafka`. Một bản ghi là một bài
gốc dù có nhiều video/ảnh; raw không bị biến thành nhiều bài. URI Drive được giữ ở
trạng thái pending cho đến khi bytes local được tải/kiểm tra thành công.

Đưa một JSONL V2 đã chuẩn bị vào pipeline:

```powershell
.\.venv\Scripts\python.exe -m kol.v2_events `
  --file data/normalized/drive-input-check-20261211-b5347a9d/multimodal.jsonl `
  --run-id kol-v2 --limit 3 --transport database
```

CLI mặc định bật STT/OCR; `--no-stt`, `--no-ocr` cho phép chủ động dùng cấu hình khác.
Không chạy cả kho để kiểm tra code. Import có giới hạn mặc định 10 bài, CLI submit
mặc định 10 bài. Các API STT có thể tiêu quota khi key đã cấu hình và STT được bật.

## STT, OCR và giới hạn media

- Groq dùng `.env.stt` hoặc `STT_ENV_FILE` riêng. Key trống không cho gọi provider.
  Media pipeline đọc lại cấu hình STT ở đầu mỗi job, không cần restart worker khi
  điền key. Direct API service vẫn đọc cấu hình khi khởi động. STT không chặn từng hàng Spark.
- `POST /v2/transcribe` thêm `extract_audio=true`; CLI `kol.stt` thêm `--extract-audio`.
  Direct-video API cũ vẫn giữ giới hạn 24.000.000 byte. Nhánh audio nhận video local
  lớn hơn rồi chia WAV, mỗi upload vẫn dưới ngưỡng. Mặc định nguồn tối đa 2 GB và
  2 giờ/video; vượt giới hạn bị báo lỗi, không cắt phần cuối. Không lấy keyframe.
- Cache đoạn audio gắn content/revision/media/hash/provider/model/language/policy;
  transcript tham chiếu **SHA video nguồn**, còn checksum audio/offset từng đoạn nằm
  trong provenance. Retry thủ công tận dụng đoạn thành công; timeout/quota provider
  không tự retry. Dry-run tách audio/kiểm tra file nhưng không upload.
- OCR đọc chữ trong ảnh/thumbnail bằng vision model, không gửi video bytes đến LLM.
  Cache có checksum ảnh, digest model và policy. Lỗi OCR/STT được ghi thành extraction
  failed; mặc định có thể phân loại bằng nguồn còn lại. `strict_media=true` làm job
  thất bại khi một bước media lỗi. Bài không có nguồn đủ dùng được abstain.
- Ảnh JPEG/PNG/WebP tối đa 8 MB và 32 triệu pixel; bản đưa vào model được chuẩn hóa
  EXIF/RGB/JPEG 90, tối đa 1024 px, giữ raw/hash nguồn. Mỗi inference tối đa 8 ảnh.
- Endpoint content chia text theo byte UTF-8, giữ nguồn field/media, tối đa 64 phần;
  gộp đường dẫn rồi loại duplicate/tổ tiên dư thừa. Không cắt âm thầm transcript. Kết
  quả cuối dùng input_version của toàn bài. Mâu thuẫn ngoài cây/có nhãn → needs_review.
  Chunking/union là policy hiện tại; không tự tuyên bố tương đương model đọc toàn bài.

## Canonical, phiên bản và phân loại lại

Migration `002_v2_pipeline.sql`, `003_v2_import_leases.sql` thêm bảng riêng. Migrator
ghi nhận version trong cùng transaction; không sửa/xóa migration V1 hoặc volume.

Job ID hash run/content/input/policy: retry cùng request giữ ID; reprocess có key riêng.
Chỉ job được `desired_job_id` chọn mới đóng góp vào profile. Job cũ hoàn tất muộn không
ghi đè revision/model/cây mới; mỗi content/node được hợp tập path và đếm một lần.
Lịch sử kết quả và snapshot cây được giữ. Khi job mới pending, profile báo pending
thay vì cộng kết quả cũ lẫn mới. Profile chia partition theo taxonomy và model; không
trộn các version khi người dùng chưa chọn. Tổng hợp hiện tính khi query PostgreSQL.

Worker có claim/lease/heartbeat, phục hồi job bị ngắt; outbox transaction giữ request/
result khi Kafka chưa gửi được. Giao hàng at-least-once, sink idempotent, không tuyên
bố exactly-once xuyên model/Drive/Kafka/DB. Khi lỗi model/provider, job có mã lỗi/DLQ;
phân loại lại bằng dashboard/API thay vì retry provider vô hạn.

Mỗi 60 giây worker phát hiện model digest/prompt policy hoặc version cây hiện hành
đổi và xếp batch tối đa 100 bài/phiên cần phân loại lại. Giữ lựa chọn STT/OCR của job
cũ; tái sử dụng extraction đã có. `V2_AUTO_REPROCESS=0` tắt tự động. Cần version mới
để chạy lại extractor; nút phân loại lại thông thường giữ artifact ready hiện có.

## API ứng dụng

Từ 14/12/2026 có thêm [hồ sơ creator xuyên phiên](21-creator-profiles.md), dùng
cặp source/creator_id và loại trùng bài nguồn trên toàn bộ phiên đã nhập. Dashboard
mặc định mở chế độ creator; chọn **Xem theo → Phiên dữ liệu** để dùng luồng run
bên dưới. Chức năng này không tự liên kết cùng người trên các nền tảng khác nhau.

Prefix `/v2/pipeline`:

| API | Chức năng |
| --- | --- |
| `GET /health`, `/capabilities` | Trạng thái API và cấu hình runtime |
| `GET /drive-runs`, `POST /import-drive`, `GET /imports/{id}` | Nhập Drive và theo dõi import |
| `POST /submit`, `GET /jobs`, `GET /jobs/{id}` | Enqueue và theo dõi xử lý |
| `GET /runs`, `/profile`, `/status` | Phiên dữ liệu, profile/thời gian/nhánh và hoàn tất |
| `GET /contents/{key}?run_id=...` | Nội dung nguồn và lịch sử phân tích |
| `GET /taxonomies`, `POST /reprocess` | Snapshot đã lưu và phân loại lại |

`/profile` hỗ trợ run_id, creator_id, since/until có timezone, taxonomy_version,
model_version, node_id. Lọc node cha bao gồm bài có đường dẫn con. Khi chọn phiên bản
cây/model, query lấy kết quả hoàn tất mới nhất mỗi content/version/model từ lịch sử;
không cộng các lần phân tích lại trùng nhau. Profile mặc định lấy trạng thái hiện hành.
Timeline theo ngày UTC+7; tỷ lệ node dùng số bài trong partition làm mẫu số và có thể
cộng vượt 100% khi đa nhãn. Dashboard root là
V2; prototype cũ vẫn tại `/legacy`. Các cổng mặc định chỉ bind loopback, chưa có auth
để xuất bản Internet; đây là vận hành local theo quyết định hiện hành.

**Giao diện cập nhật 14/12/2026:** thanh điều hướng dẫn tới tổng quan, cây, bài nguồn
và tiến độ. Bộ lọc creator/ngày/cây/model nằm trong hộp **Bộ lọc**; ngày kết thúc
không được tính vào khoảng lọc. **Phiên bản thống kê** chọn riêng một partition cho
biểu đồ diễn biến, trạng thái phân loại và cây; bảng bài nguồn vẫn theo bộ lọc hồ sơ.
Khi có nhiều partition, giao diện báo rõ phạm vi này, không cộng các version vào
biểu đồ. Biểu đồ trạng thái tách hoàn tất xử lý khỏi có nhãn chủ đề.

Cây mở/thu từng nhánh và tìm theo tên/ID. Bài nguồn có tìm kiếm cục bộ và phân trang
6 bài; bấm tiêu đề để mở metadata, nguồn và lịch sử ở bảng chi tiết. Tiến độ mặc định
hiện 5 lượt gần nhất, **Xem thêm** mở tối đa 100 lượt do API trả. **Phân loại lại**
mở hộp chọn giới hạn/STT/OCR và áp dụng cho cả phiên trong giới hạn đó, không chỉ
các dòng đang hiển thị. Trang tự cập nhật mỗi 15 giây khi tab hiện và không mở hộp
thao tác. Trạng thái kết nối trên thanh đầu chỉ kiểm tra API/database.

## Docker/Spark và Airflow

`docker-compose.yaml` mặc định gồm Ollama, model init, AI V2, worker V2, Spark V2 và Airflow Celery/Redis; mount
cùng `/app/data/raw` để URI nhất quán. Không nối container worker đến AI host với URI
filesystem khác nhau. Chuẩn bị `.env.stt` và `.local/drive-auth/google-drive.json`,
token tương ứng trước khi dùng Drive trong Docker; config container phải trỏ token
đến `/data/drive-auth/token.json`, không dùng đường dẫn Windows trong container.
Credential chỉ mount runtime, ngoài Docker build context và Git. Dùng `python scripts/prepare_docker.py --drive-config <config-da-dang-nhap>` để chuẩn bị; thêm `--reuse-local-models` nếu có `.local/ollama-models/`. Mapping URI host cũ áp dụng khi đọc file, vẫn kiểm tra root và checksum; không sửa dữ liệu đã lưu.

```powershell
docker compose up -d --build
```

Nếu host đang dùng cổng 8000/8002, dừng đúng process trước hoặc cấu hình cổng khác.
Model mặc định nằm ở `models/ollama/`; `OLLAMA_MODELS_DIR` cho phép tái sử dụng kho cũ.
Celery concurrency mặc định 1 và Spark driver 1 GB để bắt đầu trên máy hiện tại;
đo tài nguyên trước khi tăng tải. Không xóa checkpoint/volume để chuyển schema.

Topic: `content.v2.raw`, `ai.v2.requests`, `ai.v2.results`, `pipeline.v2.dlq`.
Checkpoint `/data/checkpoints/normalize-v2`, `/data/checkpoints/results-v2` độc lập V1.

DAG `kol_v2_pipeline` mặc định pause, schedule=None; khi trigger đặt source_run, limit,
stt, ocr. DAG enqueue import, chờ job theo bài gốc và báo failed rõ; workflow mới
không dùng số media để đếm hoàn tất. Có thể đặt lịch trên DAG khi chủ động muốn poll.

Tham chiếu giao thức: [Ollama vision](https://docs.ollama.com/capabilities/vision),
[thinking control](https://docs.ollama.com/capabilities/thinking),
[Qwen3-VL 2B](https://ollama.com/library/qwen3-vl:2b-instruct),
[Groq STT](https://console.groq.com/docs/speech-to-text).
