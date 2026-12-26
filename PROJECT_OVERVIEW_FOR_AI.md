# Dynamic KOL/KOC Content Intelligence — Ngữ cảnh đầy đủ cho chat AI

**Bàn giao 26/12/2026 về góp ý giảng viên SE363.** Ưu tiên hai người gán độc lập
cùng 300 bài theo 8 nhóm cấp 1, tính Cohen’s kappa trước khi phân xử rồi kiểm tra
đề xuất AI bằng nhãn người đã chốt. Đã có hai phiếu Excel riêng, mỗi phiếu gồm
guideline, 25 bài thử và 300 bài chính thức. Hai phiếu đã gửi điền đủ, trùng tất
cả nhãn, ngày và ghi chú. Cần xác minh nguồn hai bản trước khi báo cáo kappa.
Hai bản `_MO_PHONG_AI.xlsx` dùng thử quy trình tính kappa. Bộ 300 có
219 bài khớp tập train 017. Kế hoạch so sánh TF-IDF/SVM, PhoBERT và Qwen3-VL
dùng tập test nhãn người riêng đã kiểm tra trùng với dữ liệu train/tune. Snapshot
xuất có 11.665 bài đã cào. PhoBERT 017 đạt 64,56% với 8.176 mẫu train. Lượt 018
hoàn tất và xác nhận cleanup Colab, đạt 66,90% với 9.650 mẫu train. Trong các lượt
016–018, 016 vẫn cao nhất ở mức 67,38%. Các điểm là dev micro-F1 trên nhãn AI.
Đã có demo Kafka/Spark. Còn benchmark bài/phút và độ trễ, thống kê theo nhãn,
biểu đồ hồ sơ theo tháng và hồ sơ nộp. [Kế hoạch và minh chứng SE363](docs/49-se363-review-followup.md)

**Mốc huấn luyện lịch sử 21/12:** bootstrap PhoBERT đầu đã train3 epoch, broad best60,50%
dev micro-F1, child guard fallback F1=0; controller sync lỗi/runtime mất. Đã
phục hồi predictor có checksum, sửa snapshot sync và child training, chạy lượt
`phobert-bootstrap-repair-v2` trên T4: giữ encoder PhoBERT, train đầu nhãn con.
Repair-v2 đã finished/cleanup xác nhận, raw child F1=35,64% nhưng precision37,78%
chưa qua gate50%, nên vẫn dừng ở cha. Sync đã sửa; chất lượng nhãn con chưa đạt.
010 đã gán nhãn xong và sửa lỗi duplicate conflict làm rơi1 mẫu train frozen;
dataset3312/142/141, mọi mẫu cũ giữ nguyên, đang chuẩn bị bundle Colab.
Đọc [docs48](docs/48-frozen-dataset-continuation.md) và [docs47](docs/47-phobert-repair.md)
và state.phobert_bootstrap.directory; đường bootstrap cũ là lượt lỗi đã lưu.

**Quyết định về mô hình ngày 21/12:** người dùng yêu cầu chuyển model chính sang PhoBERT
trên Colab; SVC giữ làm baseline. Đã đổi cấu hình có audit, giữ raw/journal và
chuẩn bị bundle2634/142/141, gồm nhãn con canonical. Windows Application Control
từng chặn DLL Google auth. Đã sửa user OAuth, giữ chính sách
Windows và cấp Tesla T4/CUDA; đang tải bundle bootstrap, chưa có điểm mới.
Xem [trạng thái hiện hành và cách tiếp tục](docs/46-phobert-switch.md).

**Biên soạn: 16/12/2026, múi giờ Việt Nam (UTC+7).**

**Bổ sung trạng thái21/12/2026:** người dùng yêu cầu tạm dừng training để tắt máy.
Đã xác nhận supervisor/cycle010 stopped và không còn process công việc.010 đã
lưu555 raw, chưa gán nhãn; dataset mới nhất2634 train/142 dev/141 test ở009.
Best broad/hierarchy vẫn007,154 child đã học; chưa deploy. Policy mới lấy tối đa
150 bài mới/creator/lần, không chặn tổng150. Không tự restart khi đọc bàn giao.
Xem [trạng thái hiện hành](docs/PROJECT_CONTEXT.md) và [lệnh tiếp tục](docs/45-training-pause-handoff.md).
Các mô tả trạng thái ở phần còn lại được biên soạn trước mốc này.

Tài liệu này có thể được sao chép nguyên văn sang một chat AI khác để hiểu dự án mà không cần đọc lịch sử hội thoại. Nó tổng hợp phạm vi, kiến trúc, trạng thái triển khai, bằng chứng, giới hạn và hướng đang thảo luận. Các số liệu kiểm chứng là snapshot theo ngày ghi nhận, không phải trạng thái live được bảo đảm mãi về sau.

Nếu có quyền truy cập repository, AI cần đọc thêm `AGENTS.md`, `docs/PROJECT_CONTEXT.md`, `README.md` và code liên quan trước khi sửa. Không suy rằng mọi thiết kế trong tài liệu đã được triển khai, mọi test đã chạy lại, hoặc mọi đề xuất đã được người dùng/giảng viên chấp thuận. Khi có mâu thuẫn, ưu tiên hướng dẫn mới của người dùng và bằng chứng code/runtime mới hơn.

## 1. Dự án là gì?

Đây là đồ án môn **SE363 — Phát triển ứng dụng trên nền tảng dữ liệu lớn**, tên **Dynamic KOL/KOC Content Intelligence**.

Hệ thống theo dõi tài khoản KOL/KOC, thu thập bài đăng/video, phân loại từng bài theo cây chủ đề và cập nhật hồ sơ chủ đề của creator theo thời gian. Người dùng có thể xem các nhánh nội dung creator tập trung, số bài liên quan và mở bài gốc để kiểm tra.

Ví dụ mục tiêu: một creator có các bài về điện thoại, AI và du lịch; hệ thống phân loại nội dung từng bài, tổng hợp theo cây và thời gian, thay vì gán cố định creator vào một lĩnh vực.

Hai mục tiêu cần đánh giá riêng:

- **AI:** phân loại chủ đề phân cấp đúng từ nội dung khả dụng.
- **Hệ thống dữ liệu lớn:** đưa dữ liệu qua pipeline streaming/near-real-time, xử lý cập nhật/phục hồi/chống trùng, duy trì profile đúng và đo hiệu năng.

Đây hiện là hệ thống thử nghiệm chạy local, chưa phải sản phẩm production đã được nghiệm thu chất lượng hoặc khả năng mở rộng.

## 2. Phạm vi đã thống nhất và ranh giới

Theo thông tin nhóm cung cấp ngày 25/11/2026, giảng viên giới hạn AI vào **phân loại chủ đề theo cây phân cấp**. Không coi đề xuất AI rộng trong tài liệu môn học hoặc prototype cũ là phạm vi hiện hành.

| Nội dung | Trạng thái/phạm vi |
| --- | --- |
| Phân loại bài/video theo chủ đề | Phạm vi AI chính |
| Tổng hợp profile creator theo thời gian | Phạm vi chính |
| Kafka/Spark, streaming/near-real-time, dashboard | Phạm vi hệ thống chính |
| Đa nhãn và dừng ở node cha | Policy đề xuất đang dùng thử; chưa được giảng viên xác nhận |
| AI tự thêm/kích hoạt nhánh taxonomy | Người dùng yêu cầu bổ sung ngày 11/12; experimental, chưa được giảng viên duyệt |
| Sentiment/ABSA trong lõi bài viết, brand extraction | V1 legacy, không thuộc lõi phân loại bài; nhánh comment API mới có đối tượng/khía cạnh/sắc thái theo yêu cầu riêng |
| RAG, chatbot, recommendation engine | Chưa được yêu cầu triển khai |
| Thu và phân tích comment trong V2 | Người dùng yêu cầu triển khai ngày 16/12: API ngoài, TikTok, 20 comment/bài/lượt và 10 request/ngày; chưa được giảng viên duyệt |

**Đơn vị phân loại luôn là một bài/video gốc.** Một post có nhiều ảnh/video vẫn là một bài; không lấy số media, số path hay số job làm số bài của creator.

Nguồn mục tiêu gồm YouTube, TikTok, Facebook và Instagram, nhưng không có nghĩa cả bốn đã được kiểm chứng vận hành đầy đủ. Khả năng truy cập thực tế khác nhau theo nguồn.

## 3. Đầu vào và đầu ra

### Đầu vào ở cấp bài

- Video: title/description/caption, transcript từ STT bên ngoài nếu có và **một thumbnail/ảnh bìa**.
- Post ảnh: text/caption và các ảnh đính kèm theo thứ tự.
- Post nhiều media: giữ quan hệ media với bài và thumbnail/transcript với đúng video.
- OCR bổ sung chữ trong ảnh; không thay hoàn toàn việc dùng ảnh làm đầu vào vision.
- Không lấy chuỗi frame/keyframe, không gửi video bytes trực tiếp cho model phân loại chủ đề.
- Không bắt mọi bài phải có đủ modality. Nguồn thiếu hoặc lỗi phải có trạng thái rõ ràng.
- Không dùng tên/danh tính creator để suy nhãn thay cho nội dung bài.

### Đầu ra ở cấp bài

Một kết quả gồm danh tính bài, phiên bản input, taxonomy/model, trạng thái, các đường dẫn chủ đề, modalities đã dùng và thông tin bằng chứng/provenance.

Ví dụ **minh họa ý nghĩa, không phải payload API đầy đủ**:

```text
Bài: hướng dẫn dùng trợ lý AI trên điện thoại
Trạng thái: classified
Chủ đề: technology → technology.ai → technology.ai.assistants
Nguồn sử dụng: text + OCR + image
Bằng chứng: trích đoạn text/OCR và/hoặc mô tả ảnh do model đề xuất
Taxonomy/model/input version: được ghi để truy vết
```

Các trạng thái phân loại:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `classified` | Có đường dẫn chủ đề hợp lệ; chưa đồng nghĩa nhãn đúng hoặc đã được người duyệt |
| `needs_review` | Cần kiểm tra, không có path đóng góp vào profile |
| `insufficient_information` | Không đủ thông tin để phân loại |
| `out_of_taxonomy` | Model báo nội dung nằm ngoài cây hiện có; chưa phải xác nhận ngữ nghĩa của con người |

Lỗi kỹ thuật của job là một lớp trạng thái khác. **Job completed không đồng nghĩa classified; classified không đồng nghĩa ground truth.**

### Đầu ra ở cấp creator

- Số bài gốc, trạng thái xử lý và coverage.
- Số lượng/tỷ lệ bài theo node của cây chủ đề.
- Timeline theo ngày đăng, múi giờ UTC+7.
- Bài nguồn liên quan đến từng nhánh và lịch sử phân tích.
- Phân tách thống kê theo taxonomy/model version.

## 4. Kiến trúc tổng thể hiện hành

Runtime mặc định chạy bằng **Docker Compose**, project name `kol-intelligence`.

```text
Người dùng đăng ký link creator trên dashboard
                  ↓
Watch + chu kỳ + giới hạn được lưu PostgreSQL
                  ↓
Airflow kiểm tra nguồn đến hạn mỗi phút
                  ↓
Dispatch collection task + workflow theo dõi
                  ↓
Collector chạy crawler với budget giới hạn
                  ↓
Raw/media local + checkpoint nguyên tử từng bài
                  ↓
Validator / quarantine / transactional raw outbox
                  ↓
outbox-v2 → Kafka content.v2.raw → Spark normalization
                  ↓
Job → worker media / STT / OCR → AI FastAPI → Ollama text/vision
                  ↓
Result outbox → Kafka ai.v2.results → Spark result sink
                  ↓
PostgreSQL canonical + profile contributions/buckets
                  ↓
API → dashboard creator / tiến độ / streaming
```

Ngoài nguồn theo dõi tự động, có nhánh **nhập dữ liệu từ Google Drive** của tool crawler. Hai nhánh vào cùng pipeline V2; lượt cào tự động local không phải đi vòng qua Drive.

Nhánh mở rộng comment độc lập: Airflow comment schedule → queue PostgreSQL → browser comment-collector → sample → comment-worker gọi gateway Claude → kết quả đối tượng/khía cạnh/sắc thái → `/comments`. Không đưa comment vào topic content V2, không gọi Ollama hoặc thay profile bài gốc.

### Vai trò từng thành phần

| Thành phần | Trách nhiệm |
| --- | --- |
| FastAPI ứng dụng | API dữ liệu, watch, import, profile, dashboard |
| Airflow 3.1.8 | Quản lý lịch thu creator và workflow hữu hạn, trạng thái/log từng bước |
| Redis + Celery worker | Phân phối/thực thi task Airflow |
| Collector | Thực thi collection task được giao, tải có giới hạn, xuất raw/checkpoint |
| Kafka | Vận chuyển event/request/result V2; không chở media bytes |
| Spark Structured Streaming | Chuẩn hóa raw, tạo job và ghi kết quả về canonical |
| Worker V2 | Claim job, chuẩn bị media/extraction, gọi AI và quản lý release/reprocess |
| AI service V2 | Kiểm tra input, OCR, phân loại có bằng chứng, quản lý taxonomy runtime |
| Ollama | Chạy model text/vision pretrained |
| PostgreSQL | Dữ liệu canonical, hàng đợi/lease/outbox, lịch sử, profile và lịch nguồn |
| SQLite taxonomy registry | Snapshot/version/proposal/active pointer riêng cho taxonomy runtime |
| Filesystem/volumes | Raw, media, extraction cache, model, checkpoint, log |

Airflow không trực tiếp chạy vòng consumer Kafka/Spark và không thay worker inference. Pipeline dài hạn do Compose quản lý; DAG điều phối các lượt hữu hạn.

## 5. Lịch 6 tiếng và cách Airflow vận hành

**Từ 16/12/2026, lịch creator đã chuyển sang Airflow.** Mô tả cũ rằng collector tự đặt lịch là lịch sử trước thay đổi này.

- Chu kỳ từng creator lưu ở `v2_watches.interval_hours`; mặc định **6 giờ**, tối đa **10 bài/lượt**.
- `kol_collection_schedule` chạy mỗi phút để tìm nguồn đến hạn; không cào mỗi phút.
- Khi đến hạn và không có task active cùng watch, API tạo collection task và đặt lần kế tiếp bằng thời điểm dispatch + chu kỳ.
- `kol_collection_run` được kích hoạt để theo dõi một collection task qua hai bước: chờ cào → chờ kết quả canonical/profile.
- Collector chỉ claim/thực thi task, không còn tự gọi scheduler và không fallback tự lên lịch khi Airflow lỗi.
- Batch dispatch bất biến theo Airflow run ID; retry không tạo thêm lượt hoặc đẩy lịch thêm lần nữa.
- Sensor dùng `reschedule`, trả slot Celery trong khi chờ. Workflow theo dõi có timeout 12 giờ; timeout không tự hủy job thật.
- Partial/quarantine/job failed được báo lỗi; `needs_review` vẫn là kết quả xử lý hoàn tất hợp lệ.
- Dashboard cho đăng ký/pause/resume nguồn. Pause DAG lịch chỉ ngừng giao lượt mới, không hủy lượt đã giao.
- Pause watch hủy task queued và yêu cầu task running dừng qua heartbeat. Resume đặt nguồn đến hạn; task cancelled cũ giữ nguyên, lượt sau có task/workflow mới.

Máy và Docker phải hoạt động để tự cào đều. Không cần mở dashboard hoặc giữ chat AI. Khi hệ thống dừng, lịch/dữ liệu vẫn lưu; bật lại xử lý nguồn đến hạn, không chạy bù riêng từng mốc 6 tiếng đã lỡ.

Chu kỳ không bảo đảm thu được mọi bài mới: nguồn có thể chặn, cửa sổ feed có giới hạn, collector/AI có thể chậm. Phải tách **thời gian phát hiện bài** khỏi **độ trễ xử lý sau khi nhận bài**.

Các DAG khác vẫn có:

- `kol_system_check`: kiểm tra API/database, AI readiness và Kafka, không inference.
- `kol_v2_pipeline`: điều phối import Drive và chờ profile; `schedule=None`.
- `kol_replay_pipeline`: replay V1, thuộc chế độ legacy.

Hai DAG collection mặc định pause khi tạo trên máy mới; ở snapshot triển khai 16/12 đã được unpause. Không mặc định một bản clone mới đã có cấu hình/runtime tương tự.

## 6. Thu thập dữ liệu và tool ngoài repository

Hai codebase phải phân biệt:

| Codebase | Vị trí ghi nhận trên máy phát triển |
| --- | --- |
| Main repo | `D:\Data\Project\dynamic-KOL-KOC-content-intelligence` |
| Tool crawler | `D:\Data\Project\tool\crawl-data-for-se363` |

Tool ngoài có các lệnh crawl/collect, normalize, export-project và annotate. Main dùng snapshot package Python của tool, mount read-only vào collector qua `.local/crawler-snapshots/`; không copy credential/dataset khi snapshot.

Thiếu tool/dependency thì phải báo thiếu, không tạo thư mục giả rồi coi collector sẵn sàng. Khi sửa crawler/gán nhãn, cần đọc tài liệu thật trong tool nếu tool tồn tại; tài liệu main không thay thế việc kiểm tra tool.

Các điểm dữ liệu quan trọng:

- Giữ raw, ID nguồn, published/observed timestamps, revision, checksum và provenance.
- Thiếu creator/time bắt buộc thì quarantine, không bịa metadata để qua validator.
- URL pending không phải media ready. Chỉ ready khi tải/kiểm tra bytes đúng policy.
- `content.jsonl` V1 và của tool V2 có schema khác nhau; không nhận diện schema theo tên file.
- Kết quả annotate qua API ngoài là proposal chờ duyệt, chưa phải ground truth/training set.
- Tool ngoài và runtime main có trách nhiệm khác nhau; thành công ở tool chưa chứng minh tích hợp main đã chạy.

Nguồn TikTok đã có adapter dùng public embed discovery, browser metadata và session tải media; có bằng chứng bài thật qua pipeline. Feed/session/CDN vẫn có thể lỗi hoặc bị giới hạn. Không tự giải CAPTCHA, lấy cookie trình duyệt hoặc đăng nhập bằng credential ngoài cấu hình tác vụ.

Collector hiện giới hạn một lượt chạy tuần tự và một download worker; có giới hạn thời gian, file size và thời lượng video. Khả năng thu Facebook/Instagram/YouTube không được suy từ fixture hoặc việc API chấp nhận tên nguồn. Facebook thiếu author/timestamp từng bị quarantine trong dữ liệu thử.

## 7. Streaming từng bài và khả năng phục hồi

Collector đọc checkpoint được tool ghi nguyên tử, khoảng mỗi giây khi subprocess còn chạy. Bài đầu có thể vào pipeline khi crawler còn tiếp tục tải bài sau; không cần chờ toàn lượt kết thúc.

- Đọc một generation JSONL hoàn chỉnh, không tail file dở dang.
- Snapshot checkpoint có checksum; collection item lưu dấu vết dòng/nguồn.
- Item và outbox được ghi trong cùng transaction.
- `outbox-v2` phát Kafka độc lập; publisher có claim/khóa chống cùng gửi một row.
- Delivery là **at-least-once**, sink idempotent; không tuyên bố exactly-once xuyên crawler/model/Kafka/DB.
- Job có claim token, lease và heartbeat; kết quả từ claim cũ không được ghi đè tùy tiện.
- Backpressure mặc định theo backlog 100 và dung lượng trống tối thiểu 1.024 MB; có thể hoãn/pause cào.

Backlog hiển thị ở trang streaming không phải Kafka offset lag. Throughput job có thể tính lại cùng bài khi reprocess; không lấy nó làm số bài nguồn duy nhất.

Topic V2:

```text
content.v2.raw
ai.v2.requests
ai.v2.results
pipeline.v2.dlq
```

Checkpoint V2: `/data/checkpoints/normalize-v2` và `/data/checkpoints/results-v2`, riêng với V1. Không xóa checkpoint/volume để sửa lỗi thông thường.

## 8. AI phân loại hiện hành

Model được ghi nhận: text **`llama3.2:3b`**, vision **`qwen3-vl:2b-instruct`**, chạy qua Ollama. Đây là model pretrained; chưa có fine-tune hoặc model do nhóm huấn luyện được đánh giá trên bộ test chuẩn.

Prompt hiện hành `ollama-topics-content-v4`, decision policy `hierarchical-source-evidence-v2`:

1. **Route:** chọn trong 16 nhóm chủ đề cấp 1.
2. **Refine:** chỉ xem subtree của nhóm đã chọn, có thể dừng ở node cha.
3. Mỗi node đề xuất cần evidence gồm node, source ID và quote/mô tả ảnh.
4. Kiểm tra node/path, modality, nguồn và bằng chứng trước khi chấp nhận.

Tối đa hai model calls/chunk cho route/refine; OCR và taxonomy evolution là các bước có ngân sách riêng, không được hiểu là tổng toàn pipeline chỉ có hai lần gọi model.

Guard hiện hành:

- Quote text/transcript/OCR phải tồn tại trong block nguồn sau chuẩn hóa Unicode/khoảng trắng.
- Evidence ảnh là **mô tả model đề xuất**, không phải kiểm chứng ngữ nghĩa độc lập.
- Thiếu/sai citation hoặc dùng cùng quote cho nhiều terminal độc lập → `needs_review`, paths rỗng.
- Route quá 3 nhóm lớn → review. Đây là guardrail thử nghiệm, chưa được hiệu chỉnh từ dataset chuẩn.
- Duplicate/ancestor dư thừa được chuẩn hóa; node lạ/root/path sai vẫn bị chặn.
- Tín hiệu rõ `done=true, done_reason=length` được xử lý như hết output budget: không parse JSON dở dang lấy nhãn; lưu fragment/metrics và trả review bằng guard.
- Timeout, kết nối lỗi, model sai hoặc JSON lỗi theo trường hợp khác vẫn là lỗi kỹ thuật.

Quote có thật không chứng minh quote hỗ trợ đúng chủ đề. Vision có thể mô tả sai; model route sai vẫn có thể dẫn tới nhãn sai. Validator và test kỹ thuật không chứng minh classifier có chất lượng tốt.

Text/ảnh dài được chia chunk có giới hạn rồi hợp path; kết quả cuối thuộc toàn bài và giữ provenance từng chunk. Chunk union chưa được chứng minh tương đương model đọc toàn bài trong một lần.

## 9. STT, OCR và media

- STT chọn **Groq Whisper**, mặc định `whisper-large-v3-turbo`, hint tiếng Việt.
- Theo bàn giao gần nhất, key STT chưa được cấu hình, chưa có phép thử Groq thật hoặc đánh giá transcript từ luồng này.
- Có code FFmpeg trích audio PCM 16 kHz mono, chia đoạn 600 giây, cache/provenance từng đoạn. Source mặc định tối đa 2 GB và 2 giờ; mỗi upload có giới hạn riêng.
- Direct-video API cũ có giới hạn 24.000.000 byte; không nhầm với source limit của nhánh extract-audio.
- OCR dùng vision model đọc chữ từ ảnh/thumbnail, có cache theo checksum/model/policy.
- Lỗi extraction được lưu rõ; policy mặc định có thể phân loại từ nguồn còn lại. Không giả transcript hoặc coi completed là STT thành công.
- Reader kiểm tra URI/root/checksum, có mapping đường dẫn Windows sang mount Linux mà không sửa raw/provenance.

Chính sách local ghi nhận ngày 15/12: **xóa video sau 3 ngày**, kể cả bài phân loại failed, nếu media ready được tham chiếu và mọi job liên quan đã terminal/đủ điều kiện. Không xóa file đang xử lý. Giữ metadata/raw JSON, thumbnail, transcript/OCR đã có, kết quả và profile.

Hạn dựa trên hoạt động xử lý và tuổi file theo policy, không đơn giản là ngày đăng. Reprocess job cũ không tự tải lại video đã xóa; cần thu thập lại và nguồn vẫn có thể không còn truy cập được. Chế độ archive sang C: là lịch sử đã được thay bằng delete. Mẫu cấu hình mặc định khác local: tác vụ tắt, 7 ngày, action archive.

## 10. Taxonomy và cơ chế tự mở rộng

Cây gốc: `kol-content-topics`, version **`draft-0.2`**. Có 16 nhóm cấp 1, 279 node chủ đề, 196 lá, tối đa 4 tầng; 280 node nếu tính root kỹ thuật. **Chưa được giảng viên duyệt.**

Hai mirror phải đồng bộ:

```text
data/taxonomies/kol-topics-draft-v0.2.json
projects/kol_content_intelligence/src/kol/taxonomies/kol-topics-draft-v0.2.json
```

Người dùng đã yêu cầu AI tự thêm/kích hoạt nhánh, không cần human approval từng lần. Runtime dùng SQLite registry riêng, snapshot bất biến và active pointer; không sửa hai mirror draft khi có release runtime.

Policy thử nghiệm: ít nhất 3 content khác nhau từ 2 tài khoản creator; evidence text hợp lệ; model đề xuất rồi có lượt model review riêng. Chỉ thêm con vào node sẵn có, không thêm nhóm cấp 1, không đổi cha/xóa/gộp; giới hạn độ sâu và số node mới. Lượt review dùng cùng model nên có thể đồng thuận sai.

Version mới dạng `auto-<hash>`, status `experimental_auto`, approval vẫn pending. Có historical validation, rollback và pause/resume. Request kích hoạt giữ kết quả theo cây đã pin; release mới không tự sửa kết quả cũ. Worker V2 có reconciliation để xếp lại bài theo release, trong giới hạn batch và cấu hình.

Auto activation không phải giảng viên duyệt, không phải human approval và không tạo ground truth. Đánh giá test cố định phải pin taxonomy; không dùng test để tạo nhánh rồi báo F1 như bài toán không đổi.

## 11. Dữ liệu canonical, danh tính và profile

Các khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| `content_key` | Danh tính bài theo source + source ID |
| `source_revision` | Revision nội dung nguồn |
| `input_version` | Fingerprint input đã chuẩn bị, gồm các nguồn dữ liệu liên quan |
| `run_id` | Phiên nhập/replay/collection; không phải danh tính creator |
| `job_id` | Hash từ run, content, input và processing policy |
| `desired_job_id` | Job được chọn làm kết quả hiện hành trong phạm vi bản ghi |
| Taxonomy/model/release version | Điều kiện để phân tích, truy vết, so sánh và reprocess |

Quy tắc chính:

- Gửi lại cùng input/run/policy không được tăng số bài tùy tiện.
- Job/revision cũ hoàn tất muộn không ghi đè revision mới đang được chọn.
- Revision mới pending/lỗi không được lấy nhãn revision cũ che chỗ thiếu.
- Lưu lịch sử, nhưng chỉ kết quả hiện hành được đóng góp profile tương ứng.
- Mỗi content/node được đếm tối đa một lần, kể cả đa nhãn chung ancestor.
- Tách partition taxonomy/model; không cộng các phiên bản thành cùng một phân bố.
- Tỷ lệ nhánh có thể cộng vượt 100% vì đa nhãn; phải nêu mẫu số.
- Profile bucket được cập nhật bằng trừ đóng góp cũ/thêm đóng góp mới trong transaction.

### Tài khoản và person

Hồ sơ tài khoản dùng cặp `(source, creator_id)` xuyên nhiều run. Chọn nguồn hiện hành theo observed_at, desired-job sequence rồi thứ tự ổn định; không chọn chỉ vì một bài cũ được nhập muộn.

Lớp person có thể nhóm tài khoản khác nền tảng khi public-profile links trỏ qua lại và tên chuẩn hóa bổ trợ, snapshot còn hiệu lực (7 ngày). Không gộp chỉ vì cùng tên/handle. Liên kết có audit và có thể bị thu hồi; chưa phải xác minh danh tính do con người.

Một nội dung được đăng riêng trên hai nền tảng vẫn là hai bài nguồn; chưa có bằng chứng hệ thống khử trùng ngữ nghĩa cross-post. Khi tạo train/test phải xem xét grouping cross-post/cắt lại để tránh leakage.

## 12. Dashboard và cách hiểu biểu đồ

Dashboard V2 ở `http://localhost:8000`, có ba mục:

1. **Tổng quan:** tiến độ toàn hệ thống, kết quả gần đây, lỗi hiện hành, lịch thu tiếp theo.
2. **Creator theo dõi:** chọn creator, xem hồ sơ, cây chủ đề, timeline và bài gốc.
3. **Vận hành:** watch/pause/resume, collection/import, jobs và reprocess.

Profile mở trong mục **Creator theo dõi**. Snapshot đã quan sát có creator Duy Luân Dễ Thương với 7 bài nguồn. Đây là số liệu mẫu đã ghi nhận, không phải toàn bộ bài creator từng đăng.

**Biểu đồ “Nhịp nội dung”** đếm bài đã xử lý theo **ngày đăng gốc** trong partition đang xem. Không phải ngày hệ thống phân tích, không phải số chủ đề, không phải chất lượng nội dung. Các ngày được hiển thị chỉ dựa trên dữ liệu đã thu; không kết luận ngày thiếu điểm là creator không đăng. Đường nối các điểm không phải bằng chứng về xu hướng chủ đề.

Biểu đồ trạng thái phân tích phân biệt classified/review/thiếu thông tin/ngoài cây. Không nhầm nó với biểu đồ phân bố lĩnh vực. Cây chủ đề mới thể hiện số bài đóng góp theo node.

Ảnh/tiêu đề bài mở link gốc; nút **Phân tích** mở chi tiết nội bộ với bằng chứng và lịch sử. Kết quả hiện hành được tách khỏi các lượt cũ. Thumbnail đọc qua API có root/checksum/decoder guard, không tải lại CDN hay tạo keyframe để hiển thị.

Tiến độ toàn hệ thống độc lập bộ lọc hồ sơ; lỗi job cũ đã được thay không cộng thành lỗi hiện hành. Quarantine là cảnh báo riêng, không được cộng vào bài phân loại thành công.

## 13. V1 và V2 phải giữ riêng

V1 là prototype `rules-v1`, còn brand/opinion/sentiment và schema cũ. V1 nằm trong Compose profile `legacy`, dashboard `/legacy`.

V2 là hướng triển khai hiện hành: nội dung đa phương thức, taxonomy phân cấp, Ollama, canonical/profile, collector và Airflow. Các hợp đồng, topic, checkpoint và sink khác V1.

**`kol.replay` chỉ nhận V1.** Replay V2 có `kol.streaming_replay`, envelope và topic riêng. Không đưa export/normalized V2 vào luồng V1 để thử nhanh. Nhánh comment V2 mới dùng queue/schema/API riêng; không tái sử dụng phân tích comment V1 làm bằng chứng chất lượng.

## 14. Cấu trúc code và lưu trữ

Python import vẫn là `kol`, source đã chuyển vào `projects/kol_content_intelligence/src/kol/`.

```text
AGENTS.md                    Quy tắc làm việc trong repo
PROJECT_OVERVIEW_FOR_AI.md    Tài liệu độc lập này để dán sang chat khác
README.md                    Khởi động và giới thiệu runtime
docs/PROJECT_CONTEXT.md      Bàn giao triển khai và bằng chứng theo ngày
docs/                        Thiết kế, vận hành, đánh giá, giới hạn
projects/kol_content_intelligence/src/kol/
dags/                        DAG Airflow
base/                        Dockerfile app/Airflow/collector
scripts/                     Launcher, chuẩn bị mount, kiểm tra
scripts/local/               Launcher host tùy chọn
config/                      Cấu hình mount/media/dependency collector
data/                        Raw, taxonomy, extraction, artifact thử nghiệm
tests/                       Unit và integration tests
models/                      Model local ngoài Git
docker-compose.yaml          Stack V2 mặc định + Airflow
docker-compose.remote-ai.yaml  Tùy chọn Ollama remote
pyproject.toml               Package/dependency Python
```

Các module nghiệp vụ quan trọng (tương đối từ source `kol/`):

| Module/nhóm | Trách nhiệm |
| --- | --- |
| `multimodal.py`, `taxonomy.py`, `contracts_api.py` | Schema/preparation/validation V2 và cây |
| `automation.py`, `automation_api.py` | Watch, dispatch, lease, progress và API lịch |
| `collector_agent.py`, `crawler_runtime.py`, `tiktok_source.py` | Thực thi crawler, checkpoint và adapter nguồn |
| `source_profiles.py`, `identity_links.py` | Public-profile evidence và nhóm person |
| `drive_import.py`, `media_io.py` | Import Drive, đọc/resolve/kiểm tra media |
| `audio.py`, `stt.py`, `media_pipeline.py` | Audio/STT/OCR và chuẩn bị bài |
| `ollama_service.py`, `content_inference.py`, `topic_evidence.py` | AI route/refine, chunking và evidence guard |
| `taxonomy_evolution.py` | Registry/proposal/review/activation/rollback |
| `v2_events.py`, `v2_store.py`, `v2_worker.py`, `v2_streaming.py` | Envelope, DB, worker và Spark V2 |
| `outbox_worker.py` | Phát outbox độc lập |
| `creator_profiles.py`, `streaming_profiles.py` | Canonical xuyên run và profile contributions/buckets |
| `dashboard_status.py`, `streaming_status.py`, `v2_api.py` | API tiến độ/profile/streaming |
| `media_archive.py`, `media_guard.py`, `post_preview.py` | Retention, khóa media, thumbnail |
| `static/v2.html`, `static/streaming.html` | Dashboard V2 và trang streaming |
| `models.py`, `replay.py`, `streaming.py`, `worker.py`, `ai.py` | Runtime V1 cũ |

SQL migrations 001–010 đã được ghi nhận áp dụng live: V1 initial; V2 pipeline/import leases; creator indexes; collection automation; streaming buckets; media archive/deletion; Airflow dispatch batches; nhánh comment intelligence riêng. Không sửa migration đã áp dụng; thêm file đánh số mới nếu schema đổi.

Một số bảng chính: `v2_contents`, `v2_jobs`, `v2_current`, `v2_outbox`, `v2_imports`, `v2_watches`, `v2_collection_tasks`, `v2_collection_items`, `v2_collection_dispatches`, `v2_raw_receipts`, `v2_profile_contributions`, `v2_profile_buckets`. Đọc migration/code để biết khóa và schema đầy đủ.

## 15. API và địa chỉ sử dụng

| Địa chỉ | Công dụng |
| --- | --- |
| `http://localhost:8000` | Dashboard V2 |
| `http://localhost:8000/docs` | Application API docs |
| `http://localhost:8000/streaming` | Streaming metrics/profile buckets |
| `http://localhost:8002/docs` | AI service V2 docs |
| `http://localhost:8080` | Airflow UI |

Application API dưới `/v2/pipeline` có các nhóm health/capabilities, submit/jobs, runs/profile/status, contents/history, reprocess/taxonomies, Drive imports, creators/people và automation watches/tasks/dispatch/progress. AI V2 có analyze/analyze-content, OCR, transcribe, taxonomy/evolution/rollback và readiness.

Các cổng này phục vụ local; chưa có lớp xác thực ứng dụng để mặc định xuất bản toàn bộ API ra Internet. Không đưa secret, token, mật khẩu hay cookie vào tài liệu chia sẻ/chat.

Ollama có thể chạy remote qua Tailscale theo override riêng, nhưng mới có code/hướng dẫn/preflight; chưa được phép coi đã offload thành công nếu chưa có IP/kết nối/model thật được kiểm chứng.

## 16. Bằng chứng triển khai và giới hạn hiện có

Phải phân biệt **code đã có**, **test giả lập đạt**, **lượt thật đã quan sát**, **chất lượng AI**.

### Các snapshot đáng chú ý

- Có luồng thật raw Kafka → Spark → worker/Ollama → result Kafka → Spark → PostgreSQL → profile.
- Ngày 15/12, đã reprocess đúng 7 bài của các run hiện có bằng policy evidence V2: **3 classified, 4 needs_review**, 0 pending/failed ở desired jobs của rollout đó. Không được dùng số này như trạng thái live mãi về sau.
- Bài Siri trước có nhiều nhánh không liên quan, sau còn một path AI assistant; đây là ca quan sát, không phải benchmark F1.
- Ngày 16/12, Airflow scheduled dispatch đã success qua Celery. Workflow theo dõi một collection thật đã completed từ trước cũng success với hai sensor và 1 bài accepted/completed.
- Lần kiểm tra chuyển lịch chưa có nguồn đến hạn: **chưa quan sát mapped trigger của một lượt cào mới đúng lịch qua Airflow**. Không tự suy đã chứng minh toàn bộ chu kỳ 6 giờ chỉ từ dispatch rỗng và sensor đọc kết quả cũ.
- Full tests ở lần bàn giao 16/12: **202 passed, 43 skipped**; automation PostgreSQL schema tạm **24 passed**; DOM dashboard đạt. Full Ruff còn lỗi import I001 có sẵn ở DAG replay V1; các file thay đổi đã qua lint/format.

Artifact local được dẫn để kiểm tra lại nếu có trên máy:

```text
data/experiments/grounded-classifier-release2-20261215.json
data/experiments/airflow-collection-runtime-20261216.json
```

Không tự chạy lại helper pilot/rollout để “đọc kết quả”: một số helper gọi model, tạo job hoặc tiêu quota. Artifact local có thể gitignore và không tồn tại trên máy khác.

### Các việc chưa được chứng minh/hoàn thành

- Chưa có taxonomy và policy nhãn được giảng viên duyệt.
- Chưa có dataset nhãn chuẩn, split khóa, train/fine-tune và F1/ablation đáng tin cậy.
- Chưa có STT Groq thật theo cấu hình được ghi nhận gần nhất.
- Chưa chứng minh thu đủ bốn nền tảng hoặc toàn kho dữ liệu.
- Chưa có benchmark throughput/latency/resource/scale/HA để khẳng định vận hành lớn.
- Chưa có workflow duyệt nhãn sản phẩm hoàn chỉnh chỉ vì đã có trạng thái `needs_review`.
- Nhánh comment V2 mới có pipeline và giao diện; chưa có nhãn chuẩn/đánh giá chất lượng hoặc bảo đảm bao phủ comment của mọi nguồn.

Pilot cũ có 206 video metadata YouTube; cache tool/Drive từng có 1.820 bài duy nhất theo audit tháng 12. Đây là các kho/mốc khác nhau, chưa phải dataset nhãn chuẩn và không có nghĩa tất cả đã được nhập/đánh giá trong main. Không cộng các số này với 7 bài rollout thành một tập nghiệm thu.

## 17. Giá trị sản phẩm đang được thảo luận

Người dùng cảm thấy output hiện tại còn đơn giản, ví dụ chỉ thấy số bài và biểu đồ nhịp đăng; muốn hệ thống có giá trị thực tế rõ hơn.

Hướng AI đã đề xuất trong hội thoại, **chưa được yêu cầu triển khai đầy đủ**:

1. Hồ sơ chủ đề hiện tại dễ hiểu: creator tập trung lĩnh vực nào, dựa trên bao nhiêu bài và coverage ra sao.
2. So sánh hai khoảng thời gian: nhánh tăng/giảm/mới xuất hiện, có bài minh chứng.
3. Thông báo thay đổi đáng chú ý, có ngưỡng dữ liệu đủ và người dùng kiểm tra được.
4. Luồng duyệt/sửa nhãn để xử lý review và tạo dữ liệu đánh giá.

Giá trị hướng tới là giảm công đọc nhiều bài để theo dõi sự thay đổi nội dung creator. Không hứa các insight này đã tồn tại, không tự thêm sentiment/recommendation/chatbot dưới tên “insight”.

## 18. Comment: mở rộng API ngoài đã được người dùng yêu cầu triển khai

Ngày 16/12/2026, sau thảo luận nghiệp vụ, người dùng chốt **tái sử dụng gateway Claude hiện có**, tối đa **20 comment/bài/lượt, 10 request API/ngày**. Đây là phần bổ sung chưa được giảng viên duyệt, tách khỏi AI local chỉ phân loại bài/video. Không hiểu các đoạn thảo luận trước đó là trạng thái hiện hành “chưa triển khai”.

**Cập nhật 17/12/2026:** giới hạn hiện hành 100 bình luận cấp đầu/lượt, Claude → Groq → Ollama khi hàng đợi bài rảnh. Migration 011, quota và cấu hình key nằm trong [tài liệu vận hành](docs/29-comment-intelligence.md). Các số liệu và cấu hình dưới đây là mốc ngày 16/12.

Đã có `comment_source.py`, `comment_collector.py`, `comment_model.py`, `comment_store.py`, `comment_worker.py`, `comments_api.py`, `static/comments.html` và migration 010. Hai service `comment-collector`/`comment-worker` xử lý riêng; hai DAG `kol_comments_schedule`/`kol_comments_run` điều phối và theo dõi. Trang xem kết quả: `http://localhost:8000/comments`.

- Nguồn đầu tiên TikTok: lấy tối đa 20 comment gốc trang đầu theo thứ tự nền tảng; chưa lấy replies, không bảo đảm newest/ngẫu nhiên/đầy đủ. Có native comment ID, text và timestamp nguồn nếu có; không lưu username/avatar/profile ID của người bình luận, chưa nhận diện comment của creator (`is_creator=null`).
- Mỗi bài có khoảng nghỉ 6 giờ giữa các lượt lấy mẫu. Airflow cứ 5 phút chọn tối đa một bài đã được watch enabled thu vào main. Nhịp này độc lập lịch phát hiện bài mới.
- Gateway Messages-compatible, mặc định `claude-sonnet-4-6`, key riêng `.env.comments`, chỉ mount vào external worker. Model/digest local không được dùng cho nhánh này.
- Batch tối đa 5 comment, xử lý đối tượng → khía cạnh → sắc thái trong cùng request. Ngữ cảnh là text bài có sẵn, excerpt tối đa 6.000 ký tự có dấu vết; không gọi model local tạo ngữ cảnh. Không gửi native IDs, URL, username làm metadata; văn bản nguồn vẫn có thể chứa thông tin người viết tự nêu.
- Mỗi comment có analyzed/needs_review/insufficient_information. Ý kiến gồm target product/creator/content/other/unknown, aspect, sentiment positive/negative/neutral/mixed/unknown và quote trong chính comment.
- Guard JSON/schema/ref đầy đủ và quote đúng nguồn. Hết output budget/sai schema/quote là lỗi, không tận dụng JSON dở dang. Model API mạnh hơn vẫn có thể hiểu sai đối tượng/mỉa mai.
- Budget commit trước HTTP, tính UTC+7, kể cả timeout/lỗi. Không quá 10 attempts/ngày của nhánh này, không tự retry request có thể đã tính phí. Hết budget giữ chờ, không fallback Ollama. Số request không phải giới hạn tiền; key còn dùng ở tool ngoài thì lưu lượng đó không nằm trong cap của main.
- Cache batch theo comment revisions/context/provider/prompt/schema. Giữ lịch sử; profile chỉ lấy mẫu mới nhất cùng revision bài hiện hành, tách fingerprint model/prompt. Đếm comment và số bài riêng, không cộng vào `total_contents` hay cây chủ đề bài/video.

Đã thu mẫu **2 comment thật của một video** và xử lý thành công qua gateway bằng **1 request** trong pilot triển khai. Đây là bằng chứng chức năng, không phải nhãn được người duyệt hoặc benchmark chất lượng. Kết quả mang `llm_proposal`, `review_status=pending`.

Snapshot rollout 17:48 ngày 16/12: lịch Airflow đã mapped-trigger các lượt thật; 36 comment có kết quả (18 analyzed, 16 insufficient_information, 2 needs_review), 10 attempts gồm 9 thành công và 1 lỗi lịch sử được giữ lại. Batch lỗi có explicit retry tạo job mới thành công, không sửa lịch sử. Có nút Thử lại API trong quota; parser loại bỏ thinking blocks, chỉ validate JSON cuối. Nhãn trước/sau parser policy tách fingerprint. Các job mới sẽ chờ ngày sau khi hết cap. Full tests 214 passed/49 skipped, DB regression schema tạm 69 passed/1 skipped; không lấy đó làm F1. Profile bài gốc vẫn 7 ở snapshot, không cộng comment.

Không có intent/emotion, ranking creator hay cảnh báo khủng hoảng trong lần triển khai này. Diễn biến thảo luận theo thời gian, bộ nhãn aspect cố định, annotation review và đánh giá mô hình vẫn cần thiết kế/kiểm chứng tiếp. Comment là mẫu quan sát được, không đại diện toàn bộ khán giả và không chứng minh doanh số/nhân khẩu học. Một bài có 100 comment vẫn chỉ là **một bài của creator**.

Chi tiết vận hành, quota, retry và giới hạn: `docs/29-comment-intelligence.md`.

## 19. Kế hoạch đánh giá cần thực hiện

### AI

- Chốt taxonomy/codebook và policy đa nhãn/node cha trước test cuối.
- Nhãn người duyệt, xử lý bất đồng; giữ proposal API tách ground truth.
- Split train/dev/test khóa, nhóm media/cross-post/cắt lại; cân nhắc creator holdout.
- Micro/macro F1 theo tầng, nhãn kết thúc, exact path/set match.
- Hierarchical precision/recall/F1 bằng tập node mở rộng ancestor, bỏ root kỹ thuật.
- Báo coverage, review/abstention rate, false positives và support nhãn hiếm.
- Ablation cùng split: text → transcript → OCR → image → fusion; tách thiếu modality và nguồn.
- Taxonomy evolution đánh giá riêng, không cho dữ liệu test tác động cây rồi báo điểm như test cố định.

### Hệ thống

- Processing latency p50/p95 từ ingest đến kết quả API; collection freshness đo riêng.
- Throughput bài nhận/xử lý và job reprocess phải phân biệt.
- Kafka offset lag, AI backlog, tuổi request, lỗi/retry/DLQ.
- CPU/RAM/GPU, chi phí STT/OCR/model, cold/warm và thời gian từng bước.
- Replay có nhịp, burst, restart/recovery, revision/input đến muộn, idempotency và migration.
- Model/crawler giả chỉ chứng minh logic pipeline; benchmark thật phải ghi hardware/config/version và nguồn thực tế.

Không có bằng chứng ngưỡng F1/latency cụ thể đã được giảng viên yêu cầu; không biến con số minh họa thành tiêu chí môn học.

## 20. Vận hành và kiểm tra an toàn

Trên máy đã có cấu hình local, khởi động thường dùng:

```powershell
.\scripts\start.ps1
docker compose ps -a
```

Hoặc `docker compose up -d`. Chỉ build khi cần; không ghi đè `.env`/`.env.stt` bằng mẫu nếu file local đã có. `setup`, `models-v2`, `airflow-init` exit 0 là bình thường.

Kiểm tra đọc, không inference/crawl:

```text
GET http://localhost:8000/v2/pipeline/health
GET http://localhost:8000/v2/pipeline/automation/status
GET http://localhost:8002/ready
GET http://localhost:8080/api/v2/monitor/health
```

Kiểm tra code khi có thay đổi thích hợp:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
node scripts/check_dashboard.cjs
```

Test PostgreSQL cần dịch vụ thật và schema cách ly; harness `scripts/check_streaming.py` tạo/dọn schema riêng, tránh worker live lấy job synthetic. Không bật DB tests tùy tiện trên schema dùng chung. Sửa tài liệu không cần chạy stack/test lại chỉ để báo thành tích.

Dừng bằng `docker compose stop`; không dùng xóa volume/checkpoint như cách sửa mặc định. Không chạy host và container đồng thời trên cùng port/model/state. Có launcher host trong `scripts/local/` cho phát triển có chủ đích.

## 21. Quy tắc cho AI tiếp tục hỗ trợ

1. Trả lời bằng tiếng Việt, phân biệt rõ triển khai, kiểm chứng, giới hạn và đề xuất.
2. Kiểm tra `git status --short`, bảo toàn thay đổi có sẵn của người dùng.
3. Đọc module/test liên quan trước khi sửa; không tự chuyển toàn bộ V1 sang V2 như tác vụ phụ.
4. Không sửa migration đã áp dụng, không reset dữ liệu để xử lý lỗi thông thường.
5. Không bịa metadata/transcript/label hoặc biến pending thành ready để qua validator.
6. Không in/commit key, token, cookie, mật khẩu; không đọc credential ngoài nhu cầu tác vụ.
7. Không tự sửa cấu hình hệ thống/IDE/công cụ khác để chạy crawler/API.
8. Gọi model/crawl/STT/API có thể tốn tài nguyên/quota; giữ phạm vi được người dùng cho phép và budget phù hợp. Không tự chạy toàn kho để kiểm tra code.
9. Khi hành vi/runtime đổi, cập nhật `docs/PROJECT_CONTEXT.md` và tài liệu vận hành, kèm ngày và bằng chứng. Không ghi mọi hội thoại vào context.
10. Nhánh comment đã được người dùng cho phép theo phạm vi mục 18; không coi đó là phê duyệt của giảng viên hoặc tự mở rộng tiếp sang intent/emotion/recommendation ngoài yêu cầu.

## 22. Tài liệu nguồn để đào sâu khi có repository

- `AGENTS.md`: các quy tắc repo.
- `docs/PROJECT_CONTEXT.md`: trạng thái và bằng chứng theo ngày; một số phần dưới là lịch sử.
- `README.md`: runtime, cấu trúc, khởi động.
- `docs/01-project-proposal.md`, `02-requirements.md`, `06-evaluation-plan.md`: phạm vi/nghiệm thu/đánh giá.
- `docs/14-topic-taxonomy-v0.2.md`, `15-multimodal-system.md`: taxonomy và hợp đồng đa phương thức.
- `docs/16-ollama-served-ai.md` đến `19-v2-pipeline.md`: model, STT, evolution và pipeline.
- `docs/20-remote-ai-tailscale.md`: hướng remote model.
- `docs/21-creator-profiles.md` đến `24-tiktok-public-source.md`: profile, collector, streaming và TikTok.
- `docs/25-media-retention.md`, `26-dashboard-workspaces.md`, `27-grounded-topic-classification.md`: media, UI và evidence classifier.
- `docs/28-airflow-collection-scheduling.md`: lịch creator hiện do Airflow quản lý.
- `docs/29-comment-intelligence.md`: nhánh comment qua API ngoài, sampling, budget và profile riêng.

Các tài liệu thiết kế cũ có câu “chưa tích hợp” hoặc cách chạy host trước refactor. Cần đọc theo mốc thời gian và đối chiếu code/artifact mới hơn. Tài liệu độc lập này cung cấp bản đồ để tiếp tục trao đổi, không thay thế việc kiểm tra thực tế khi triển khai.
