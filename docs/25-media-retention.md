# Lưu video theo thời hạn

Runtime Compose có service `media-archive`, kiểm tra mỗi giờ. Chỉ bật việc chuyển
file khi `MEDIA_ARCHIVE_ENABLED=1`; mặc định bản mẫu tắt. Trên máy hiện tại cấu hình
**3 ngày theo lựa chọn người dùng**, kho `C:/Data/KOLMediaArchive`, mount
`/app/media-archive` trong container. Giá trị mặc định của code/file mẫu là 7 ngày.
Đây là kho local trên cùng máy, vẫn chiếm dung lượng C:, không phải bản backup.
Kho không có tác vụ tự xóa vĩnh viễn.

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
