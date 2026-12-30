# Dynamic KOL/KOC Content Intelligence

Đồ án **SE363**: phân loại từng bài/video KOL/KOC theo cây chủ đề và cập nhật profile theo thời gian qua Kafka/Spark. AI sản phẩm chỉ phân loại chủ đề; video dùng text, transcript STT ngoài và một thumbnail, không dùng chuỗi frame. Một bài gốc luôn là một đơn vị.

Tiến độ ngày 26/12/2026. PhoBERT 018 đã hoàn tất và đạt 66,90% dev micro-F1 trên nhãn AI. Lượt 016 vẫn cao nhất trong ba lượt 016–018 ở mức 67,38%. Đã nhận hai phiếu gán nhãn điền đủ và cần xác minh chúng được điền độc lập. [Góp ý giảng viên và minh chứng SE363](docs/49-se363-review-followup.md)

Để chuyển ngữ cảnh sang chat AI khác, sao chép toàn bộ [bản tổng quan độc lập cho AI](PROJECT_OVERVIEW_FOR_AI.md), gồm kiến trúc, trạng thái, giới hạn và các hướng đang thảo luận.

**Bình luận tạm ngưng từ 17/12 theo yêu cầu người dùng.** Hệ thống mặc định tập trung phân tích bài/video.
**Hướng training mới21/12: PhoBERT trên Colab, SVC làm baseline.** Đã sửa user
OAuth và sync. Repair-v2 đã hoàn tất/giải phóng T4; nhãn con chưa qua kiểm chất lượng,
010 đã sửa dataset replay và đang chuẩn bị train trên3312/142/141.
[Dataset mới giữ nguyên mẫu cũ](docs/48-frozen-dataset-continuation.md). Model chưa triển khai.
[Bản sửa và kiểm chứng](docs/47-phobert-repair.md).
[Cấu hình, kiểm chứng và theo dõi](docs/46-phobert-switch.md).
**Mốc tạm dừng00:16 ngày21/12 để tắt máy (lịch sử):** lượt010 đã lưu555 bài,
dataset mới nhất2634/142/141. [Tiến độ và cách chạy tiếp](docs/45-training-pause-handoff.md).
Thiết lập dataset, train PhoBERT thử nghiệm và train tiếp: [hướng dẫn training](docs/32-phobert-training.md).
Notebook GPU Colab và cách chạy/resume: [training trên Colab](docs/33-colab-training.md).
Điều phối training tự động qua API, chạy nền riêng với hệ thống:
[hướng dẫn](docs/35-automated-training.md).
Tự chọn creator, cào, gán nhãn và train theo vòng có giới hạn:
[quy trình phát triển model tự động](docs/36-autonomous-learning.md).
[Bộ điều phối chạy liên tục](docs/40-continuous-learning.md):
`scripts/continual-training.ps1 -Action run -Detached`, tự tích lũy dataset và
train theo lịch/ngân sách, không kết thúc sau một lượt chưa tăng điểm.
[Gán nhãn batch](docs/42-batched-annotation.md): tối đa10 bài/request,1800 bài/lượt,
1800 HTTP/ngày; giữ guard evidence riêng từng bài và chặn paid fallback.
[Cào nối tiếp](docs/44-deeper-creator-crawl.md): tối đa150 bài mới/creator mỗi lần
chọn; quay lại nguồn cũ, bỏ trùng và không dừng ở tổng150 bài.
[Nguồn đa nền tảng](docs/41-multiplatform-training-sources.md): lượt mới tự chọn
YouTube/TikTok/Facebook; Instagram đang chờ sau lỗi truy cập metadata.
Theo dõi tiến trình local: chạy `scripts/training-dashboard.ps1 -Open`, mở
[dashboard training](http://127.0.0.1:8767) ([hướng dẫn](docs/38-training-dashboard.md)).
Thí nghiệm cải thiện sau vòng train không tăng điểm:
[giữ encoder và refit head](docs/37-phobert-head-refit.md).
[Ứng viên từ/ký tự](docs/39-lexical-topic-model.md) đã tăng dev/test F1 trên bộ
nhãn AI hiện có; giữ riêng để đánh giá, chưa triển khai.
Đã train PhoBERT cho 16 nhóm lớn và fine-tune tiếp hai block cuối. Predictor cục bộ hiện dùng checkpoint Colab 016.
Đã có [model phân cấp thử nghiệm](docs/43-hierarchical-topic-training.md) cho16 nhóm
lớn và122 nhãn con đủ dữ liệu; giữ riêng để đánh giá, chưa triển khai.
Code, dữ liệu, lịch sử và credential bình luận được giữ để nâng cấp sau. Hai service bình luận thuộc
profile Compose `comments`; giao diện chỉ hiện bình luận khi `COMMENTS_ENABLED=1`.

**Mở rộng comment đã lưu:** [thu và phân tích comment qua API ngoài](docs/29-comment-intelligence.md)
trên trang `/comments`, tách khỏi profile bài. Cấu hình 17/12 lấy tối đa 100 bình luận/lượt và chuyển từ Claude sang Groq rồi Ollama khi hàng đợi bài rảnh. Groq đọc `GROQ_API_KEY` từ `.env.comments`. Bật bằng `COMMENTS_ENABLED=1`,
credential riêng `.env.comments`; mặc định tắt. Đây là phần người dùng bổ sung,
chưa được giảng viên duyệt; kết quả vẫn là proposal cần kiểm tra.

**Refactor 11/12/2026:** theo cấu trúc dự án Airflow mẫu, runtime mặc định chạy hoàn toàn trong Docker Compose, gồm **Airflow 3.1.8 + CeleryExecutor + Redis + worker/triggerer**. Không cần Python/Ollama trên host để vận hành stack. Agent đọc [AGENTS.md](AGENTS.md) và [context](docs/PROJECT_CONTEXT.md) trước khi làm việc.

## Khởi động

Yêu cầu Docker Desktop Linux containers và Compose V2. Từ repository root, chuẩn bị lần đầu:

```powershell
Copy-Item .env.example .env
Copy-Item .env.stt.example .env.stt
Copy-Item .env.comments.example .env.comments
docker compose up -d --build
```

Chỉ copy file mẫu nếu chưa có file local; giữ cấu hình/credential đang dùng. Lần đầu Docker tải image và model. Những lần sau:

```powershell
docker compose up -d
docker compose ps -a
```

Trên máy Windows có cấu hình PhoBERT cục bộ, chạy `.\scripts\start.ps1` để nạp PhoBERT và khởi động Docker Compose. Lệnh `docker compose up -d` chỉ khởi động các dịch vụ trong Docker.

| Giao diện | Địa chỉ |
| --- | --- |
| Dashboard V2 | http://localhost:8000 |
| Application API | http://localhost:8000/docs |
| AI service V2 | http://localhost:8002/docs |
| Airflow UI | http://localhost:8080 |
| Theo dõi streaming | http://localhost:8000/streaming |

Dashboard **Mạch Nội Dung** mở vào **Khám phá creator**. Hồ sơ đặt tỷ trọng
theo tháng cạnh các bài nguồn. **Bài cần xử lý** có rà soát, công việc đang chạy,
hàng đợi và kết quả. **Nguồn theo dõi** quản lý nguồn và các lượt thu.
Xem [bố cục và đặc tả giao diện V2](docs/v2-stitch-handoff.md).

Airflow dùng tài khoản `admin`; mật khẩu khởi tạo lấy từ `AIRFLOW_ADMIN_PASSWORD` trong `.env`, mặc định local là `airflow_local_dev`. Volume auth giữ mật khẩu sau lần đầu.

Có thể chọn **Ollama** hoặc **model đã train cho văn bản** khi theo dõi nguồn,
giả lập streaming và phân loại lại. Công cụ giả lập dùng để phát lại bài từ Drive
và được mở trực tiếp tại `http://localhost:8000/simulation`.
Máy dự án dùng PhoBERT 016 qua predictor
local. Cấu hình `V2_DEFAULT_CLASSIFIER` xác định lựa chọn ban đầu trên dashboard.
Xem [cách khởi động predictor và chính sách dự phòng](docs/30-trained-classifier.md).

Gán nhãn đề xuất cho dataset Drive bằng `scripts/annotate-drive.ps1`: dùng lại media/STT/OCR
của V2, ưu tiên Claude rồi chuyển local khi đạt cap/quota, có checkpoint và nhãn chờ duyệt.
Mặc định chỉ lập kế hoạch; xem [hướng dẫn gán nhãn dataset](docs/31-dataset-annotation.md).

`setup`, `models-v2`, `airflow-init` là container khởi tạo: **Exited (0)** sau khi hoàn tất là bình thường. Các container dài hạn còn lại phải chạy; dịch vụ có healthcheck phải healthy.

## Drive và model có sẵn

Chuẩn bị mount local bằng Python chuẩn, không cần dependency dự án:

```powershell
python scripts/prepare_docker.py --drive-config 'DUONG_DAN_CONFIG_DRIVE_DA_DANG_NHAP' --reuse-local-models
docker compose up -d --build
```

Bỏ `--reuse-local-models` nếu không có `.local/ollama-models/`. Script tạo cấu hình/token dùng riêng Docker dưới `.local/`, giữ file nguồn; tạo mapping URI Windows → mount Linux để đọc media cũ mà không sửa raw/provenance/checksum. Token Docker được refresh độc lập. Đăng nhập Drive lại ở crawler khi token hết hiệu lực rồi chạy lại bước chuẩn bị.

Trên Windows có thể dùng `./scripts/start.ps1 -Build -DriveConfig 'DUONG_DAN_CONFIG' -ReuseLocalModels`. Launcher host cũ nằm ở `scripts/local/`, chỉ dùng khi chủ động phát triển ngoài Docker. Dừng chúng trước khi dùng cùng cổng/model/state với Docker.

Groq STT cần key trong `.env.stt`. Key trống không gọi provider; lỗi extraction được ghi riêng và classifier có thể dùng nguồn còn lại theo policy. Job hoàn tất không đồng nghĩa đã có transcript.

Video có thể tự xóa sau thời hạn lưu với `MEDIA_ARCHIVE_ENABLED=1` và
`MEDIA_RETENTION_ACTION=delete`, kể cả phân loại thất bại; giữ metadata, thumbnail,
transcript/OCR và kết quả. Máy hiện tại dùng **3 ngày rồi xóa**, không chuyển sang C:.
Thu thập lại để lấy video khi cần; không bảo đảm nguồn còn tải được. Mẫu mặc định
tắt tác vụ, hạn 7 ngày, action `archive` là tùy chọn lưu kho. Xem
[chính sách lưu video](docs/25-media-retention.md).

Muốn giảm tải máy chính, có thể chạy Ollama trên máy đồng đội qua Tailscale:
`./scripts/start.ps1 -RemoteOllamaUrl 'http://IP_TAILSCALE_MAY_AI:11434' -Build`.
Xem [hướng dẫn hai máy](docs/20-remote-ai-tailscale.md) và
[gói cho máy đồng đội](scripts/tailscale/README.md). FastAPI/media/taxonomy vẫn ở máy
chính; chỉ model execution chuyển sang máy AI. Chưa có IP/kết nối thật thì chưa
khởi động chế độ remote hoặc coi đã offload thành công.

## Airflow và pipeline

**Theo dõi tự động:** chuẩn bị source crawler bằng
`python scripts/prepare_docker.py --crawler-root 'DUONG_DAN_TOOL'`, build Compose,
rồi dùng **Theo dõi creator** trên dashboard. Mặc định 6 giờ/10 bài; Airflow quản
lý lịch và theo dõi từng lượt qua hai DAG `kol_collection_schedule` và
`kol_collection_run`. Collector thực thi lượt đã giao và
đưa raw local vào cùng pipeline V2 và tìm tài khoản liên quan theo bằng chứng
profile. Xem [vận hành và giới hạn nguồn](docs/22-collection-automation.md).
Thiếu tool hoặc nền tảng không trả feed sẽ được báo trạng thái, không tự có bài.

Collector bàn giao từng bài từ checkpoint trong khi lượt cào vẫn chạy;
`outbox-v2` phát Kafka độc lập và AI xử lý bài trước khi collector tải bài sau.
Có giới hạn backlog/dung lượng trống, profile bucket và replay V2 có nhịp.
Xem [streaming V2](docs/23-streaming-handoff.md) để theo dõi, kiểm chứng và hiểu giới hạn.

```text
Crawler ngoài repo → Drive → nhập metadata
  → Kafka raw V2 → Spark → worker media/STT/OCR
  → Ollama text/vision → Kafka result V2 → Spark
  → PostgreSQL canonical → API/profile/dashboard
```

Scheduler gửi task qua Redis đến Celery worker. Streaming services chạy liên tục trong container; DAG điều phối lượt nhập/chờ kết quả hữu hạn, không xóa checkpoint.

- `kol_collection_schedule`: kiểm tra nguồn đến hạn mỗi phút, giữ chu kỳ từng creator.
- `kol_collection_run`: theo dõi lượt cào và chờ bài hoàn tất pipeline/profile.
- `kol_system_check`: kiểm tra API/database, AI readiness và Kafka, không gọi model/STT.
- `kol_v2_pipeline`: trigger với `source_run`, `limit`, `stt`, `ocr` để nhập Drive và chờ profile theo bài gốc.
- `kol_replay_pipeline`: chỉ dùng V1; cần bật profile `legacy` trước.

DAG mặc định pause khi tạo; bật hai DAG collection để lịch nguồn hoạt động.
Xem [lịch creator qua Airflow](docs/28-airflow-collection-scheduling.md),
[Airflow](docs/10-airflow.md) và [vận hành V2](docs/19-v2-pipeline.md).

## Cấu trúc

```text
base/                         Dockerfile ứng dụng, Airflow và init auth
config/                       cấu hình mount/media, không chứa secret
plugins/                      extension Airflow nếu cần
models/                       model Ollama, ngoài Git
logs/                         nơi export log local; log Airflow ở named volume
projects/kol_content_intelligence/src/kol/
                              package nghiệp vụ, SQL, taxonomy mirror và dashboard
dags/                         DAG Airflow 3
scripts/                      chuẩn bị/khởi động Docker và công cụ kiểm tra
scripts/local/                launcher Windows tùy chọn
data/                         raw, extraction, taxonomy và sample; giữ vị trí cũ
tests/                        kiểm thử ứng dụng
docker-compose.yaml           một stack mặc định V2 + Airflow Celery
pyproject.toml                 metadata/dependency package kol
```

PostgreSQL/Kafka, archive/checkpoint và Airflow giữ trong named volume. Project Compose vẫn là `kol-intelligence`; không xóa volume để chuyển cấu trúc. Model mặc định ở `models/ollama/`; `OLLAMA_MODELS_DIR` có thể trỏ kho cũ. Taxonomy runtime giữ ở `data/taxonomy-runtime/`.

## Dừng và xem log

```powershell
docker compose logs --tail 80 api worker-v2 ai-v2 spark-v2
docker compose logs --tail 80 airflow-scheduler airflow-worker airflow-dag-processor
docker compose stop
# Gỡ container/network khi cần, giữ dữ liệu:
docker compose down
```

## Phát triển và V1

```powershell
python -m pip install -e '.[dev,media,drive]'
python -m pytest -q
ruff check .
ruff format --check .
docker compose --profile legacy up -d ai worker spark
docker compose run --rm replay
```

Import vẫn là `kol`; editable install cũ cần cài lại sau khi chuyển `src/` vào `projects/`. V1 giữ topic/checkpoint/schema riêng; không đưa V2 vào `kol.replay`. `/legacy` giữ dashboard prototype cũ.

## Trạng thái và giới hạn

Dashboard mặc định có [hồ sơ creator xuyên phiên](docs/21-creator-profiles.md):
cùng `source + creator_id` được gom qua các lượt nhập, mỗi bài nguồn chỉ đếm một
lần. Chọn creator để xem hồ sơ; chuyển **Xem theo → Phiên dữ liệu** để kiểm tra
riêng một phiên và phân loại lại. Chưa tự gộp tài khoản khác nền tảng/cùng tên.

V2 có Drive/media, STT segmentation, OCR, Ollama text/vision/chunking, canonical PostgreSQL/profile, reprocess và DAG. Collector ở tool ngoài repo. Taxonomy `draft-0.2` chưa được duyệt và nhánh tự mở rộng đang thử nghiệm. Điểm F1 hiện có dựa trên nhãn AI. Đánh giá trên nhãn người, ablation và benchmark vẫn còn mở.

Xem [mục lục tài liệu](docs/README.md), [phạm vi](docs/01-project-proposal.md), [đánh giá](docs/06-evaluation-plan.md) và [taxonomy tự động](docs/18-automatic-taxonomy.md). Các mốc lịch sử phải đọc cùng context mới nhất.
