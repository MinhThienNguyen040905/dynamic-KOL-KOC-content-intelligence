# Lưu và xóa video theo thời hạn

Runtime Compose có service `media-archive`, kiểm tra mỗi giờ. Biến bật tác vụ vẫn
giữ tên `MEDIA_ARCHIVE_ENABLED` để tương thích. **Chính sách hiện tại trên máy này
là xóa video sau 3 ngày, kể cả phân loại thất bại**, theo yêu cầu mới của người dùng:

```dotenv
MEDIA_ARCHIVE_ENABLED=1
MEDIA_RETENTION_DAYS=3
MEDIA_RETENTION_ACTION=delete
```

Thư mục `C:/Data/KOLMediaArchive` trước đây đã được xác minh rỗng và xóa;
MEDIA_ARCHIVE_DIR local hiện là `./data/media-archive`, thư mục tương thích rỗng.
Các service đã bỏ bind vào C:, không tự tạo lại thư mục cũ.

Chế độ `delete` không sao chép video sang C:. Nó xóa bản local trong raw và bản
archive cùng URI/checksum nếu có. Giữ nguyên thumbnail/ảnh, text, raw JSON,
manifest, ngày nguồn, checksum/revision/provenance, transcript/OCR đã có, kết quả,
profile và checkpoint. Không cần nhãn thành công, STT thành công hoặc human approval.
Job failed/superseded cũng đủ điều kiện nếu media đã tải ready và mọi tham chiếu
đã kết thúc; không xóa media pending/quarantine/mồ côi không có job tham chiếu.

Hạn tính từ hoạt động job gần nhất và mtime file, không từ ngày đăng. Không xóa
file đang dùng: cùng khóa/bộ kiểm tra backlog mô tả bên dưới. Trước khi unlink,
kiểm tra root/tuổi/checksum của từng bản và ghi receipt `planned` đã commit; xong
mới ghi `purged`. Migration **008_media_deletion.sql** thêm `v2_media_deletions`,
không sửa migration 007. Retry phục hồi được khi đã unlink nhưng chưa ghi `purged`.
Không sửa request lịch sử từ ready sang trạng thái bịa; receipt phản ánh việc xóa.

`/v2/pipeline/storage/status` có `action=delete`, `purge_enabled=true`, `deletions`
và lượt kiểm tra gần nhất. Dry-run vẫn là `python -m kol.media_archive`; `--apply`
thực hiện **action đã cấu hình**, vì thế trong chế độ này là xóa vĩnh viễn.

Khi collector **thu thập lại** bài vẫn có trong feed, history/resume kiểm tra file
thật; file đã xóa không được dùng để skip và collector có thể tải lại rồi gửi job
mới. Không tự tạo lượt cào chỉ vì xóa, không đảm bảo bài còn trong cửa sổ feed
hoặc tải lại được nếu bị chặn/xóa. Nút reprocess job cũ không phải lệnh tải lại URL;
muốn video gốc phải thu thập lại. Chưa cấu hình STT thì transcript chưa có vẫn
không được tự sinh; xóa video chấp nhận phải lấy lại nguồn sau này.

Đổi `MEDIA_ARCHIVE_ENABLED=0` và recreate service để dừng xóa mới. Xóa đã hoàn tất
không rollback từ ổ local được. Bản mẫu vẫn tắt tác vụ, default 7 ngày và action
`archive`; cấu hình máy này ghi đè thành 3 ngày/`delete`.

## Chế độ archive tùy chọn (chính sách trước đây)

Các phần còn lại mô tả `MEDIA_RETENTION_ACTION=archive`, hiện **không bật trên máy
này**. Chế độ này chuyển video sang `C:/Data/KOLMediaArchive`, mount
`/app/media-archive`, và không tự purge kho. Kho local vẫn chiếm dung lượng.

## Điều kiện và dữ liệu giữ lại

- Chỉ chuyển **video local** có checksum, được tham chiếu trong kết quả job
  `completed`, không còn job chưa kết thúc tham chiếu URI đó, không có checksum
  mâu thuẫn. Job lỗi đơn lẻ không đủ điều kiện.
- Hạn lưu tính từ **hoạt động xử lý gần nhất của tất cả job tham chiếu**, đồng thời
  mtime file cũng phải đủ cũ; không tính từ ngày đăng bài. Reprocess làm lùi thời
  điểm đủ hạn. `completed` không có nghĩa chất lượng nhãn đã được duyệt hoặc STT
  đã thành công; video trong kho vẫn dùng để bổ sung STT sau này.
- Giữ nguyên thumbnail/ảnh, metadata/raw JSON, manifest, source timestamp,
  checksum, revision, URI, transcript/OCR, kết quả, profile và checkpoint.
  Không chuyển file mồ côi, pending, quarantine hoặc media chưa xử lý.

## Chuyển an toàn và đọc lại

Các reader/worker/collector dùng khóa advisory chia sẻ PostgreSQL; mover chỉ chạy
khi lấy được khóa độc quyền và pipeline không có job/collection queued, running
hoặc awaiting_sink. Nếu đang bận thì bỏ qua đến lượt sau. Worker giữ khóa trước
khi claim; STT giữ khóa trong lúc đọc/FFmpeg. Chạy host/tool ngoài Compose trên cùng
thư mục không có khóa này là không được hỗ trợ. Continuous load có thể trì hoãn
archive; đây chưa phải cơ chế dọn dung lượng bất chấp tải.

Mover sao chép sang `.part`, fsync, kiểm tra SHA-256 và kích thước, chuyển thành
file đích, ghi receipt `copied` đã commit, kiểm tra lại nguồn, mới bỏ bản trên D:;
sau đó ghi `archived`. Nếu lỗi copy/checksum/DB hoặc kho không đủ chỗ thì giữ nguồn.
Luôn chừa tối thiểu 2 GiB trên kho khi tạo bản sao mới. Mỗi lượt chọn tối đa 20
video và dừng chọn tiếp sau khi tổng byte đạt 2 GiB. File `.part` do process bị
kill đột ngột có thể còn lại; không tự xóa rộng thư mục để xử lý trường hợp này.

Đường dẫn trong kho giữ cùng phần tương đối so với `V2_MEDIA_ROOT`. `media_io`
tìm file gốc trước, rồi tìm bản lưu trữ nếu gốc không còn; reader vẫn xác minh
checksum. Không sửa request hoặc `input_version`, không tự tạo job/đếm thêm bài.
Wrapper `kol.crawler_runtime` cũng kiểm tra lịch sử/resume từ bản lưu trữ, tránh
tải lại chỉ vì video đã được chuyển. Tool bên ngoài chạy trực tiếp, hoặc công cụ
kiểm tra file theo URI gốc mà không dùng resolver này, chưa hỗ trợ kho lưu trữ.

Receipt bền vững ở migration **007_media_archive.sql**, bảng `v2_media_archives`.
Retry khôi phục được trường hợp đã copy/đã bỏ nguồn nhưng receipt còn `copied`.
Không ghi đè archive khác checksum. PostgreSQL lỗi trước khi ghi receipt thì
giữ hai bản, lần sau xác minh lại. Không tự tải lại từ URL để che lỗi mất kho.

## Vận hành

Trong `.env` đặt thư mục đích trên ổ phù hợp, không đặt bên trong `data/raw`:

```dotenv
MEDIA_ARCHIVE_ENABLED=1
MEDIA_RETENTION_DAYS=3
MEDIA_RETENTION_ACTION=archive
MEDIA_ARCHIVE_DIR=C:/Data/KOLMediaArchive
```

Tạo sẵn thư mục host, build image ứng dụng, áp dụng migration mới bằng `kol.db.migrate`,
rồi recreate reader/worker/collector trước khi khởi động mover. Không xóa volume.
Sau triển khai, xem:

```powershell
docker compose logs --tail 10 media-archive
docker compose exec media-archive python -m kol.media_archive
```

Lệnh thứ hai là **dry-run**, không chuyển file/ghi receipt. Chạy một lượt thật:

```powershell
docker compose exec media-archive python -m kol.media_archive --apply
```

`GET /v2/pipeline/storage/status` trả cấu hình, tổng file/byte theo receipt và lượt
kiểm tra thật gần nhất. Trạng thái `media_busy`/`pipeline_busy` là trì hoãn an toàn;
`files` rỗng với `state=checked` là chưa có video đủ điều kiện.

Để dừng chuyển mới, đặt `MEDIA_ARCHIVE_ENABLED=0` rồi recreate service; **giữ
MEDIA_ARCHIVE_DIR và mount/resolver của các reader** để các video đã chuyển còn
đọc lại được. Không dời/xóa kho hoặc hạ code về bản không biết archive khi chưa
khôi phục các bản gốc đã kiểm tra checksum.

Kiểm tra local: `python -m pytest -q tests/test_media_archive.py tests/test_media_paths.py
tests/test_tiktok_source.py`. Kiểm tra DB bằng `python scripts/check_streaming.py
tests/test_media_archive.py` dùng schema tạm, không backdate hay chuyển dữ liệu live
để thử chính sách.
