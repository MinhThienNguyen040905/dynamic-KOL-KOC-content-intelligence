# Ngữ cảnh và tiến độ dự án cho phiên làm việc mới

**Cập nhật: 11/12/2026, giờ Việt Nam.** Đây là bản bàn giao tổng hợp cho chat mới/AI agent. Đọc cùng [AGENTS.md](../AGENTS.md); đối chiếu code/artifact hiện tại vì snapshot này có thể cũ sau các thay đổi tiếp theo.

### Kiểm tra dữ liệu Google Drive và batch V2 thật — 11/12/2026

- Người dùng đã đăng nhập lại bằng `drive-login` sau lỗi OAuth `invalid_grant`.
  Đã xác nhận kết nối hiện hoạt động bằng credential local của crawler, không in token
  hoặc thay quyền chia sẻ. Thư mục `SE363 Crawler` có 7 run, khớp danh sách cache local.
- Cache chứa 1.835 bản ghi / 1.820 bài duy nhất: 1.785 TikTok từ 17 creator và 35
  Facebook; có 15 bản ghi lặp cùng source revision. Facebook đều thiếu creator/ngày đăng,
  chưa hợp lệ với schema main. Đây là số bài nguồn, không phải số media hay nhãn chuẩn.
- Kiểm tra metadata Drive của 7 `content.jsonl`: tất cả khớp checksum trong index upload;
  6 khớp cache, riêng run Facebook cancelled `13-47-1-12` khác cache. Không ghi đè/merge
  run lệch. Lấy mẫu 13 media: checksum Drive khớp raw, không nằm thùng rác. Chưa tải/
  kiểm tra bytes toàn bộ kho; run cancelled có mẫu video khoảng 8,27 GB, không tải.
- Phát hiện lệch schema thật: crawler lưu `media.duration_seconds`, adapter export
  hiện chưa xử lý và main cấm field lạ. Dùng nguyên adapter hiện tại, toàn bộ 1.800
  bản ghi TikTok bị từ chối. Kiểm tra chẩn đoán trong bộ nhớ khi tách field này cho
  thấy 1.785 bài TikTok duy nhất có thể qua validator dạng text-only nếu chưa resolve
  media Drive. Không coi đây là exporter đã được sửa hoặc bundle toàn kho đã tạo.
- Đã tải metadata `content.jsonl` thật của run `tiktok-3-12-5-18`, xác minh bytes khớp
  checksum Drive/index/cache, chọn 3 bài từ 3 creator theo media nhỏ và sẵn sàng,
  không chọn theo nhãn. Tải 3 video + 3 thumbnail, tổng **1.623.939 byte media**;
  checksum/size bytes cả 6 file đúng raw và Drive. Không gọi inference hoặc STT thật.
- Bundle local: `data/normalized/drive-input-check-20261211-b5347a9d/` có
  `multimodal.jsonl`, `prepared.jsonl`, `provenance.jsonl`, `report.json`.
  Raw snapshot/media tại `data/raw/drive-input-check-20261211-b5347a9d/`.
  Cả 3 request qua validator/preparation V2 với `[image,text]`, không có transcript/OCR.
- Policy bridge riêng cho batch: giữ original request và duration trong provenance,
  bỏ duration khỏi request tương thích, chỉ map Drive URI sang file local sau khi
  bytes/checksum đúng. Giữ content/media ID, source revision/timestamps và raw.
  Script kiểm tra/chuẩn bị ở `.local/drive_input_audit.py`, `.local/prepare_drive_batch.py`,
  `.local/verify_drive_batch.py`; đây là tiện ích local, **chưa phải CLI nhập Drive được
  tích hợp/đóng gói**. Chưa sửa code crawler/main để xử lý field này tổng quát.
- Kiểm chứng batch: 3 validator/preparation đạt và 3 STT dry-run đạt với key rỗng,
  không gọi provider/tạo transcript. Dry-run kiểm tra URI/root/extension/size/checksum,
  không đánh giá codec, WER hay chất lượng classifier. Không chạy lại toàn bộ pytest
  hoặc stack vì không thay code sản phẩm. Report có checksum artifact và dry-run checks.
- Theo index upload local có 1.699 file video Drive ready riêng biệt, 1.414 không quá
  24 MB và 285 vượt giới hạn; đây là thống kê size cached, chưa verify toàn bộ remote.
  Còn lại: tích hợp bridge duration/Drive có provenance thành CLI chính thức nếu được
  yêu cầu, xử lý Facebook thiếu metadata, video lớn và STT thật trong phạm vi được phép.

### Taxonomy tự mở rộng — 11/12/2026

- Người dùng yêu cầu **AI tự thêm và kích hoạt nhánh, không duyệt từng lần**. Đây là
  phạm vi bổ sung của người dùng, chưa được giảng viên xác nhận. Không đổi trạng thái
  draft/approval của cây gốc hoặc coi node/nhãn tự sinh là ground truth.
- Có `src/kol/taxonomy_evolution.py`, SQLite registry riêng tại
  `data/taxonomy-runtime/state.sqlite3` (gitignore/Dockerignore), snapshot bất biến,
  active pointer, proposal/model/prompt provenance và audit. Hai mirror draft giữ nguyên.
- Service V2 `8002 /v2/analyze` tự gom collected `out_of_taxonomy`: mặc định ít nhất
  3 content, 2 tài khoản creator nguồn; loại synthetic, replay trùng và text trùng chính xác.
  Một lượt model đề xuất node có quote, guard kiểm tra cấu trúc/evidence, lượt riêng
  cùng model review ngữ nghĩa. Đạt thì tự kích hoạt version `auto-<hash>` có status
  `experimental_auto`, approval pending. Chỉ thêm con của node có sẵn, không thêm cấp 1,
  đổi cha/xóa/gộp; tối đa depth 4 và 32 node mới trên nhánh phiên bản hiện hành.
- Request tiếp theo dùng cây mới; request kích hoạt vẫn giữ analysis/version cũ.
  Chưa backfill/reclassify lịch sử tự động, chưa Kafka/sink/profile V2. Gửi lại bài qua
  analyze để phân loại lại nếu cần; không cộng kết quả cũ/mới vào profile.
- Có `GET /v2/taxonomy?version=...`, `/v2/taxonomy/evolution`,
  `POST /v2/taxonomy/rollback` (đổi pointer và pause bền vững), `/v2/taxonomy/resume`.
  Historical validation và HTTP client resolve đúng snapshot theo version, không làm
  đổi cây của API/V1/process khác. Script `start-ai-service.ps1` bật auto mặc định;
  `-DisableAutoExpansion` tắt. Factory chạy trực tiếp cần `TAXONOMY_AUTO_EXPAND=1`.
- Mỗi request thêm tối đa 2 lượt Ollama, không retry; SQLite reservation chặn trùng
  batch, lỗi mở rộng không thay kết quả phân loại thành công. Client CLI timeout
  mặc định tăng lên 1.000 giây. Xem [policy/vận hành](18-automatic-taxonomy.md).
- Kiểm chứng lượt này: **107 pytest passed, 3 PostgreSQL tests skipped**, Ruff
  check/format đạt. 11 test mới bao phủ activate/inference mới, historical client và
  validation, rollback/restart/pause, lỗi/rejection/quote sai, duplicate/creator/synthetic,
  giới hạn budget, stale support và reservation đồng thời. Đây là mock, chưa kiểm chứng
  chất lượng nhánh bằng model thật. Không chạy lại Docker/PostgreSQL hoặc gọi Groq.
- Đã bật service local 8002 và Ollama local 11434 bằng process background ẩn;
  HTTP health/capabilities/taxonomy/evolution và `/ready` đạt, auto enabled, base
  `draft-0.2` có 280 node, 0 pending/0 history. Không gọi inference hoặc tạo node giả.
  Log mới: `.local/logs/ai-taxonomy.*.log`, `.local/logs/ollama-taxonomy.*.log`.
  Các process không tự khởi động lại sau reboot.
- Còn lại: đánh giá độ đúng/ổn định node trên dữ liệu thật, semantic clustering và
  phát hiện cross-post/cắt lại; tinh chỉnh policy bằng dữ liệu đã duyệt; backfill V2.
  Lượt review cùng model có thể đồng thuận sai; guard không bảo đảm ngữ nghĩa. Đánh
  giá test khóa cần cố định cây hoặc tách riêng thí nghiệm evolution, tránh rò rỉ test.

### Cập nhật STT Groq — 11/12/2026

- Người dùng chọn **Groq Whisper**. Có `src/kol/stt.py`, adapter multipart
  `/audio/transcriptions`, mặc định `whisper-large-v3-turbo`, language hint `vi`.
  Không dùng key annotation hoặc tự sửa cấu hình hệ thống.
- API `POST /v2/transcribe` trên service AI riêng 8002; CLI `python -m kol.stt` có
  dry-run, limit mặc định 1 và output V2. `/v2/analyze` không tự gọi STT. Xem
  [hướng dẫn STT](17-speech-to-text.md), cấu hình mẫu `.env.stt.example`.
- Đã tạo `.env.stt` local key trống nếu file chưa tồn tại; process env ưu tiên file.
  Key/config đọc từ nguồn local dành riêng STT, không in key vào log/artifact.
- Chỉ nhận video ready **MP4/WebM/MPEG local trong STT_MEDIA_ROOT**, checksum đúng,
  tối đa 24.000.000 byte. Upload nguyên video nên source/upload checksum bằng nhau;
  không đổi audio ID/hash thành video. Giữ bài gốc, revision/timestamps và media khác.
- Cache `data/extractions/stt/` theo content/revision/media/hash/provider/model/language/
  adapter; lock chặn gọi trùng, không tự retry lỗi mạng/429/5xx. Ghép transcript vào
  request V2 tạo input version mới; không ghi DB/publish Kafka hoặc sửa raw.
- Kiểm chứng **96 pytest passed, 3 PostgreSQL tests skipped**, Ruff check/format đạt;
  có 27 test mới mock Groq, multipart/checksum, nhiều media, cache, dry-run CLI,
  lỗi/không retry, secret không vào artifact và request trùng đồng thời.
- Đã restart service local 8002 bằng code mới; capabilities báo Groq Whisper,
  `configured=false` (key trống). HTTP smoke bằng fixture synthetic pending nhận
  409 như thiết kế; không gọi Groq hoặc tạo transcript. Log service tại
  `.local/logs/ai-stt.stdout.log` và `.local/logs/ai-stt.stderr.log`.
- **Chưa gọi Groq thật**, chưa có transcript thật hoặc đánh giá STT. Cần key và video
  đã tải hợp lệ để kiểm tra thực tế. Chưa tách/chia audio, tải Drive/remote, STT worker
  Kafka/Airflow hoặc sink/profile V2. Tool crawler bên ngoài không bị sửa.

### Cập nhật Served AI — 10/12/2026

- Người dùng chọn hệ thống gọi AI service qua API; service dùng Ollama, trước mắt chạy
  trên máy Windows hiện tại (khoảng 16 GB RAM, Intel Iris Xe). Cấu hình baseline CPU
  `llama3.2:3b`, chỉ text/transcript/OCR. Mục tiêu đa phương thức chưa hoàn tất.
- Có `src/kol/ollama_service.py`, endpoint `POST /v2/analyze`, `/health`, `/ready`,
  capabilities riêng; client HTTP/CLI `kol.inference_client`, fixture text tổng hợp,
  scripts khởi động và [hướng dẫn vận hành](16-ollama-served-ai.md).
- Service mới ở cổng **8002**, Ollama **11434**. Model digest/prompt/policy/tham số
  nằm trong version kết quả; kiểm tra input version, đường dẫn và modalities. Ảnh
  không được gửi tới model và được báo omitted; không có text thì abstain. Output
  model chưa được người duyệt xác nhận, không phải ground truth.
- API/service V1 cũ vẫn giữ nguyên. Chưa nối worker/Kafka/sink/profile V2; **không đổi
  `AI_SERVICE_URL` của worker V1 sang service mới**, không gửi V2 vào replay V1.
- Kiểm chứng local: **69 pytest passed, 3 PostgreSQL tests skipped**, Ruff check/format đạt.
  Trong đó 24 test mới dùng mock HTTP cho client/service/backend, lỗi model, timeout,
  thiếu modality, giới hạn input/context và version. Runtime yêu cầu Ollama 0.40.21+
  để dùng `truncate=false`, `shift=false`; context mặc định 8K nhằm giảm RAM.
- Đã cài Ollama 0.40.21 CPU portable dưới `.local/ollama/`, model dưới
  `.local/ollama-models/` (gitignore). Service chạy background local; logs ở
  `.local/logs/`. Không tự chạy lại sau reboot; dùng scripts trong docs 16.
- Lượt thật đầu tiên: client → service → Ollama → validator thành công sau **136,4 giây**
  ở context 32K, nhưng **gán sai** bài mẫu tẩy trang sang nhánh điện thoại Android.
  Artifact `data/experiments/ollama-local-smoke-20261210.jsonl` là synthetic/pending,
  không dùng làm ground truth hoặc minh chứng chất lượng. Mặc định sau đó giảm xuống
  context 8K và tắt truncation. Lượt cuối cấu hình 8K cũng trả HTTP 200 sau **130,62 giây**,
  giữ cùng nhãn sai; log runner ghi 5.694 prompt tokens, `truncated=0`. Artifact cuối:
  `data/experiments/ollama-local-smoke-8k-20261210.jsonl`; report hai lượt ở
  `data/experiments/ollama-local-smoke-report-20261210.json`. `/ready` đạt sau kiểm tra.
- Còn lại: đánh giá tiếng Việt/phân cấp và text ablation trên nhãn đã duyệt; xử lý ảnh,
  transcript dài/STT/OCR, V2 envelope/worker/sink/profile/dashboard và benchmark CPU.

Các mốc tool/pilot và kiểm chứng 25–30/11 bên dưới được giữ nguyên theo ngày ghi nhận.

## 1. Dự án giải quyết việc gì?

Dynamic KOL/KOC Content Intelligence là đồ án **SE363 — Phát triển ứng dụng trên nền tảng dữ liệu lớn**. Hệ thống thu nội dung KOL/KOC, phân loại từng bài/video vào cây chủ đề, rồi tổng hợp phân bố chủ đề theo KOL và thời gian, truy vết được bài nguồn.

Ngày 25/11/2026, nhóm xác nhận giảng viên giới hạn AI vào **phân loại chủ đề phân cấp**. ABSA, sentiment, brand extraction như tác vụ riêng đã bỏ khỏi mục tiêu. Code cũ vẫn còn những chức năng này để giữ prototype hoạt động; không xem chúng là phạm vi nghiệm thu hiện hành.

Đầu vào mục tiêu cập nhật 29/11/2026:

- Video YouTube/TikTok: title/description/caption, transcript từ STT ngoài và một thumbnail/ảnh bìa.
- Post Facebook/Instagram: text/caption, ảnh đính kèm; từng video đính kèm bổ sung transcript/thumbnail.
- Một bài gốc là một đơn vị dù có nhiều media. Không phân tích chuỗi frame/keyframe.
- OCR là nguồn chữ bổ trợ, không thay image encoder. Không bắt mọi bài có đủ modality; phải ghi nguồn thiếu và trạng thái xử lý.
- Bình luận/engagement không phải đầu vào bắt buộc để phân loại bài. Không dùng danh tính KOL thay cho nội dung để suy nhãn.

## 2. Hai codebase cần phân biệt

| Codebase | Vị trí trên máy hiện tại | Vai trò |
| --- | --- | --- |
| Main repo | `D:\Data\Project\dynamic-KOL-KOC-content-intelligence` | Streaming, hợp đồng V1/V2, taxonomy, API/profile/dashboard |
| Tool crawler | `D:\Data\Project\tool\crawl-data-for-se363` | Thu dữ liệu/media, normalize, xuất tương thích V2 và đề xuất nhãn qua API |

Tool nằm ngoài main repo, không tự được clone/phân phối cùng main. Tại thời điểm triển khai tool, thư mục tool chưa phải Git repository. Credential và dữ liệu local không được lưu trong tài liệu này.

Các tài liệu main nói “chưa có collector TikTok/Facebook/Instagram” mô tả **code tích hợp trong main**. Tool bên ngoài đã có adapter, nhưng chưa nối chúng vào streaming V2 của main. `/v2/capabilities` cũng chỉ phản ánh main.

## 3. Trạng thái main repo

| Phần | Đã có | Chưa có/giới hạn |
| --- | --- | --- |
| Hạ tầng | Docker Compose, Kafka, Spark Structured Streaming, PostgreSQL, FastAPI, Airflow | Cấu hình local, chưa benchmark scale/HA |
| Runtime V1 | Replay → Kafka → Spark → AI request → worker → AI service → result → Spark → PostgreSQL → API/dashboard | AI là luật cố định `rules-v1`, nhãn phẳng/brand/opinion cũ |
| Lưu trữ V1 | Lịch sử event, current pointer, analysis theo model; idempotent DB sink, raw archive Parquet, checkpoint | Profile tổng hợp lúc query; chưa materialized aggregate/window/watermark nghiên cứu |
| Airflow | DAG `kol_replay_pipeline`: validate, publish, sensor hoàn tất, summary | Replay V1; chưa media workflow/training/collector trực tiếp |
| Hợp đồng V2 | Content/media/extraction, prepare text/ảnh khả dụng, input hash/version, taxonomy/path validation; adapter STT API/CLI riêng | Không download/OCR/embedding/fusion; STT Groq mới kiểm tra bằng mock, chưa worker streaming |
| API V2 | `/v2/capabilities`, `/v2/taxonomy`, `/v2/prepare`, `/v2/validate-analysis` trên API và AI service | Validate không lưu DB, không dự đoán nhãn và không cập nhật profile |
| Served AI Ollama | Service/client HTTP V2 riêng cổng 8002, `llama3.2:3b` text baseline | Chưa vision, dataset đánh giá hoặc kết nối Kafka/sink/profile V2 |
| Taxonomy tự mở rộng | Registry SQLite riêng, evidence guards/model review, tự activate snapshot, historical validation/rollback | Thử nghiệm theo yêu cầu người dùng, chưa giảng viên duyệt; chưa đo chất lượng nhánh, semantic clustering/backfill/profile V2 |
| STT Groq | `/v2/transcribe` và CLI, video local ready ≤24 MB, cache/provenance, ghép request V2 | Chưa gọi API thật, tách/chia audio, downloader hoặc Kafka worker |
| Tích hợp V2 | CLI/HTTP kiểm tra hợp đồng, fixture 6 bài đa nền tảng | Chưa V2 Kafka envelope/sink/profile/dashboard |
| Model/dataset | Kế hoạch đánh giá, cây draft, pilot metadata; adapter inference Ollama pretrained text | Chưa dataset nhãn chuẩn/split khóa, chưa huấn luyện/fine-tune hoặc điểm F1 |

`ContentRecord` V2 chưa phải envelope Kafka hoàn chỉnh: còn cần run/mode/ingested time cùng topic/checkpoint phù hợp khi tích hợp. Reader `kol.replay` chủ động từ chối V2.

## 4. Taxonomy và dữ liệu đã có

Taxonomy hiện hành để thử cấu trúc là `kol-content-topics`, version **`draft-0.2`**:

- 16 lĩnh vực cấp 1; 279 node chủ đề, 196 lá; tối đa 4 tầng. Có 280 node nếu tính root kỹ thuật.
- Chưa được giảng viên duyệt. Đa nhãn và cho dừng tại cha là chính sách đề xuất.
- File gốc `data/taxonomies/kol-topics-draft-v0.2.json`; mirror đóng gói ở `src/kol/taxonomies/kol-topics-draft-v0.2.json`. Test kiểm tra hai file giống nhau.
- Không tự coi đủ dữ liệu cho mọi lá; có thể chọn phạm vi thực nghiệm hẹp hơn với version/chính sách riêng đã xác định.

Pilot main ngày 29/11/2026 có **206 video metadata** từ Vật Vờ Studio, Call Me Duy và Khoai Lang Thang, tại `data/raw/youtube-pilot-01/` trên máy hiện tại (gitignore). Đã audit, khảo sát 36 ca ranh giới; annotations vẫn unlabeled, chưa ground truth. Có 59 video không có mô tả. Không gán nhãn theo tên kênh; chú ý footer lặp và video tổng hợp/cắt lại gây rò rỉ split.

`data/raw/youtube-v2-check-01/` của main là thử sidecar video/thumbnail reference, không phải media đã tải hoặc STT thật. Fixture V2 trong `data/samples/` là dữ liệu tổng hợp, không dùng chứng minh chất lượng classifier.

## 5. Tool crawler: luồng và trạng thái

Luồng hiện được thống nhất là **các lệnh riêng**, không gán nhãn tự động khi cào:

```text
crawl/collect → normalize → export-project → annotate
             → người duyệt → tạo dataset/split → train/evaluate (chưa triển khai)
```

| Lệnh | Chức năng |
| --- | --- |
| `crawl` / `collect` | Thu metadata, tùy chọn tải media; discovery kênh/profile và resume theo tool |
| `normalize` | Ghép content với artifact STT/OCR bên ngoài theo media ID/checksum; chưa có artifact thì extractions rỗng |
| `export-project` | Chạy validator thật của main, tạo `multimodal.jsonl`, `quarantine.jsonl`, `provenance.jsonl`, `report.json` |
| `annotate` | Gọi API Claude Messages-compatible để đề xuất nhãn; có dry-run, limit, request cap, retry, cache/resume, ảnh local checksum |

Không có STT/OCR thật được tự chạy bởi các lệnh này. `annotate` không gửi audio/video bytes; nó dùng text/transcript/OCR đã chuẩn bị và ảnh local khi bật `--include-images`.

Raw của tool rộng hơn schema main: cho phép creator/time null, collection warnings, audio/audio_track và metadata Drive. Adapter export xử lý như sau:

- Thiếu `creator_id`/`published_at` bắt buộc: quarantine, không điền giả.
- Warnings, Drive fields, audio tracks giữ trong provenance; bỏ các trường không được main nhận khỏi request tương thích.
- Transcript gắn audio track giữ trong provenance; không tự đổi media ID/checksum sang video.
- Media Drive chưa resolve chuyển pending trong bản export. Không tự tải Drive; muốn dùng ảnh cần materialize và kiểm tra checksum/URI.
- Nhiều provider/model cùng media/kind: cần policy chọn đúng một kết quả hiện hành.
- Có storage URI prefix mapping; mapping không tự mount Docker hoặc chứng minh file đọc được.

Đã thử export 22 bản ghi qua các batch local/cache: 14 được nhận, 8 Facebook thiếu creator/time vào quarantine. Đây là số bản ghi qua batch, có thể trùng nội dung; không phải 14 content duy nhất hay dataset đa phương thức hoàn chỉnh. Bundle local: `data/exports/project-v2-check-1b26cf02/` trong tool. Mẫu CLI: `data/exports/cli-project-v2-check-01/multimodal.jsonl`.

Tài liệu chi tiết **trong tool**: `README.md`, `docs/advanced.md`, `docs/project-integration.md`, `docs/claude-annotation.md`, `docs/google-drive.md`. Module mới liên quan: `se363_crawler/project_export.py`, `se363_crawler/annotation.py`, `se363_crawler/cli.py`.

## 6. API gán nhãn đã kiểm chứng

Người dùng có key từ shop, đã tự điền trong `.env.claude` **của tool**. Key không được ghi ở main/context. Tool không cần Claude Code, VS Code extension, OpenClaw hoặc thay đổi hệ thống.

Cấu hình gateway đã thử thành công ngày 30/11/2026:

```dotenv
ANTHROPIC_BASE_URL=https://1gw.gwai.cloud
ANNOTATION_MODEL=claude-sonnet-4-6
ANTHROPIC_AUTH_MODE=x-api-key
ANTHROPIC_USER_AGENT=curl/8.7.1
ANTHROPIC_API_VERSION=2023-06-01
```

Endpoint `POST /v1/messages`. Key có thể vẫn nằm ở `ANTHROPIC_AUTH_TOKEN`; khi chọn rõ x-api-key, tool dùng API_KEY trước rồi fallback AUTH_TOKEN để đặt header x-api-key. Không in key hoặc đọc toàn bộ file credential khi kiểm tra. Biến môi trường process có thể override file local.

Cấu hình trước đó Bearer + `claude-sonnet-5-5` gặp HTTP 403. Đã đổi đồng thời auth, User-Agent và model theo hướng dẫn shop; chưa tách thử từng biến nên không quy nguyên nhân 403 cho riêng yếu tố nào. Tên model gateway báo không tự chứng minh backend thực tế.

Hai request thật đã thành công, mỗi phép thử giới hạn 1 request và không retry:

1. Text nhỏ trả “OK”; gateway báo 47 input tokens, 5 output tokens.
2. Gửi text + thumbnail của một mẫu YouTube, tạo 1 proposal, 0 lỗi; qua validator V2. Model trả `health → health.general_health`, khai báo `used_modalities=[text]` dù đã gửi ảnh. Đây chưa phải nhãn được người duyệt xác nhận.

Artifact phép thử thứ hai trong tool: `data/annotations/claude-gateway-fixed-20261130-115614/`. `proposals.jsonl` chứa nhãn đề xuất; `manifest.json` ghi 14.196 input tokens và 396 output tokens do gateway báo. Prompt hiện gửi toàn bộ cây nên cần khảo sát chi phí trước khi mở rộng; chưa có giá tiền được xác minh.

Proposal có `label_origin=llm_proposal`, `review_status=pending`, input/model/taxonomy/prompt version, bằng chứng và modality. Validator xác nhận cấu trúc/tham chiếu, không xác nhận nhãn đúng hoặc model sử dụng ảnh hiệu quả. Chưa chạy gán nhãn hàng loạt, duyệt nhãn, tạo training set hoặc train model trong phiên này.

## 7. Bản đồ code main

| File/module | Vai trò |
| --- | --- |
| `models.py`, `replay.py`, `broker.py` | Event V1, fingerprint, producer/replay |
| `streaming.py`, `worker.py`, `ai.py` | Hai query Spark V1, retry/DLQ, baseline luật |
| `db.py`, `sql/001_initial.sql`, `profiles.py`, `api.py` | Migration/lưu V1, current event, profile/API |
| `static/index.html` | Dashboard V1, còn brand/opinion |
| `multimodal.py`, `taxonomy.py`, `contracts_api.py` | Schema/preparation/validation V2, cây đóng gói |
| `ollama_service.py`, `inference_client.py` | Served AI V2 qua HTTP/Ollama text, chưa lưu DB/publish Kafka |
| `stt.py` | API/CLI Groq Whisper cho video local, cache/provenance và ghép transcript V2 |
| `pilot.py`, `collector_adapters.py` | Pilot YouTube metadata và sidecar reference |
| `orchestration.py`, `airflow/dags/kol_replay_pipeline.py` | Workflow replay/sensor V1 |

Đường dẫn module trong bảng là tương đối với `src/kol/`, trừ `airflow/`.

## 8. Kiểm chứng và cách chạy

Các kết quả dưới đây là lần kiểm tra đã quan sát trước bản bàn giao, **không phải vừa chạy lại trong lượt chỉ sửa tài liệu này**:

| Phạm vi | Kết quả gần nhất |
| --- | --- |
| Main repo, 30/11/2026 | 45 pytest passed, 3 PostgreSQL tests skipped vì không bật RUN_DB_TESTS; Ruff lint/format đạt |
| Tool, 30/11/2026 | 81 unittest đạt khi bật SE363_PROJECT_ROOT; Ruff kiểm tra import/cú pháp các file thay đổi đạt |
| Main Docker/Airflow | Có minh chứng chạy từ 25/11 trong docs 09/10; chưa chạy lại toàn stack trong các lượt cập nhật tool |
| Chất lượng AI/hiệu năng đa phương thức | Chưa có đánh giá F1, benchmark hoặc ablation |

Main repo, PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
```

Tool, PowerShell, chạy từ thư mục tool:

```powershell
$env:SE363_PROJECT_ROOT = 'D:\Data\Project\dynamic-KOL-KOC-content-intelligence'
.\.venv-win\Scripts\python.exe -m unittest discover -s tests -v
Remove-Item Env:SE363_PROJECT_ROOT
```

Test tích hợp validator skip nếu không đặt biến. Chỉ bật `RUN_DB_TESTS=1` hoặc chạy `scripts/smoke.py` khi PostgreSQL/stack đã sẵn sàng; xem docs 09. Khởi động main bằng `docker compose up -d --build`, replay V1 bằng `docker compose run --rm replay`; dashboard/API tại localhost:8000, AI 8001, Airflow 8080. Không tự khởi động stack/cào hàng loạt/gọi API chỉ để đọc hiểu dự án.

## 9. Bước tiếp theo và quyết định còn mở

Đây là thứ tự đề xuất, **không phải lệnh chạy ngay hoặc ủy quyền gọi API hàng loạt**:

1. Chốt phạm vi taxonomy/codebook và chính sách đa nhãn/node cha với nhóm/giảng viên; chọn các nhánh đủ dữ liệu cho thực nghiệm đầu tiên.
2. Thu nhiều creator mỗi miền, audit độ phủ/media/metadata, bổ sung cơ chế xử lý Facebook thiếu thông tin. Danh sách creator đã được gợi ý trong chat, chưa có bằng chứng đã cào hàng loạt từ danh sách đó.
3. Nối STT/OCR thật và provenance audio/video; thống nhất schema main/tool cho audio tracks, metadata thiếu và storage. Giữ đúng ranh giới một bài gốc.
4. Gán nhãn thử nhỏ bằng API, người kiểm tra mẫu ngẫu nhiên/ca khó, đo lỗi và chi phí trước khi mở rộng. Chưa dùng confidence do model tự khai báo như xác suất đã hiệu chuẩn.
5. Quản lý nhãn đã duyệt riêng; nhóm cross-post/cắt lại/tổng hợp, khóa train/dev/test và test có người phân xử; có creator holdout khi đánh giá sang creator mới.
6. Huấn luyện baseline text/transcript, sau đó image/fusion và classifier cây; ablation cùng split/test. Không suy đủ dữ liệu từ tổng số video hoặc thành công API.
7. Tích hợp media worker, envelope/sink V2 canonical, API/profile/dashboard/Airflow với version/idempotency; đo tải, dữ liệu muộn và phục hồi.

Còn mở: cây chính thức, chính sách nhãn được duyệt, nguồn truy cập media từng nền tảng, STT/OCR provider, backbone/loss/fusion, quy mô dataset, nhân sự/tài nguyên và ngưỡng nghiệm thu AI/hệ thống. Không tự biến các mốc đề xuất thành yêu cầu của giảng viên.

## 10. Tài liệu đọc tiếp và prompt bàn giao

- [Phạm vi](01-project-proposal.md), [yêu cầu](02-requirements.md), [kiến trúc](03-architecture.md).
- [Dữ liệu](04-data-plan.md), [thiết kế AI](05-ai-design.md), [đánh giá](06-evaluation-plan.md).
- [Roadmap](07-roadmap.md), [quyết định](08-decisions-and-risks.md), [vận hành](09-development.md), [Airflow](10-airflow.md).
- [Pilot](12-youtube-pilot.md), [khảo sát](13-pilot-findings.md), [taxonomy v0.2](14-topic-taxonomy-v0.2.md), [V2 đa phương thức](15-multimodal-system.md).
- [Served AI Ollama](16-ollama-served-ai.md): quyết định 10/12, service/client V2, cách chạy CPU local và giới hạn.
- [STT Groq](17-speech-to-text.md): quyết định 11/12, API/CLI, key local, cache và giới hạn video upload.

Prompt dùng cho chat/agent mới:

> Đọc AGENTS.md và docs/PROJECT_CONTEXT.md trước. Đối chiếu code/artifact liên quan để xác nhận trạng thái hiện tại, phân biệt main repo với tool crawler bên ngoài và V1 với V2. Sau đó thực hiện yêu cầu sau: [ghi công việc cụ thể]. Không giả định các bước đề xuất trong context đã được triển khai hoặc được phép chạy ngay.

Khi cập nhật bản bàn giao: đổi ngày, ghi rõ bằng chứng mới và việc còn lại; không chép key hoặc nội dung nhạy cảm vào đây.
