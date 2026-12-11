# AI tự mở rộng cây chủ đề

**Cập nhật tích hợp 11/12/2026:** worker V2 đã có reconciliation theo model/prompt/
taxonomy release, tự enqueue phân loại lại theo batch, canonical PostgreSQL và
profile/dashboard theo version. Request kích hoạt nhánh vẫn giữ analysis theo cây cũ;
các bài lịch sử được đưa qua hàng đợi riêng, không cộng cả kết quả cũ/mới.
Xem [docs 19](19-v2-pipeline.md). Các mô tả chưa backfill/profile ở mốc ban đầu bên dưới
đã được thay bằng chức năng V2 mới, trong giới hạn batch và cấu hình worker.

Cập nhật **11/12/2026** theo yêu cầu trực tiếp của người dùng: cho AI tự thêm nhánh
và kích hoạt cây mới, không cần người duyệt từng lần. Đây là phạm vi nhóm/người dùng
bổ sung, **chưa được giảng viên xác nhận**. Cây gốc `draft-0.2` và hai bản mirror
không bị sửa, không đổi thành approved. Code: `projects/kol_content_intelligence/src/kol/taxonomy_evolution.py`.

## Luồng tự động trên service V2

`/v2/analyze` phân loại theo một snapshot cố định. Khi bật mở rộng, service ghi nhận
kết quả của bài collected và thực hiện:

1. Gom bài `out_of_taxonomy` có text/transcript/OCR, tối thiểu **3 content khác nhau**
   từ **2 tài khoản creator nguồn**. Không nhận synthetic, insufficient_information,
   needs_review hay lỗi inference. Một source content chỉ giữ input được quan sát
   gần nhất; gửi lại input/status cũ không tăng support. Text trùng chính xác sau
   chuẩn hóa Unicode/chữ hoa/khoảng trắng không tăng support.
2. Lấy tối đa 8 bài trong 200 bài pending gần nhất, tổng text tối đa 6.000 byte UTF-8.
   Bài quá dài không bị cắt để qua ngưỡng. Chưa có semantic clustering, nhận diện
   bản cắt lại hoặc mapping tài khoản xuyên nền tảng; bộ chọn hiện ưu tiên bài mới.
3. Gọi Ollama đề xuất tối đa một node: cha, slug, tên tiếng Việt, định nghĩa
   thuộc/không thuộc, lý do còn thiếu và trích dẫn nguyên văn từng bài hỗ trợ.
4. Kiểm tra xác định: cha tồn tại và khác root, node ID/tên không trùng, độ sâu tối
   đa 4, đủ bài/creator, quote nằm trong block nguồn, tối đa 32 node mới trên nhánh
   phiên bản hiện hành. AI không được đổi cha, sửa/xóa/gộp node cũ hoặc thêm lĩnh vực
   cấp 1. Chỉ các bài được trích dẫn mới được tính làm support.
5. Gọi model **lần riêng thứ hai, cùng model cấu hình**, yêu cầu kiểm tra độc lập
   ngữ nghĩa với toàn cây. Nếu approve, transaction kiểm tra lại phiên bản hiện hành,
   trạng thái pause và input version/support, rồi lưu snapshot và đổi active pointer.
   Đây không phải hai model độc lập hay bảo đảm nhánh mới đúng về ngữ nghĩa.
6. **Các request phân loại tiếp theo dùng cây mới tự động.** Request vừa kích hoạt
   nhánh giữ kết quả theo cây cũ; response có `evolution.status=activated` và version
   mới. Không giả như bài đó đã được phân loại lại. Muốn phân loại lại, gửi lại bài
   qua `/v2/analyze`. Chưa có hàng đợi backfill hoặc profile V2 để cập nhật lịch sử.

Snapshot có version `auto-<SHA256 release>`, status `experimental_auto`, approval
vẫn `pending`, lưu parent version, proposal, evidence content/input version, model
digest, hash prompt/schema/tham số và review. Nhãn bài vẫn pending review; một cây
được kích hoạt tự động không biến nhãn thành ground truth.

## Bật và vận hành

Script hiện bật tự mở rộng mặc định, chỉ thay biến môi trường process:

```powershell
.\scripts\local\start-ai-service.ps1
# Tắt cơ chế và dùng lại cây gốc đóng gói:
.\scripts\local\start-ai-service.ps1 -DisableAutoExpansion
```

Nếu chạy uvicorn trực tiếp, phải đặt `TAXONOMY_AUTO_EXPAND=1`. Mặc định factory không
bật cơ chế nếu thiếu biến này, để API/test/consumer cũ không tự tạo state hoặc dùng
cây runtime ngoài ý muốn. Khi tắt, lịch sử runtime vẫn được giữ trên đĩa; service
đang tắt cơ chế không resolve các version runtime đó.

| Biến process | Mặc định |
| --- | --- |
| `TAXONOMY_AUTO_EXPAND` | `0` nếu chạy trực tiếp; script đặt `1` |
| `TAXONOMY_STATE_PATH` | `data/taxonomy-runtime/state.sqlite3` |
| `TAXONOMY_MIN_CONTENTS` | `3`, không cho thấp hơn 3 |
| `TAXONOMY_MIN_CREATORS` | `2`, không cho thấp hơn 2 |

SQLite là registry local riêng, không phải sink PostgreSQL V2. State nằm ngoài Git
và Docker build; chứa snapshot request của input hỗ trợ (revision/timestamps/media/
extractor provenance), text đã chuẩn bị, quote và lịch sử. Không sao chép bytes media.
Giữ quyền truy cập
như raw data. Khi chuyển máy, chuyển cả state bằng SQLite backup hoặc sao chép lúc
service đã dừng. Không xóa state để xử lý lỗi; bản gốc và snapshot cũ cần cho tái lập.

API chỉ dành cho service local 8002, hiện chưa có xác thực ứng dụng:

| Endpoint | Chức năng |
| --- | --- |
| `GET /v2/taxonomy` | Snapshot hiện hành |
| `GET /v2/taxonomy?version=...` | Snapshot bất biến cụ thể; version lạ trả 404 |
| `GET /v2/taxonomy/evolution` | Cấu hình, số pending, trạng thái pause và 50 sự kiện gần nhất |
| `POST /v2/taxonomy/rollback` | Body `{"version":"draft-0.2"}` hoặc version đã lưu; đổi pointer và pause tự động |
| `POST /v2/taxonomy/resume` | Bỏ pause sau khi đã kiểm tra nguyên nhân quay lui |

Rollback không xóa snapshot, evidence hoặc kết quả cũ. Pause được giữ qua restart.
`/v2/validate-analysis` resolve đúng version của kết quả, kể cả sau rollback. HTTP
client `kol.inference_client` lấy snapshot theo version từ service khi không có trong
cây đóng gói, kiểm tra đường dẫn/input, không thay cây mặc định của process khác.

## Giới hạn, lỗi và chi phí

- Một `/v2/analyze` gọi classifier một lần, thêm tối đa **2 lần Ollama** cho mở rộng.
  Mỗi lần dùng slot model hiện có, timeout 300 giây, không retry. Vì vậy client CLI
  mặc định timeout 1.000 giây; custom client cần ngân sách tương ứng. Model/context
  hiện tại có thể chậm hoặc từ chối prompt lớn; không cắt âm thầm.
- Proposal/review lỗi, sai quote, bị bác hoặc state đã đổi: giữ kết quả phân loại
  thành công và trả trạng thái evolution riêng. Lỗi body của backend không được ghi
  vào lịch sử; lưu loại lỗi. Không dùng lỗi mở rộng thay nhãn phân loại.
- Reservation SQLite chặn hai process mở rộng cùng batch/version/model tag/policy.
  Batch đã thử không tự retry, kể cả sau timeout/crash. Cần bằng chứng hoặc cây mới
  để có lần thử mới; chưa có API retry thủ công. Không khẳng định exactly-once qua
  mạng hoặc SQLite và model.
- Guard tên trùng và quote chỉ kiểm tra hình thức. Lượt model thứ hai có thể đồng
  thuận sai, bỏ sót nhánh cũ hoặc bị tác động bởi dữ liệu nguồn. Ngưỡng 3 bài/2 creator
  là policy thử nghiệm, chưa được hiệu chỉnh bằng dataset đã duyệt.
- Chưa reclassify lịch sử tự động, chưa semantic clustering, benchmark, đo độ đúng
  của nhánh, vision hoặc tích hợp Kafka/sink/profile V2. Không đưa cây/record V2 vào
  replay V1. Bản gốc mirror vẫn giữ nguyên và test kiểm tra đồng nhất.

## Kiểm chứng

Test mock bao phủ kích hoạt tự động → inference theo cây mới → client tải đúng version,
historical validation, restart, rollback/pause, lỗi model, quote sai, nhánh trùng,
độ sâu, stale evidence, synthetic, replay và creator/text trùng. Không dùng output
mock làm bằng chứng chất lượng model thật. Kết quả chạy cụ thể nằm trong context.
