# Hồ sơ creator xuyên phiên nhập

Cập nhật 14/12/2026 theo yêu cầu gom nội dung của cùng tài khoản qua nhiều lượt cào.
Code đọc: `kol.creator_profiles`; dashboard V2 vẫn tại `http://localhost:8000`.

## Danh tính và phạm vi

Một hồ sơ tài khoản có danh tính `(source, creator_id)` chính xác. `creator_key`
phiên bản `v1-` mã hóa cặp này bằng JSON UTF-8/base64url, độc lập với `run_id`,
ngày thu thập, model và taxonomy. Đây là khóa định danh, không phải token bí mật.
Không cần sửa raw hoặc tạo lại job để dữ liệu cũ xuất hiện trong hồ sơ.

- Cùng nền tảng, cùng ID: một hồ sơ xuyên tất cả các phiên đã nhập vào main.
- Cùng ID nhưng khác nền tảng: hai tài khoản riêng.
- Không suy cùng người từ tên, URL hoặc nội dung tương tự. Chưa có alias/mapping
  nhiều tài khoản thành một người trong module này. Lớp person bổ sung ở
  [docs 22](22-collection-automation.md) dùng bằng chứng profile công khai và giữ
  nguyên danh tính tài khoản; chưa tự nối ID cũ/mới khi đổi username.
- Crawler hiện ưu tiên `channel_id`, fallback `uploader_id` ở adapter yt-dlp;
  Instagram dùng `owner_id`. Độ ổn định phụ thuộc ID mà nguồn cung cấp. Không coi
  username/fallback là định danh bất biến đã được chứng minh.
- Chỉ nội dung đã nhập hợp lệ vào PostgreSQL mới có hồ sơ; file còn trên Drive,
  dữ liệu quarantine hoặc lượt cào chưa nhập không tự xuất hiện.

## Một bài xuất hiện trong nhiều phiên

Đơn vị vẫn là `content_key = hash(source, source_id)`, không phải media/job.
Truy vấn chọn một bản nguồn hiện hành trên toàn bộ phiên theo:

1. `observed_at` mới nhất;
2. khi cùng thời điểm, sequence của desired job lớn hơn;
3. run ID để ổn định thứ tự khi không có job.

Chọn bản nguồn trước khi lọc tài khoản, ngày hay model. Bài có revision mới đang
chờ/lỗi không lấy nhãn của revision cũ để lấp chỗ thiếu. Một lượt nhập bài cũ đến
muộn không thắng chỉ vì job có sequence mới hơn. Đây là policy cho profile xuyên
phiên; API/profile theo từng run vẫn giữ hành vi cũ.

Mặc định dùng desired job của bản nguồn đã chọn. Nếu chọn model/cây trong bộ lọc,
lấy một kết quả hoàn tất mới nhất/content/taxonomy/model trên **cùng revision nguồn
hiện hành và cùng tài khoản**. Version chưa có kết quả được ghi nhận trong coverage,
không fallback revision khác. Mỗi partition đếm content/node một lần; các version
không cộng chung. `coverage.with_analysis` đếm bài có kết quả phù hợp version trước
khi lọc nhánh; tổng bài theo ngày đăng của bản nguồn hiện hành.

Không xóa hay chuyển các content/job giữa phiên. Việc nhập hoặc xử lý lại vẫn dùng
hàng đợi hiện có; gộp hồ sơ không có nghĩa tự tái sử dụng inference giữa mọi phiên.
Tổng hợp được tính lúc query, chưa materialized/benchmark ở quy mô lớn.

## Giao diện

- Từ bản tự động hóa, mặc định **KOL/KOC tự động**; chọn **Creator xuyên phiên**
  để xem riêng một tài khoản. Danh sách creator có tìm ID/nền
  tảng, phân trang, số bài gốc, số phiên nhập và lần quan sát gần nhất.
- Chọn creator để xem bài gốc, trạng thái, biểu đồ/cây theo version, bộ lọc
  ngày/cây/model và tiến độ các lượt xử lý xuyên phiên.
- URL `/?creator=CREATOR_KEY` mở lại cùng hồ sơ. Dùng ID nguồn làm nhãn hiển thị
  khi chưa có tên đã xác minh, không tạo tên người giả.
- Chi tiết bài hiển thị phiên hiện hành, revision, các phiên đã ghi nhận và lịch sử
  job có run ID. Các lượt Drive chỉ hiện khi report của import chứa job tham chiếu
  đúng bài. CLI hoặc import cũ thiếu report không được suy đoán nguồn cào; lượt bị
  bỏ qua trước khi tạo job có thể chưa liên kết được với bài ở màn hình này.
- Chuyển **Phiên dữ liệu** để kiểm tra luồng cũ và phân loại lại một phiên cụ thể.
  Không có nút tự enqueue phân loại lại toàn bộ creator xuyên nhiều phiên.

## API

Các endpoint dưới prefix `/v2/pipeline`:

| Endpoint | Nội dung |
| --- | --- |
| `GET /creators?search=&limit=100&offset=0` | Danh sách tài khoản; số bài duy nhất và số phiên nhập |
| `GET /creators/{creator_key}/profile` | Hồ sơ xuyên phiên; since/until, taxonomy_version, model_version, node_id |
| `GET /creators/{creator_key}/jobs?limit=100` | Các lượt xử lý gần nhất, có run_id |
| `GET /creators/{creator_key}/contents/{content_key}` | Bản nguồn hiện hành, memberships, imports và lịch sử |

Tài khoản/bài không có trong phạm vi trả 404. Mốc thời gian phải có timezone,
`since < until`; ngày lọc theo published_at, không phải ngày cào. `/profile?run_id=...`
và các endpoint V1 không đổi. Evidence thêm run_id/run_ids/source/source_revision.

Migration `004_creator_profiles.sql` chỉ thêm index đọc. Giữ nguyên các migration
001–003, volume, checkpoint, raw và các mirror taxonomy. Không cần backfill dữ liệu.

## Kiểm chứng và giới hạn

Test PostgreSQL trong `tests/test_creator_profiles.py` bao phủ hai phiên có bài
trùng, ancestor chung, revision mới pending, lịch sử model, bài cũ đến muộn,
trùng ID khác nền tảng, sửa attribution và truy vết import/job. Test không gọi model
hay crawler. Khi chạy cùng stack, dùng database/schema test riêng để worker thật
không lấy nhầm job synthetic. Các test này kiểm tra tính đúng dữ liệu/profile,
không đánh giá chất lượng nhãn hoặc chứng minh danh tính một người ngoài đời.
