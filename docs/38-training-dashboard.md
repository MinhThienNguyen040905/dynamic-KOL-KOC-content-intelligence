# Dashboard theo dõi training local

23/12/2026: API status đọc được `hardware=null` khi Colab chưa cấp GPU, kể cả
bootstrap. Banner `runtime_creation_rejected` hiển thị số lượt cấp runtime đã
dùng và báo khi hết lượt. Dashboard 8767 đã restart, HTTP 200 và 14 tests đạt.

Frontend ưu tiên error_note từ API, rồi mới fallback error_type. Đã kiểm cả
renderer JavaScript thật trong Node DOM, không chỉ kiểm JSON backend.11 tests
đạt; kiểm JS đang phục vụ qua HTTP và render payload live xác nhận banner giải
thích lỗi Colab61% thay RuntimeError. Trang đã mở cần reload để nhận JS mới;
status needs_attention vẫn giữ vì sửa hiển thị không sửa được đường truyền.

Banner lỗi tổng quát RuntimeError được đối chiếu thêm với lỗi transport của
controller Colab cùng round/thời điểm: ConnectTimeout/ConnectionError/ReadTimeout/
ConnectError hiển thị nguyên nhân và phần trăm upload nếu có. Không dùng lỗi
controller cũ cho lần lỗi khác, không bỏ trạng thái needs_attention để che lỗi.
11 dashboard tests đạt, gồm lọc token và xóa lời giải thích khi đã resume.

Controller khôi phục runtime có phase “Khôi phục checkpoint”, restored_bytes/
restore_bytes và phần trăm riêng với upload bundle. Không gọi giai đoạn upload
hoặc restore là train epoch đã tiếp tục.

Khi campaign dừng vì lỗi kết nối API Bee mới nhất, banner giải thích nguyên nhân
thay vì chỉ RuntimeError. Chỉ đối chiếu batch cuối trong khoảng thời gian lỗi;
không dùng lỗi lịch sử để giải thích sự cố khác. Khi resume/running thì banner
hiện tại được xóa, lịch sử sự kiện vẫn giữ.10 dashboard tests đã kiểm nhánh này.

Bảng creator hiển thị số bài raw trong lượt/giới hạn cào và số bài đã có trước.
Policy mới lấy tối đa150 bài mới/creator mỗi lần chọn, không giới hạn tổng; lượt đang dở vẫn hiển thị
giới hạn thực tế của profile cũ. Xem [backfill](44-deeper-creator-crawl.md).

Thêm panel [model nhãn con](43-hierarchical-topic-training.md), số head theo cấp,
nhánh chưa đủ mẫu và child dev F1/precision; đọc registry riêng, không trộn với
broad score trên header. Checkpoint vẫn là ứng viên chưa triển khai.

Đã phân biệt số bài reserve và số HTTP request khi [gán nhãn batch](42-batched-annotation.md):
10 bài trong một batch tính1 HTTP. Header lỗi đếm bài lỗi, không gọi đó là request
lỗi. Panel policy hiển thị batch/1800 HTTP mỗi ngày; vòng cũ vẫn báo batch1.

Thêm thời gian từng stage từ events local và ETA gán nhãn dựa trên tốc độ của
lượt hiện tại. ETA là ước tính, không phải deadline hoặc dự đoán model sẽ tốt hơn.
Thời gian nghỉ giữa lượt đọc trực tiếp từ policy supervisor (hiện0: liền lượt).

Đã có bảng [nguồn đa nền tảng](41-multiplatform-training-sources.md): số bài của
vòng hiện tại và kết quả probe TikTok/Facebook/Instagram được hiển thị riêng,
kèm platform của creator. Không cộng raw probe vào dataset/campaign.

Dashboard tự theo campaign active của [supervisor liên tục](40-continuous-learning.md)
khi state có tên hợp lệ. Panel điều phối phân biệt đang chạy/chờ lượt/chờ quota/
cần kiểm tra. API `watched_campaign` giữ tên launcher ban đầu để tái sử dụng đúng
server ngay cả khi tên campaign active thay đổi.

Đã bổ sung bảng thí nghiệm cải thiện, gồm ứng viên từ/ký tự trong
[docs39](39-lexical-topic-model.md). Các thí nghiệm có dataset digest khớp một
dataset của campaign được hiển thị riêng với trạng thái, dev/test micro/macro,
và cờ triển khai. Tổng bài/request của campaign không bị cộng vào thí nghiệm.

```powershell
.\scripts\training-dashboard.ps1 -Open
```

Trang tại http://127.0.0.1:8767, tự làm mới mỗi5 giây. Launcher chạy server nền,
chỉ bind127.0.0.1; có thể đóng chat. Máy cần bật để server hoạt động.
Chọn campaign khác bằng `-Campaign TEN_CAMPAIGN`, đổi port bằng `-Port 8768`.
Nếu port đã phục vụ đúng campaign, launcher tái sử dụng; không chiếm port khác.

Dashboard đọc campaign/round state, metadata count, SQLite journal chỉ đọc,
dataset manifest, history và training run.json. Có tổng số bài/proposal/error,
quota reservations, pipeline, tab từng vòng, creator, biểu đồ dev micro-F1 theo
epoch, trạng thái GPU/upload/cleanup và nhật ký stage. Không suy process còn sống
từ state=running: heartbeat cũ có cảnh báo. Khi sync_retry, hiển thị rõ artifact
chưa chắc đã nhận đủ. Số liệu là snapshot local, có thể trễ so với GPU.

Không đọc credential hoặc trả raw request/proposal/log ra API. Các field trả về
được chọn rõ ràng; URL creator chỉ cho YouTube HTTPS. Giao diện dùng textContent
để hiển thị dữ liệu nguồn. Không có nút train/stop, endpoint ghi hoặc truy cập
file tùy ý. Dashboard độc lập service sản phẩm/Airflow, không cần khởi động Docker.

Source: `kol/training_dashboard.py`, `static/training.html`, `static/training.js`.

Bổ sung21/12: banner đối chiếu lỗi campaign với controller cùng round/thời điểm;
hiển thị SSL và phần trăm khôi phục checkpoint, lỗi controller khác hiển thị bước
dừng. Không suy train đã phục hồi từ việc banner biến mất; xem phase và artifact.
Entry: `scripts/training-dashboard.py`, launcher PowerShell cùng tên.
Log/process record tại `%LOCALAPPDATA%/kol-phobert/dashboards/TEN_CAMPAIGN/`.
Server không được cấu hình tự khởi động cùng Windows; chạy lại launcher sau reboot.

Kiểm chứng20/12/2026:3 test dashboard (SQLite read-only, field allowlist,
UTF-8, dữ liệu thiếu/dở dang, route chỉ đọc),18 targeted tests cùng autotrain đạt;
Ruff/PS parse/JS syntax đạt. HTTP thật trang/API trả200; JS render dữ liệu thật,
chart và đổi tab vòng đã kiểm bằng DOM stub, chưa kiểm pixel trên trình duyệt.

Campaign `kol-autolearn-20261220` hiện **finished** sau vòng2. Tổng118 bài,
118 reservations,113 proposal,5 lỗi. Dataset cuối1233/142/141; train3 epoch,
best epoch0, dev0.604982/test0.513889; không tăng so với V2. Artifact tải đủ,
cleanup_confirmed=true cả hai vòng. Không còn job train của campaign, dashboard
vẫn chạy để xem kết quả. Các lỗi sync_retry trước đó đã phục hồi thành công.
