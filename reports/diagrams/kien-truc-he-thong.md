# Kiến trúc hệ thống KOL/KOC — đối chiếu code ngày 18/12/2026

Sơ đồ mô tả kiến trúc V2 trong code và Docker Compose, không xác nhận mọi dịch vụ hiện đang chạy. Đường liền là đường đi dữ liệu hoặc các bước xử lý; đường đứt là điều khiển, cấu hình hoặc truy vấn hỗ trợ. Các khối PostgreSQL trong sơ đồ đầu là những nhóm bảng trong cùng cơ sở dữ liệu ứng dụng, không phải các máy chủ riêng.

## 1. Luồng bài đăng từ nguồn đến giao diện

```mermaid
flowchart TB
  subgraph INPUT["1. Nguồn và tiếp nhận bài"]
    SOCIAL["Nền tảng mạng xã hội"] --> TOOL["Công cụ thu thập bên ngoài repo"]
    TOOL --> COLLECT["Collector: nhận từng bài qua checkpoint"]
    DRIVE[("Google Drive: dữ liệu đã thu")]
    DRIVE --> IMPORT["Nhập một lượt dữ liệu Drive"]
    DRIVE --> SIM["Giả lập: gửi từng bài theo nhịp<br/>Tạm dừng / tiếp tục / dừng"]
    SIM -.-> CURSOR[("PostgreSQL: lưu vị trí đã gửi")]
    COLLECT --> RAW[("PostgreSQL: hàng chờ phát bài gốc<br/>Giữ nguồn, checksum và phiên bản bài")]
    IMPORT --> RAW
    SIM --> RAW
  end

  subgraph STREAM["2. Chuyển và xếp hàng công việc"]
    RAW --> PUB["outbox-v2: phát sự kiện đang chờ"]
    PUB --> KRAW["Kafka: content.v2.raw"]
    KRAW --> NORMAL["Spark: kiểm tra và chuẩn hóa bài"]
    NORMAL --> JOB[("PostgreSQL: công việc + hàng chờ yêu cầu")]
    JOB --> PUBREQ["Phát yêu cầu đang chờ"]
    PUBREQ --> KREQ["Kafka: ai.v2.requests"]
    KREQ --> WORKER["worker-v2: nhận quyền xử lý bài<br/>Ghi trạng thái và duy trì tiến độ"]
    WORKER -.-> JOB
    NORMAL --> ARCHIVE[("Lưu bản gốc và checkpoint Spark")]
  end

  subgraph PROCESS["3. Chuẩn bị dữ liệu và phân tích"]
    WORKER --> MEDIA["Tải / kiểm tra ảnh, video<br/>Giữ đúng trạng thái dữ liệu thiếu"]
    MEDIA --> PREP["Chuẩn bị chữ, ảnh bìa<br/>Đọc chữ trong ảnh / chuyển lời nói nếu bật"]
    PREP --> AI["Dịch vụ AI: chọn chủ đề<br/>Xem chi tiết ở sơ đồ 2"]
    AI --> RESULT[("PostgreSQL: hàng chờ phát kết quả")]
    WORKER -. "Lỗi xử lý" .-> ERROR[("Trạng thái lỗi công việc")]
  end

  subgraph OUTPUT["4. Lưu kết quả và cập nhật hồ sơ"]
    RESULT --> PUBRESULT["Phát kết quả đang chờ"]
    PUBRESULT --> KRESULT["Kafka: ai.v2.results"]
    KRESULT --> SINK["Spark: kiểm tra và ghi kết quả"]
    SINK --> CANON[("PostgreSQL: kết quả hiện hành<br/>Lịch sử và bằng chứng phân loại")]
    CANON --> PROFILE[("Đóng góp chủ đề + thống kê theo ngày<br/>Mỗi bài / chủ đề tính tối đa một lần")]
    CANON --> API["FastAPI: cung cấp dữ liệu cho giao diện"]
    PROFILE --> API
    API --> UI["Giao diện: tiến độ, bài đăng<br/>Hồ sơ người sáng tạo và chủ đề"]
    NORMAL -. "Sự kiện không hợp lệ" .-> DLQ["Kafka: pipeline.v2.dlq<br/>Lưu sự kiện lỗi để kiểm tra"]
    SINK -. "Sự kiện không hợp lệ" .-> DLQ
  end

  UI -. "Chọn nguồn / nhập Drive / điều khiển giả lập" .-> CONTROL["API điều khiển"]
  CONTROL -.-> IMPORT
  CONTROL -.-> SIM
  CONTROL -. "Đăng ký nguồn theo dõi" .-> WATCH[("Nguồn theo dõi và lịch thu")]
  WATCH -. "Qua Airflow và hàng đợi thu" .-> COLLECT

  classDef store fill:#E8F2EB,stroke:#277A60,color:#173B36;
  classDef service fill:#F5F7F3,stroke:#78968A,color:#173B36;
  classDef focus fill:#173B36,stroke:#173B36,color:#FFFFFF;
  classDef warning fill:#FFF3D8,stroke:#B38A39,color:#624B1E;
  class RAW,JOB,RESULT,CANON,PROFILE,CURSOR,ARCHIVE,WATCH store;
  class AI,UI focus;
  class DLQ,ERROR warning;
```

Hàng chờ phát sự kiện (outbox) giữ sự kiện trong PostgreSQL trước khi gửi Kafka. Service `outbox-v2` phát các loại sự kiện này; Spark/worker cũng có cơ chế phát bổ trợ. Vì vậy sơ đồ tách các bước phát cho dễ theo dõi, không hàm ý mỗi khối là một container riêng.

Hai luồng Spark đọc bài gốc và đọc kết quả có checkpoint riêng, nhịp xử lý cấu hình 5 giây. Kafka chuyển thông tin và tham chiếu bài, không phải nơi lưu toàn bộ tệp video. Ảnh/video nằm ở nguồn và vùng lưu/cache media. Có nhánh lưu trữ media theo chính sách qua `media-archive`, không phải bước bắt buộc trước khi AI chạy.

## 2. Bên trong phần phân tích AI

```mermaid
flowchart TB
  POST["Một bài gốc: nội dung chữ + ảnh/video"] --> VERIFY["Kiểm tra tệp, checksum và dữ liệu sẵn có"]
  VERIFY --> TEXT["Chữ của bài: tiêu đề, mô tả, chú thích"]
  VERIFY --> IMAGE["Ảnh đính kèm / một ảnh bìa video"]
  VERIFY --> AUDIO["Âm thanh video, nếu bật chuyển lời nói"]
  AUDIO --> STT["Dịch vụ chuyển lời nói thành chữ<br/>Chỉ gọi khi đã cấu hình"]
  IMAGE -. "Nếu bật đọc chữ trong ảnh" .-> OCR["Qwen3-VL: lấy chữ trong ảnh"]
  TEXT --> PACK["Gom các nguồn của cùng một bài"]
  IMAGE --> PACK
  STT --> PACK
  OCR --> PACK
  PACK --> HASIMAGE{"Có ảnh được cung cấp cho AI?"}
  HASIMAGE -- "Có" --> QWEN["Qwen3-VL 2B<br/>Đọc chữ và ảnh"]
  HASIMAGE -- "Không" --> LLAMA["Llama 3.2 3B<br/>Đọc văn bản"]
  OLLAMA["Ollama: công cụ chạy model"] -.-> QWEN
  OLLAMA -.-> LLAMA
  QWEN --> ROUTE["Bước 1: chọn nhóm chủ đề lớn"]
  LLAMA --> ROUTE
  TREE[("Cây chủ đề theo phiên bản<br/>Bản gốc draft-0.2 chưa được duyệt")]
  TREE -.-> ROUTE
  ROUTE --> REFINE["Bước 2: xét chủ đề chi tiết trong nhóm đã chọn<br/>Có thể dừng ở chủ đề rộng khi đủ căn cứ"]
  TREE -.-> REFINE
  REFINE --> GUARD["Kiểm tra chủ đề hợp lệ và căn cứ nguồn<br/>Đối chiếu trích dẫn chữ với nội dung đã đưa vào"]
  GUARD --> FINAL["Kết quả: có chủ đề / cần xem lại<br/>thiếu thông tin / ngoài cây chủ đề"]
  FINAL --> SAVE["Lưu trạng thái, căn cứ và phiên bản<br/>Chuyển về luồng lưu kết quả ở sơ đồ 1"]
  FINAL -. "Nhánh mở rộng khi được bật" .-> EVO["Thử nghiệm mở rộng cây chủ đề<br/>Gom bằng chứng → đề xuất → kiểm tra → model rà soát"]
  EVO -. "Tạo phiên bản mới nếu qua điều kiện" .-> TREE
  TREE -. "Phiên bản thay đổi" .-> REPROCESS["Xếp lại các bài cần phân loại<br/>Giữ lịch sử, thay đóng góp hiện hành"]
```

Qwen và Llama là hai lựa chọn theo đầu vào, không phải bài nào cũng lần lượt chạy qua cả hai. OCR và chuyển lời nói có thể tắt. Khi thiếu nguồn, hệ thống giữ trạng thái thiếu, không tự tạo nội dung để bù. Video không được tách thành chuỗi khung hình. Model có sẵn, chưa phải model do nhóm tự huấn luyện. Kiểm tra cấu trúc và trích dẫn không chứng minh nhãn AI chính xác.

Nhánh mở rộng cây chủ đề là thử nghiệm được người dùng yêu cầu, chưa được giảng viên duyệt. Kích hoạt cây mới không đồng nghĩa có phê duyệt của con người. Kết quả một bài giữ snapshot cố định trong suốt lần phân tích.

## 3. Điều phối lịch và theo dõi bằng Airflow

```mermaid
flowchart TB
  USER["Người dùng đặt nguồn theo dõi trên giao diện"] --> WATCH[("PostgreSQL ứng dụng<br/>Chu kỳ và lần thu tiếp theo")]
  DAGFILES["Các file quy trình trong dags/"] --> PARSER["Airflow DAG processor<br/>Đọc các quy trình"]
  PARSER --> SCHED["Airflow scheduler<br/>Lên lịch công việc"]
  SCHED --> REDIS["Redis: chuyển task Airflow"]
  REDIS --> CELERY["Airflow Celery worker<br/>Thực thi task"]
  AFDB[("PostgreSQL riêng của Airflow<br/>Lịch sử và trạng thái task")]
  SCHED -.-> AFDB
  CELERY -.-> AFDB
  AFUI["Giao diện / API Airflow"] -.-> AFDB
  TRIGGER["Airflow triggerer<br/>Hỗ trợ task chờ kiểu deferred"] -.-> AFDB
  CELERY --> DISPATCH["Mỗi phút: kiểm tra nguồn đến hạn<br/>kol_collection_schedule"]
  DISPATCH --> API["API ứng dụng: tạo lượt thu đến hạn"]
  WATCH -.-> API
  API --> TASK[("PostgreSQL ứng dụng: hàng đợi lượt thu")]
  TASK --> COLLECT["Collector nhận lượt và chạy công cụ thu"]
  COLLECT --> PIPE["Bàn giao từng bài cho luồng ở sơ đồ 1"]
  DISPATCH --> MONITOR["kol_collection_run<br/>Theo dõi lượt thu và kết quả hồ sơ"]
  MONITOR -. "Đọc tiến độ qua API" .-> API
  CELERY --> DRIVE["kol_v2_pipeline<br/>Theo dõi lượt nhập Drive khi được yêu cầu"]
  DRIVE -.-> API
  CELERY --> HEALTH["kol_system_check<br/>Kiểm tra kết nối và khả năng sẵn sàng"]
```

Kiểm tra lịch mỗi phút không có nghĩa là thu bài mỗi phút. Nguồn thử đã cấu hình 6 giờ/lượt, tối đa 10 bài/lượt, có thể thay đổi. Airflow theo dõi tiến độ, không trực tiếp chạy model cho từng bài. Cảm biến của quy trình thu dùng `reschedule`; không nên hiểu chúng dùng triggerer chỉ vì stack có service này. Chế độ giả lập liên tục là service riêng, không tạo một Airflow run cho mỗi bài.

## 4. Lựa chọn model train bổ sung ngày 19/12/2026

Kiến trúc Ollama ở các sơ đồ trên vẫn là mặc định. Đã thêm adapter để kết nối classifier văn bản đã train; hiện chưa có checkpoint hoặc predictor thật. Lựa chọn lưu theo từng job, không phải công tắc đổi toàn hệ thống.

```mermaid
flowchart TB
  POLICY["Lựa chọn đã lưu theo job"] --> CHOICE{"Chế độ phân tích"}
  CHOICE -- "Mặc định: hiện tại" --> CURRENT["Luồng Ollama hiện có<br/>Llama / Qwen theo đầu vào"]
  CHOICE -- "Model đã train" --> TEXT["Chữ của bài + OCR + bản chép lời<br/>Không gửi ảnh trực tiếp"]
  TEXT --> ADAPTER["Adapter kiểm tra giới hạn đầu vào"]
  ADAPTER --> TRAINED["Predictor dùng checkpoint đã train<br/>Chưa được cung cấp"]
  TRAINED --> VALIDATE["Kiểm tra đúng bài, cây, nhãn và phiên bản"]
  VALIDATE -- "Kết quả hợp lệ, kể cả cần xem lại" --> SAVE["Luồng lưu kết quả và profile hiện có"]
  ADAPTER -. "Không sẵn sàng" .-> FALLBACK{"Cho phép dự phòng?"}
  VALIDATE -. "Lỗi / không tương thích" .-> FALLBACK
  TRAINED -. "Lỗi / quá thời gian" .-> FALLBACK
  FALLBACK -- "Có" --> CURRENT
  FALLBACK -- "Không" --> ERROR["Báo lỗi rõ ràng"]
  CURRENT --> SAVE
  SAVE --> AUDIT["Lưu model thực sự đã dùng<br/>và lý do dự phòng nếu có"]
```

Model trained chưa được dạy nhánh mới không tự hiểu nhánh đó. Hợp đồng yêu cầu cây của checkpoint trùng phiên bản/checksum. Xem [hướng dẫn kết nối](../../docs/30-trained-classifier.md). Thay đổi này chưa được triển khai lên stack thật ở thời điểm viết tài liệu.

## Phạm vi và ranh giới dữ liệu

- Bình luận tạm ngưng: `COMMENTS_ENABLED=0`, service thuộc profile `comments`, hai DAG bình luận pause. Không trộn kết quả bình luận vào hồ sơ chủ đề bài đăng.
- V1 giữ riêng trong profile `legacy`; sơ đồ này mô tả V2, không đưa dữ liệu V2 vào topic/checkpoint V1.
- Một bài gốc là một đơn vị. Profile dùng kết quả hiện hành, không cộng đồng thời kết quả cũ/mới hoặc trộn phiên bản tùy tiện.
- Giao hàng có thể lặp; khóa bài, revision và ghi kết quả chống trùng bảo vệ dữ liệu. Không tuyên bố exactly-once trên toàn hệ thống.

## Nguồn đối chiếu

- `docker-compose.yaml`
- `docs/19-v2-pipeline.md`
- `docs/23-streaming-handoff.md`
- `docs/28-airflow-collection-scheduling.md`
- `docs/18-automatic-taxonomy.md`
- `projects/kol_content_intelligence/src/kol/v2_streaming.py`
- `projects/kol_content_intelligence/src/kol/v2_worker.py`
- `projects/kol_content_intelligence/src/kol/v2_store.py`
- `projects/kol_content_intelligence/src/kol/media_pipeline.py`
- `projects/kol_content_intelligence/src/kol/ollama_service.py`
