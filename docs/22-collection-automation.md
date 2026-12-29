# Theo dõi creator và cập nhật hồ sơ tự động

**16/12/2026:** lịch nguồn đã chuyển sang Airflow. DAG kiểm tra nguồn đến hạn và
khởi tạo workflow theo dõi cào/kết quả; collector chỉ nhận task đã giao. Chu kỳ
nguồn và next_run_at đã lưu được giữ nguyên. Resume task cancelled tạo lượt mới
thay vì sửa trạng thái terminal cũ. Xem [điều phối Airflow](28-airflow-collection-scheduling.md).

Cập nhật 14/12/2026 theo yêu cầu người dùng: nhập link tài khoản một lần, định kỳ
thu bài, tìm tài khoản liên quan từ hồ sơ công khai và cập nhật profile chủ đề.
Đây là chức năng đã lập trình; khả năng thu dữ liệu thực tế phụ thuộc nền tảng.

**15/12/2026:** đã sửa nguồn TikTok bằng trang nhúng công khai + browser metadata
và session tải media, kiểm chứng một bài thật qua pipeline/profile. Các mốc lỗi
feed ngày 14/12 ở cuối tài liệu là lịch sử. Xem [adapter TikTok và giới hạn](24-tiktok-public-source.md).

**15/12/2026:** collector đã có bàn giao từng bài từ checkpoint nguyên tử trong
khi crawler còn chạy, service outbox độc lập và backpressure; không đợi hết lượt
mới bắt đầu AI. Xem [luồng streaming, số liệu và replay V2](23-streaming-handoff.md).

## Chuẩn bị và sử dụng

Collector chạy trong Compose, không chạy crawler host đồng thời. Cần source tool
ngoài repo; máy khác chưa có tool phải cung cấp đường dẫn thật, không chỉ tạo thư
mục rỗng. Tại repository root:

```powershell
python scripts/prepare_docker.py --crawler-root 'D:\Data\Project\tool\crawl-data-for-se363'
docker compose up -d --build
```

Hoặc `./scripts/start.ps1 -Build -CrawlerRoot 'DUONG_DAN_TOOL'`. Script chỉ snapshot
package Python vào `.local/crawler-snapshots/<sha256>/`, có manifest checksum; không
copy credential/dataset hoặc sửa tool nguồn. `CRAWLER_RUNTIME_DIR` trong `.env`
trỏ snapshot được mount read-only. Dependency crawler được ghim trong
`config/collector-requirements.txt`; Chromium/Node được cài trong image collector.
Thiếu package sẽ hiện `crawler_package_missing`, không giả vờ thu thành công.

Mở http://localhost:8000, chọn **Theo dõi creator**, nhập link tài khoản TikTok,
YouTube hoặc Instagram. Mặc định 6 giờ/lượt, tối đa 10 bài/lượt, STT/OCR bật;
form cho chọn chu kỳ 1–168 giờ và giới hạn 1–30 bài khi đăng ký. Cùng URL đăng ký
lại trả nguồn đang theo dõi với cấu hình cũ. Trong **Vận hành**, mỗi nguồn có
**Tạm dừng** hoặc **Tiếp tục**, cùng nút **Xóa theo dõi**. Xác nhận xóa sẽ
gỡ tài khoản đó khỏi lịch và danh sách nguồn, hủy lượt thu đang chờ hoặc đang
chạy, giữ hồ sơ, bài đã thu và lịch sử. Các tài khoản liên quan có lịch riêng.
Đăng ký lại cùng URL khôi phục nguồn với cấu hình mới. Tự phát hiện tài khoản
liên quan không khôi phục nguồn đã xóa.

Máy và Docker phải hoạt động để lịch chạy. Không tạo hàng loạt lượt bù khi máy
tắt; chỉ lên lịch lượt đến hạn, tối đa một task queued/running mỗi subscription.
Giới hạn mỗi lượt không đảm bảo bắt kịp toàn bộ lịch sử hoặc nguồn đăng quá nhanh.
Nguồn mới vẫn dùng lịch đã đăng ký sau lượt partial/failed, không retry vô hạn.

## Luồng và trạng thái

```text
Link → subscription PostgreSQL → Airflow dispatch khi đến hạn → collector
  → snapshot hồ sơ công khai + đối chiếu danh tính
  → tool crawl local (raw/media trong data/raw/collections)
  → validator/quarantine + transactional V2 outbox
  → Kafka raw V2 → Spark → worker STT/OCR/Ollama
  → Kafka result V2 → Spark → PostgreSQL → profile/dashboard
```

Không cần vòng Drive cho nguồn tự động; import Drive cũ vẫn dùng được. Mỗi lượt
có `auto-<task_id>` riêng. Raw, snapshot JSONL theo SHA-256, source revision,
checksum, dòng nguồn, job/task/watch và lịch sử được giữ để truy vết. Retry/resume
không phát lại cùng item trong một task; profile chọn revision hiện hành xuyên
run theo [policy hồ sơ tài khoản](21-creator-profiles.md). Video vẫn chỉ dùng text,
STT và một thumbnail; AI chỉ phân loại chủ đề.

Task thu thập `completed` chỉ nói collector đã xong; bài có thể còn queued hoặc
processing trong pipeline. `accepted` là số record hợp lệ để phát V2, không phải
số nhãn thành công. Thiếu author/timestamp bắt buộc sẽ quarantine, không bịa dữ
liệu. `partial` có thể không thu được bài nào. Tạm dừng nguồn chặn thu tiếp và
hủy subprocess đang chạy khi heartbeat phát hiện; job AI đã vào hàng đợi vẫn
tiếp tục. Lease/claim token và khóa file ngăn hai tiến trình cùng sửa một raw run.

Budget hiện tại: một collector tuần tự; tối đa 30 phút/crawl, 120 giây/profile,
20 giây/network request, một retry tool, một download worker, tối đa 50 MB/file,
10 phút/video, buffer 100 MB. Không tự giải CAPTCHA hoặc đăng nhập. Credential
tùy chọn phải do người vận hành chuẩn bị trong `.local/collector-auth`, cấu hình
đường dẫn container qua `COLLECTOR_COOKIES`, `COLLECTOR_FACEBOOK_STATE`,
`COLLECTOR_INSTAGRAM_SESSION` và username `COLLECTOR_INSTAGRAM_USER` nếu cần.
Không tự đọc/copy cookie trình duyệt hoặc cấu hình credential khác. Đường dẫn
credential chỉ được chấp nhận dưới `/data/collector-auth`.

## Nhận diện nhiều tài khoản cùng creator

Tầng person là nhóm có thể tách lại, không thay ID tài khoản hoặc ghi lại raw.
Policy `reciprocal-profile-links-name-v1` chỉ nối hai tài khoản khác nền tảng khi:

- Hồ sơ công khai A dẫn trực tiếp tới alias của B và B dẫn ngược tới alias của A.
- Tên hiển thị sau chuẩn hóa khớp, đủ dài; tên chỉ là bằng chứng bổ trợ.
- Cả hai snapshot còn hiệu lực, tối đa 7 ngày từ lần quan sát.

Không nối theo tên/handle giống nhau hoặc nội dung bài viết. Chưa theo Linktree/
website trung gian, chưa suy chủ tài khoản từ bài share. Đổi bằng chứng, hết hạn
hoặc handle bị ID khác sử dụng sẽ thu hồi liên kết. Snapshot/history/audit giữ
nguyên; không gọi đây là human approval hoặc ground truth. Chuỗi liên kết tạo
nhóm person; URL `p1-<account_key>` từ thành viên cũ vẫn tra nhóm hiện tại.

Mỗi nguồn gốc tự đăng ký tối đa ba tài khoản đã có đủ bằng chứng; tài khoản con
không tiếp tục tìm nhánh mới. Chưa đủ bằng chứng thì giữ riêng và kiểm tra lại
ở lượt sau. Nhiều nền tảng đăng lại cùng video vẫn là các bài nguồn riêng biệt.
Facebook chưa hỗ trợ nhận diện profile tin cậy; adapter chưa bảo đảm author ID,
không tự gán chủ feed làm tác giả.

## API và kiểm chứng

- `/v2/pipeline/automation/status`, `/automation/watches`, `/automation/tasks`:
  heartbeat, danh sách GET, đăng ký POST, tạm dừng/tiếp tục PATCH và xóa theo dõi DELETE tại `/automation/watches/{watch_id}`.
- `/v2/pipeline/people` và `/people/{person_key}/profile`, `/jobs`, `/contents/...`:
  hồ sơ nhóm; `/creators/...` vẫn là hồ sơ một tài khoản xuyên run.
- `/v2/pipeline/identity/history`: audit kích hoạt/thu hồi tự động.
- Migration `005_collection_automation.sql` thêm bảng riêng; không sửa 001–004,
  checkpoint/topic V1 hoặc dữ liệu hiện có.

Ngày 14/12 đã đạt 46 test liên quan (gồm PostgreSQL trong schema tạm riêng), thêm
14 unit test sau thay đổi fallback profile, DOM mock dashboard và smoke lifecycle
collector Linux dùng runner giả. Các kiểm tra này xác minh chức năng/chống trùng,
không chứng minh chất lượng AI hoặc độ chính xác danh tính trên dữ liệu thật.

Lượt thật đầu tiên cho `https://www.tiktok.com/@duyluandethuong`: đã lưu snapshot
tên **Duy Luân Dễ Thương** và ID nguồn; hồ sơ không trả link tài khoản khác.
Task `14856c85b4ed46478f6e3112fc7a25d6` là `partial`, accepted=0/quarantined=0,
tool exit=1 do feed discovery không đọc được secondary ID. Kiểm tra bổ sung bằng
ID nguồn trả lỗi JSON feed; trình duyệt thông thường cũng không thấy link video.
Chưa có bài thật đi qua toàn pipeline trong lượt này. Subscription vẫn bật chu kỳ
6 giờ; cần khắc phục khả năng đọc feed TikTok/session hợp lệ trước khi coi luồng
thật đã hoàn tất. Không khẳng định CAPTCHA hoặc cookie là nguyên nhân duy nhất.
