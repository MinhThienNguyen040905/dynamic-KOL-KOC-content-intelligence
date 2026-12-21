# Training PhoBERT tự động qua Colab

**Trạng thái mới hơn sau reconnect21/12:** upload dừng ở247463936/402744917 byte
vì ConnectTimeout; chưa restore epoch2 lên runtime thay thế. Runtime attempt2
đã xác nhận vắng mặt; lượt hết deadline3h/2 runtime. Supervisor needs_attention,
checkpoint epoch2 còn local. Đoạn khôi phục phía dưới là bước đã thử, chưa thành công.

**Khôi phục010 sau chuyển mạng21/12:** cùng output/bundle được reconnect, local
resume epoch2 đã xác minh. Runtime cũ không còn nên dùng lần thay thế2/2; không
reset3h deadline hoặc quota. Restore chỉ current resume slot +best artifacts
(2,16GB), slot dự phòng vẫn giữ local. Dashboard có phần trăm khôi phục checkpoint.
Phải thấy log “Resumed after completed epoch 2” mới xác nhận train đã tiếp tục;
upload/restore đang chạy không đồng nghĩa đang chạy epoch. Log reconnect nằm ở
round-01/training-network-recovery.out.log; xem training/run.json cho trạng thái.

**Cập nhật21/12:** luồng continuous đã chuyển cấu hình sang
[PhoBERT phân cấp trên Colab](46-phobert-switch.md), chuẩn bị bootstrap dataset
2634/142/141. Đã sửa user OAuth mà giữ chính sách Windows; cấp Tesla T4/CUDA,
đang tải bundle, chưa có điểm mới. Không nhầm với kết quả broad cũ bên dưới.

Đã thêm vòng chọn creator → crawl → teacher → dataset → training độc lập:
[docs 36](36-autonomous-learning.md). Tài liệu này mô tả controller GPU bên trong vòng đó.

Thiết lập 20/12/2026 theo yêu cầu người dùng. Đây là chương trình **phát triển
model riêng**, không thuộc Airflow, không đổi model đang phục vụ của hệ thống.

## Luồng đã thiết lập

```text
Bundle dataset/model có checksum trên máy
  → kiểm toàn bộ file và manifest
  → tạo Colab T4/standard riêng, xác nhận CUDA thật
  → truyền bundle thành các phần độc lập, kiểm SHA-256 sau ghép
  → cài dependencies training trong runtime
  → train full encoder từ checkpoint V2, early stop theo dev
  → định kỳ nhận checkpoint/metrics có checksum về C:
  → xác nhận đủ artifact của model tốt nhất
  → giải phóng runtime của lượt train
```

Controller là process Python trên Windows. Worker/training chạy trên Colab;
file truyền trực tiếp qua proxy API chính thức, không cần mở notebook hoặc mount
Drive và không đưa token Colab/Drive/Beeknoee lên runtime. Không sửa cấu hình MCP,
IDE hoặc Docker. Token hiện có do người dùng cấp ở [docs 34](34-colab-control.md).

Mặc định dùng bundle 19/12 đã kiểm:
`%LOCALAPPDATA%/kol-phobert/colab/kol-phobert-colab-20261219.zip`, SHA-256
`3746686b701804e44d6ff61466006e5660a8a8011509a05a87b384c922126168`.
Giữ 1.420 mẫu, split 1137/142/141, 16 nhóm lớn, taxonomy draft-0.2 và nhãn AI.
Nhánh này chưa học ảnh hoặc nhánh con; không tự biến nhãn AI thành ground truth.

## Dùng trên máy hiện tại

Môi trường control riêng đã có tại `%LOCALAPPDATA%/kol-colab-control/venv`.
Quota project lưu local là `crawl-data-se363`; không bật billing hoặc nâng gói.

```powershell
# Chỉ xác minh bundle và tạo cấu hình lượt, không gọi Colab:
.\scripts\train-colab.ps1 -Action plan

# Chạy độc lập với chat, ẩn cửa sổ; máy cần còn bật:
.\scripts\train-colab.ps1 -Action run -Detached

# Đọc tiến độ local, không gọi model:
.\scripts\train-colab.ps1 -Action status

# Yêu cầu controller đang chạy dừng, đồng bộ rồi giải phóng runtime:
.\scripts\train-colab.ps1 -Action stop
```

Mặc định RunName `phobert-auto-v1-20261220`. Đổi `-RunName` cho thí nghiệm mới.
`-Epochs 1..8`, `-MaxHours` tối đa 6; tối đa hai runtime trong một lượt, gồm
một lần thay thế nếu runtime mất. Không đổi bundle/epochs trong cùng RunName.
`-Bundle PATH -BundleSha256 HASH` cho bundle mới đã chuẩn bị đúng hợp đồng.
`run` cùng RunName đã hoàn tất không train lại.

Artifacts và tiến độ tại:

```text
%LOCALAPPDATA%/kol-phobert/automated-runs/<RunName>/
  run.json                    trạng thái, runtime sở hữu, hardware, kết quả cuối
  events.jsonl                lịch sử giai đoạn
  process.json                PID controller chạy nền
  controller.out.log          log điều phối, không in credential
  controller.err.log
  inventory.json              danh sách artifact đồng bộ hoàn chỉnh mới nhất
  previous-inventory.json
  objects/<SHA256>             các phiên bản file đã kiểm hash
  artifacts/                  checkpoint/metrics/history để sử dụng
```

`objects` và `artifacts` dùng hard link trên cùng ổ nếu hỗ trợ, tránh nhân đôi
file lớn. Bộ nhận không commit resume pointer trước khi tải xong snapshot/weights.
Giữ inventory trước để snapshot tải dở không làm mất bản hoàn chỉnh. Không sửa
checkpoint V1/V2 hoặc notebook Colab 19/12.

## Phục hồi và giới hạn

- Bản sửa HTTP429 ngày21/12: tối đa4 PUT song song, session riêng, retry phần
  độc lập. Kiểm checksum nhóm16 phần và hash toàn file, kiểm một lượt các file
  restore đã đủ để bỏ qua. MCP429 chờ ít nhất60s hoặc Retry-After và giữ
  executionId; HTTP status được ghi dưới dạng mã đã lọc. Giữ deadline/VM cũ;
  nếu hết hạn hoặc bị thu hồi, cần xử lý theo trạng thái thực tế.43 targeted
  tests đạt; chưa xác nhận hoàn thành khôi phục epoch2.
- Bổ sung21/12: upload kiểm checksum trong kernel mỗi4 phần trước khi ghép file;
  giữ kiểm hash toàn file và bỏ phần đúng khi resume. Token proxy làm mới theo
  expireTime (hỗ trợ timestamp0/3/6/9 chữ số thập phân trên Python3.10).
  TLS EOF được retry có giới hạn; lỗi chứng chỉ/TLS không rõ vẫn dừng, không tắt
  verify. run.json có error_code allowlist và failed_phase, không ghi exception
  text chứa URL/token.41 targeted tests đạt; chưa xác nhận restore nhiều GB hoàn tất.
- Bản sửa21/12: khi lỗi mạng, làm mới Jupyter connectionInfo và session truyền
  file; controller tự nối lại cùng stage tối đa6 lần, giữ nguyên deadline và
  số runtime. GET/DELETE và create có requestId được retry có giới hạn; lệnh
  execute, lỗi quyền/quota và TLS không được retry mù/bỏ kiểm tra.
- CLI `--max-runtimes 1` giới hạn lượt chỉ một VM; mặc định2 gồm VM thay thế.
  Giá trị được lưu trong run.json khi plan, không tăng khi resume. Lượt đã hết
  deadline/budget phải giữ lịch sử; nếu mở lượt khôi phục riêng, ghi provenance,
  giới hạn mới và kiểm inventory trước khi upload checkpoint.
- Upload từng phần độc lập có checksum, retry lỗi mạng có giới hạn và bỏ phần đã
  đúng khi chạy lại. Download hỗ trợ Range; chỉ nhận file khi đúng size/hash.
- Có khóa OS cho từng lượt để hai controller không chạy trùng. Launcher kiểm PID
  trước khi mở nền; khóa được hệ điều hành thả khi process chết.
- Nếu runtime mất khi controller hoạt động: tạo tối đa một runtime thay thế, tải
  lại bundle và checkpoint hoàn chỉnh đã nhận về máy. Epoch đang dở sẽ chạy lại.
- Nếu controller mất kết nối quá số retry, nó ghi `needs_attention` và giữ runtime
  để bảo toàn checkpoint. Sau khi mạng ổn, chạy lại `run -Detached` cùng RunName.
  Không dùng runtime của notebook/người dùng khác để phục hồi.
- Khi stop/hết giờ: controller dừng nhóm process worker, cố đồng bộ và xóa đúng
  runtime của lượt. Nếu tải/cleanup không xác nhận được, báo needs_attention;
  không tuyên bố runtime đã tắt. Worker cũng có timeout cho dependencies/training.
- Máy ngủ/tắt thì controller không tải checkpoint hoặc cleanup được. Colab có thể
  tiếp tục phần đang chạy, nhưng chỉ checkpoint **đã nhận về máy** được bảo đảm
  cho lần khôi phục nếu runtime mất. Timeout worker giới hạn công việc, không bảo
  đảm tự giải phóng VM khi controller không còn chạy.
- Cần chừa nhiều GB trên C cho resume optimizer/full encoder; mỗi file tải cần còn
  size + 2 GiB trống. Không tự xóa dữ liệu để lấy chỗ hoặc đổi sang ổ D.

## Chọn model và phạm vi tự động

Trainer giữ epoch0 làm ứng viên, chọn weights/ngưỡng bằng dev, test chỉ đánh giá
sau khi chọn. Controller ghi so sánh dev micro-F1 với V2; không dùng test để tự
thử nhiều cấu hình hoặc tự triển khai model. `run.json.best_checkpoint_dir` là
đường dẫn local đủ encoder/head/norm/tokenizer/config khi lượt finished.

Bản này tự động hóa **từ bundle đã chuẩn bị đến checkpoint local**. Chưa tự cào
nguồn mới, gọi DeepSeek gán nhãn mới, tạo lịch train định kỳ hoặc tự sửa code/model.
Adapter gán nhãn Beeknoee đã có ở [docs 31](31-dataset-annotation.md), tách khỏi
training; chưa tiêu request Bee mới trong lần thiết lập này. Cần xác định nguồn,
budget và dataset mới trước khi ghép thêm giai đoạn đó.

## Bằng chứng kiểm chứng

- 21/12: thử CPU thật16MiB, cố ý ngắt sau8MiB rồi nối lại bằng client mới;
  upload/download checksum khớp, runtime đã cleanup. Toàn suite424 passed/62 skipped;
  controller targeted23 passed sau thêm giới hạn runtime. Đây chỉ xác nhận
  truyền file/phục hồi, chưa chứng minh training mới thành công.
- Test truyền file thật: `colab-transfer-20261220` dùng CPU, upload/check SHA,
  chạy worker synthetic, nhận artifact/metrics rồi cleanup_confirmed=true.
  Đây không phải kết quả training PhoBERT.
- Bundle PhoBERT thật đã kiểm từng file và manifest bằng plan.
- Kiểm tra local: checksum/path, credential filtering, SSE, đồng bộ pointer,
  resume upload/download, khóa chống trùng. **345 passed/54 skipped** toàn suite
  gần nhất, **28 targeted passed**, Ruff/format và PS parse đạt. Tests không
  chứng minh GPU training hoàn tất.
- Lượt PhoBERT đầu `phobert-auto-v1-20261220` đã **finished**, 3 epoch/early stop,
  best epoch0, Tesla T4/torch 2.14.1+cu130. Dev micro-F1 0.604982, test 0.513889,
  bằng checkpoint V2 đầu vào; không cải thiện theo dev. Artifact đã nhận/kiểm hash,
  cleanup_confirmed=true. Model đang phục vụ giữ nguyên.

Code: `kol/colab_training.py`, worker `kol/colab_remote_job.py`, launcher
`scripts/train-colab.ps1`. Giao thức: [Colab MCP](https://developers.google.com/colab/api/reference/mcp).
