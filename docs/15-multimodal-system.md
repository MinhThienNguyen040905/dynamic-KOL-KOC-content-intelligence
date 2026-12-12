# Hệ thống phân loại nội dung đa nền tảng, đa phương thức

**Cập nhật triển khai 11/12/2026:** đã có nhập Drive chính thức, materialize media,
audio segmentation/STT, OCR, LLM text/vision và chunking cấp bài; topic/checkpoint,
sink/profile/dashboard/reprocess và DAG V2 riêng. Xem [docs 19](19-v2-pipeline.md).
Những mô tả thành phần chưa có ở mốc 29/11 bên dưới là lịch sử, không phải trạng thái mới.

**Bổ sung 11/12/2026:** service V2 hỗ trợ [taxonomy tự mở rộng](18-automatic-taxonomy.md)
theo yêu cầu người dùng. Cây runtime riêng có version, guard, model review và rollback;
không thay draft gốc hoặc tích hợp Kafka/sink/profile V2. Chưa được giảng viên duyệt.

**Cập nhật 11/12/2026:** có [adapter STT Groq](17-speech-to-text.md) tại service AI
cổng 8002 và CLI cho video local ready, upload trực tiếp tối đa 24 MB, cache/provenance
và ghép transcript V2. Đã kiểm tra bằng mock, chưa gọi Groq thật; chưa có STT worker
streaming, tách/chia audio hoặc downloader. Các mô tả chưa có provider bên dưới là
mốc thiết kế cũ, không phủ nhận adapter mới.

**Cập nhật 10/12/2026:** đã thêm [service Ollama V2 độc lập](16-ollama-served-ai.md)
và client HTTP, baseline Llama text local. Các mô tả chưa có inference bên dưới ghi
trạng thái ngày 29/11; hiện đã có `/v2/analyze` ở service mới cổng 8002, chưa có ảnh,
STT/OCR provider hoặc V2 streaming/sink/profile. Mục tiêu đa phương thức vẫn chưa hoàn tất.

Cập nhật **29/11/2026** theo phạm vi nhóm đã thống nhất: video YouTube/TikTok; bài Facebook/Instagram có thể có chữ, nhiều ảnh và nhiều video. AI sản phẩm vẫn chỉ **phân loại chủ đề theo cây**. STT/OCR và bộ mã hóa là thành phần chuẩn bị/biểu diễn dữ liệu, không thêm tác vụ sentiment, ABSA hoặc brand extraction.

## Một nội dung gốc là một đơn vị phân loại

| Nguồn đầu vào | Text nguồn | Âm thanh | Hình ảnh đưa vào classifier |
| --- | --- | --- | --- |
| Video YouTube/TikTok | Title, description, caption nếu có | Model STT bên ngoài → transcript | Một thumbnail/ảnh bìa đại diện của video |
| Bài Facebook/Instagram chỉ có chữ | Text/caption | Không áp dụng | Không áp dụng |
| Bài kèm ảnh | Text/caption | Không áp dụng | Các ảnh đính kèm theo thứ tự |
| Bài kèm video | Text/caption | STT cho từng video | Thumbnail/ảnh bìa của từng video |
| Bài carousel nhiều ảnh/video | Text/caption chung | Transcript của từng video | Ảnh đính kèm và thumbnail của từng video |

Không tách các media thành bài độc lập để đếm profile. Có thể có nhiều request trích xuất cho một bài, nhưng chỉ có một kết quả phân loại cấp bài cho mỗi input/model/taxonomy version. Hai nền tảng có cùng native ID vẫn là hai nội dung nguồn; mapping cross-post là metadata riêng.

**Phạm vi hình ảnh video:** chỉ lấy thumbnail/ảnh bìa; không lấy chuỗi frame/keyframe và không dùng mô hình chuyển động video trong thiết kế hiện tại. Thiếu thumbnail phải ghi nhận, không âm thầm lấy frame khác. Audio cần nguồn truy cập đã kiểm chứng; URL video hoặc API key không đồng nghĩa có audio/file video.

## Luồng mục tiêu

```mermaid
flowchart TD
    Y[YouTube / TikTok] --> C[Collector theo nền tảng]
    F[Facebook / Instagram] --> C
    R[Replay dữ liệu đã lưu] --> K[Kafka raw]
    C --> K
    K --> S[Spark: kiểm tra và chuẩn hóa nội dung]
    S --> D[(Raw metadata và media storage)]
    S --> Q[Hàng đợi xử lý media]
    Q --> A[Worker audio và model STT bên ngoài]
    Q --> I[Worker ảnh và OCR]
    A --> J[Ghép artifact theo content revision]
    I --> J
    S --> J
    J --> P[Chuẩn bị text blocks và ảnh khả dụng]
    P --> M[Text encoder / image encoder / fusion / classifier theo cây]
    M --> V[Kiểm tra input version và đường dẫn taxonomy]
    V --> DB[(Kết quả canonical PostgreSQL)]
    DB --> API[API / profile chủ đề / dashboard]
    AF[Airflow: poll, backfill, offline workflow] -.-> C
    AF -.-> R
```

Đây là **kiến trúc mục tiêu**, không phải mọi ô đã chạy. Spark không gọi STT lâu trong từng dòng; worker xử lý media riêng. Kafka mang metadata, URI và thông báo trạng thái, không mang bytes video/audio/ảnh lớn. Archive/media được lưu ngoài broker.

## Các thành phần model

1. **STT có sẵn:** nhận âm thanh, trả transcript; lưu provider, phiên bản, checksum đầu vào, ngôn ngữ và trạng thái. Chưa chọn nhà cung cấp hoặc tự động gọi dịch vụ có phí trong code hiện tại.
2. **OCR có sẵn:** đọc chữ trên thumbnail/ảnh đính kèm; lưu provenance riêng. OCR không thay toàn bộ thông tin ảnh.
3. **Text encoder:** biểu diễn title/description/caption/text và transcript/OCR. Giữ nguồn trường, media ID; không trộn tất cả thành một chuỗi không truy vết được.
4. **Image encoder:** biểu diễn ảnh đính kèm và thumbnail. Vai trò ảnh và liên kết đến video được giữ để ghép đúng với transcript.
5. **Fusion và classifier chủ đề phân cấp:** kết hợp đặc trưng text/ảnh và mask nguồn thiếu, dự đoán một/nhiều đường dẫn hợp lệ trong taxonomy.

Chưa chốt pretrained encoder, phương pháp pooling, fusion, loss, fine-tune hay cấu trúc classifier theo tầng. Cần so sánh trên dữ liệu gán nhãn. Baseline text-only là cấu hình đối chứng của bài toán đa phương thức, không phải giới hạn đầu vào sản phẩm.

Transcript dài cần chia đoạn có ID, thứ tự và mốc thời gian khi provider cung cấp, rồi tổng hợp ở cấp nội dung. Nhiều ảnh cần tổng hợp theo bài và giữ thứ tự, không đếm mỗi ảnh như một bài. **Code chuẩn bị hiện giữ nguyên text, chưa chunk/truncate hoặc tính embedding/pooling.** Giới hạn token/ảnh và chiến lược chọn đoạn phải được chọn trên dev, ghi version và báo tỷ lệ input bị lược.

## Hợp đồng V2 đã có trong code

`projects/kol_content_intelligence/src/kol/multimodal.py` cung cấp:

| Kiểu | Ý nghĩa |
| --- | --- |
| `ContentRecord` | Schema `2`; source, native ID, creator ID, source revision, ngày xuất bản/quan sát, loại post/video, text và danh sách media |
| `MediaAsset` | ID trong bài, image/video, attachment/thumbnail, thứ tự, parent video, URI nguồn/storage, checksum và trạng thái |
| `ExtractedText` | Transcript hoặc OCR gắn media; text, provider/model version, input checksum, ngôn ngữ và trạng thái |
| `PreparationRequest` | Một nội dung cùng các extraction hiện hành của nó |
| `PreparedInput` | Text blocks và URI ảnh sẵn sàng, modality states, provenance và input version |
| `TopicAnalysis` | Content key, input/model/taxonomy version, trạng thái, các đường dẫn và modalities thực sự dùng |

`ContentRecord` là bản ghi chuẩn hóa nội dung, **chưa phải envelope Kafka V2 hoàn chỉnh**. Khi nối streaming cần bổ sung run/mode, version sự kiện và thời gian ingest trong envelope; hiện chỉ pipeline Kafka V1 có các trường này.

Source của V2 chấp nhận `youtube`, `tiktok`, `facebook`, `instagram`, `synthetic`. `data_origin=synthetic` đánh dấu fixture kể cả khi mô phỏng một nền tảng thật. Một video độc lập phải có đúng một video attachment; một post được chứa nhiều image/video attachment, hoặc chỉ có text. Thumbnail phải là image có `parent_media_id` trỏ tới video cùng bài. Chỉ chọn một ảnh đại diện cho mỗi video; attachment có ID và vị trí duy nhất.

Trạng thái từng asset/extraction: `pending`, `ready`, `unavailable`, `failed`. Asset `ready` phải có storage URI và SHA-256. URL mới phát hiện chỉ là `pending`. Extraction `ready` cần provider, model version và checksum bytes ảnh/video nguồn; khi asset có checksum thì phải trùng. Adapter STT tương lai cần giữ checksum video nguồn riêng với checksum audio trích xuất nếu có.

Transcript chỉ gắn video; OCR chỉ gắn image. Không có provider thật thì không tạo transcript/OCR giả, ngoài các fixture tổng hợp được đánh dấu rõ. Text rỗng với status ready có thể biểu diễn không tìm được lời nói/chữ; modality đó không được đưa vào `available_modalities`.

Khóa và version:

- `content_key = SHA256(source, source_id)`: một bài nguồn, độc lập số media, creator metadata và số lần thử.
- `source_revision`: collector cấp từ revision gốc hoặc fingerprint nội dung nguồn; cần đổi khi nội dung nguồn đổi.
- `input_version`: hash biểu diễn đã chuẩn bị, gồm source revision, text blocks, ảnh khả dụng, trạng thái và extraction/model version. Artifact đến muộn hoặc extractor đổi tạo input version mới; quan sát lại cùng input không tạo version mới.
- `model_version` và taxonomy ID/version nằm ở kết quả, không trộn với extractor version.

Chuẩn bị không dùng creator ID/URL bài như đặc trưng chủ đề. `PreparedInput` vẫn có ID nguồn để liên kết dữ liệu; classifier chỉ nhận các feature được chọn, không suy nhãn từ ID. Source text có thể chứa tên kênh/footer tự nhiên; cần chính sách chuẩn hóa riêng và đánh giá creator holdout.

## Chạy thử phần đã triển khai

Không cần API key, Docker, STT hoặc GPU cho ví dụ tổng hợp:

```powershell
./.venv/Scripts/python.exe -m kol.multimodal `
  --file data/samples/multimodal-v2.jsonl `
  --output data/normalized/multimodal-demo-v2.jsonl
```

File đầu ra phải chưa tồn tại. Sáu mẫu mô phỏng video hai nền tảng, post text-only, album ảnh, bài ảnh/video hỗn hợp và bài không caption. URL `example.invalid` và transcript fixture là dữ liệu tổng hợp, không phải media đã tải hoặc output model thật. Lệnh chỉ chuẩn bị 6 input, không dự đoán chủ đề.

API/AI service sau khi cập nhật image có các endpoint không cần database:

| Endpoint | Chức năng |
| --- | --- |
| `GET /v2/capabilities` | Liệt kê đã triển khai/chưa triển khai |
| `GET /v2/taxonomy` | Cây draft-0.2 đóng gói cùng Python package |
| `POST /v2/prepare` | Body `PreparationRequest`; chuẩn bị input và báo modalities thiếu |
| `POST /v2/validate-analysis` | Body `{request, analysis}`; kiểm tra kết quả khớp input và cây, trả các node đóng góp duy nhất |

`validate-analysis` chỉ kiểm tra hợp đồng, **không chứng minh nhãn đúng**, không chạy inference, không lưu database, không cập nhật profile. Từ 10/12 có inference text V2 tại service Ollama riêng cổng 8002; các endpoint chuẩn bị ở API/AI V1 không tự gọi service này. Kết quả phải có paths khi `classified`; các trạng thái từ chối không mang paths cuối. `used_modalities` phải tồn tại trong input; path không chứa root kỹ thuật, không node lạ/sai cha, không duplicate hoặc đường dẫn cha dư thừa. Taxonomy draft được dùng kiểm tra cấu trúc, không được xem như đã phê duyệt.

JSON taxonomy gốc nằm trong `data/taxonomies/`; bản mirror trong `projects/kol_content_intelligence/src/kol/taxonomies/` phục vụ wheel/container. Test kiểm tra hai bản giống nhau. Khi sửa cây phải cập nhật cả hai cùng phiên bản.

## Collector và tương thích với prototype

Collector YouTube `kol.pilot` vẫn lưu `content.jsonl` V1 để replay cũ hoạt động. Những lượt thu **mới sau cập nhật này** còn có `multimodal.jsonl` V2: video reference và thumbnail tốt nhất hiện có theo thứ tự maxres/standard/high/medium/default. Manifest ghi count/checksum sidecar. Không tải ảnh/audio/video và không gọi STT/OCR. Pilot 206 video đã thu trước cập nhật vẫn giữ nguyên, chưa tự có sidecar mới.

TikTok/Facebook/Instagram đã có schema và fixture, **chưa có collector thật**. Chưa xác nhận quyền truy cập/download từng loại media; không suy từ YouTube rằng các nguồn khác dùng được cùng một cách.

`kol.replay`, Spark, worker, `/analyze`, database/profile/dashboard và DAG hiện vẫn là prototype V1 `rules-v1`. Reader replay từ chối V2 để tránh đưa hợp đồng mới vào sink cũ. Dùng `kol.multimodal` cho V2. Không sửa migration/checkpoint cũ để giả lập đã chuyển hệ thống. Khả năng V2 hiện kiểm chứng bằng CLI và HTTP test, chưa phải end-to-end streaming.

## Dữ liệu thiếu, kết quả đến muộn và profile mục tiêu

Không bắt mọi bài có đủ bốn modality. Có thể phân loại text-only/image-only khi model được huấn luyện và kiểm chứng cho cấu hình đó; khi không đủ chứng cứ thì `insufficient_information`. URL thumbnail không được coi là ảnh đã xử lý; caption mơ hồ không tự là nhãn lifestyle.

Kế hoạch streaming: ghép artifact theo content key/source revision/media ID, áp dụng deadline có cấu hình; hết thời hạn thì chạy với nguồn khả dụng hoặc giữ chờ theo chính sách. Lỗi kỹ thuật STT/OCR có retry giới hạn và DLQ riêng, không giả thành “ngoài taxonomy”. Khi transcript/ảnh đến muộn, tạo input version mới và thay kết quả canonical theo revision hiện hành. Kết quả cũ không được cộng thêm hoặc ghi đè revision mới. Đây là chính sách mục tiêu, chưa có V2 sink thực thi.

Profile chỉ tính một bài tối đa một lần ở mỗi node, kể cả nhiều ảnh/video hoặc nhiều đường dẫn chung tổ tiên. Không cộng chung taxonomy/model version chưa được chọn. Platform/account mapping về một KOL phải có căn cứ; không tự gộp hai tài khoản cùng tên.

## Đánh giá và thứ tự triển khai

Trên cùng split và tập test, so sánh: metadata text → thêm transcript → thêm OCR → thêm đặc trưng ảnh → kết hợp đầy đủ. Với image-only/text-only, báo riêng coverage; không chỉ đánh giá trên phần giao có đủ tất cả nguồn rồi tuyên bố kết quả toàn hệ thống. Đo theo nền tảng, loại bài, số ảnh/video, độ dài transcript và trạng thái thiếu. Báo chi phí/latency download, STT, OCR, encoder và classifier riêng.

Ưu tiên tiếp theo:

1. Xác minh nguồn truy cập audio/thumbnail/ảnh; lấy một bộ media nhỏ có provenance thật, trước khi chọn và tích hợp STT/OCR provider.
2. Chốt codebook nhãn trên nội dung thực sự quan sát được, nhóm cross-post/tập tổng hợp/cắt lại trước chia tập.
3. Làm baseline text-only và transcript; chọn image encoder/fusion và kiểm chứng lợi ích trên cùng test.
4. Nối media worker, completion policy, V2 Kafka envelope và result sink có idempotency; thêm migration mới và checkpoint/version riêng khi cần.
5. Chuyển API/profile/dashboard/sensor Airflow sang content-level counts, modalities và taxonomy version; đo tải và kiểm tra phục hồi.

Thiết kế đa phương thức không làm taxonomy v0.2 tự được duyệt, không biến pilot metadata thành dataset đa phương thức đã gán nhãn và không đòi huấn luyện tất cả 196 lá ngay từ đầu.

## Kiểm chứng trong lượt cập nhật 29/11/2026

- 45 test đạt; 3 test PostgreSQL bỏ qua vì không bật `RUN_DB_TESTS`. Các ca mới kiểm tra bốn nền tảng, bài nhiều media, text-only/image-only, nguồn thiếu, checksum/provenance, input version, path sai cây và HTTP V2.
- Lint và format đạt. Build wheel thành công; import trực tiếp từ wheel và load đủ 280 node gồm root. Application API/OpenAPI V2 hoạt động bằng TestClient không cần database.
- CLI chuẩn bị được 6 input fixture tổng hợp, không chạy inference.
- Thu thử một video YouTube thật vào `data/raw/youtube-v2-check-01/`: có video + thumbnail reference pending, sidecar checksum/revision audit đạt; CLI chuẩn bị được input. Chưa tải media, chưa có transcript/OCR thật.
- Chưa chạy lại toàn bộ stack Docker hoặc database migration; không có thay đổi SQL/checkpoint trong lượt này. Chưa đánh giá chất lượng model hoặc hiệu năng đa phương thức.
