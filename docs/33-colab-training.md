# Train PhoBERT trên Google Colab

Thử kết nối Colab bằng REST API độc lập với Airflow: [docs 34](34-colab-control.md).
Hiện chờ OAuth; chưa thay thế luồng chạy notebook bên dưới.

Thiết lập 19/12/2026 theo yêu cầu chuyển training lên Colab. **Chưa có kết quả
GPU hoàn tất**: notebook và gói model đã upload, checksum Drive/size khớp local.
Output notebook mới nhất đã xác nhận **Tesla T4**, **PyTorch 2.14.1+cu130** và
**Mounted at /content/drive**. Chưa quan sát được epoch/metrics hoàn tất nên chưa
công bố điểm GPU. Drive API app-scope chưa thấy folder runs không chứng minh
notebook chưa train; dùng output notebook và metrics thực để xác định tiến độ.
Công cụ Windows Computer Use từ chối quyền truy cập
Chrome nên không tự thao tác trình duyệt qua cơ chế khác.

- [Mở notebook Colab](https://colab.research.google.com/drive/1dzzGqf7gTeeWtkImg8U8sBO2sQaIP1dv).
- [Thư mục Drive riêng](https://drive.google.com/drive/folders/1RflV6zO6ESTdJiOaVD03DShGCmtzVFFq), tên `kol-phobert-colab`.
- Bản local: `notebooks/phobert_colab.ipynb`.
- Gói local: `%LOCALAPPDATA%/kol-phobert/colab/kol-phobert-colab-20261219.zip`.
  Kích thước 396.174.925 byte, SHA256
  `3746686b701804e44d6ff61466006e5660a8a8011509a05a87b384c922126168`.
  ZIP Drive ID `1zl3ctaV1ANAes8CHbuoirr4DZNhJnszt`, upload 22:00, checksum MD5
  phía Drive khớp local. Notebook/folder chỉ quyền owner, không chia sẻ công khai.

## Thao tác trên Colab

1. Mở link bằng tài khoản sở hữu Drive đã dùng trong dự án.
2. Runtime → Change runtime type → GPU → Save; kết nối runtime khi cần.
3. **Sau khi gói ZIP upload hoàn tất**, Runtime → Run all. Cho phép mount Drive
   khi Colab hiện yêu cầu đăng nhập/cấp quyền. Không gửi mật khẩu/token vào chat.
4. Kết quả và checkpoint tự lưu trong
   `MyDrive/kol-phobert-colab/runs/phobert-full-v3-20261219/`.

Chỉ dùng GPU được cấp sẵn; không tự nâng gói trả phí. GPU/giới hạn phiên Colab
không được bảo đảm, xem [FAQ chính thức](https://research.google.com/colaboratory/faq.html).
Nếu phiên không có GPU, notebook dừng rõ, không âm thầm chạy CPU.

## Dữ liệu, model và training

Bundle chỉ chứa 4 file PhoBERT chính chủ đã kiểm checksum, checkpoint V2 hai block
cuối (head/delta/norm/config), 1420 mẫu với chữ đã tách từ và code training được
allowlist. Không mang key API, cookie, token Drive, `.env`, raw ảnh/video hoặc
toàn repository lên cloud. Config export loại đường dẫn máy cá nhân.
Notebook kiểm SHA256 ZIP, đường dẫn giải nén và từng file trước khi chạy code.

Giữ nguyên train/dev/test **1137/142/141** theo dataset V1, cây draft-0.2 và 16 nhóm
chủ đề lớn. Nhãn vẫn weak supervision AI; không phải human ground truth. Không
tự thêm ảnh/video/STT/OCR hoặc thay pipeline sản phẩm.

Warm-start từ checkpoint local `phobert-broad-v2-tail2-20261219`, cho toàn bộ
encoder/embeddings và head học thêm. AMP FP16 + GradScaler, gradient checkpointing,
batch 2 bài và accumulation 16 bài/optimizer step, LR encoder 5e-6/head 5e-5,
clip norm 1. Dài hơn 256 token được chia chunk, gộp theo token và theo bài;
attachments/chunk không trở thành ví dụ độc lập. Giữ FP16 round-trip sau block9
với straight-through gradient để khớp policy checkpoint V2.

Tối đa 8 epoch, early stop sau 3 epoch không tăng dev micro-F1; dev loss tie-break.
Ngưỡng cũng chỉ chọn trên dev. Checkpoint đầu vào epoch0 là ứng viên. Test chỉ
đánh giá sau khi chọn weights. Không chọn bản mới dựa vào test và không tự đưa
checkpoint GPU vào model đang phục vụ.

## Khi Colab bị ngắt

Giữ RUN_NAME và tham số, chạy lại toàn notebook. Nó giải nén bundle đã kiểm tra,
nạp encoder/head/optimizer/GradScaler/RNG từ snapshot của **epoch đã hoàn tất**.
Phần epoch đang dở sẽ chạy lại. Không resume optimizer từ V2 CPU: đây là optimizer
mới cho full encoder; resume chỉ áp dụng trong cùng lượt GPU.

Hai snapshot `resume-0.pt`/`resume-1.pt` luân phiên, pointer JSON chỉ cập nhật sau
copy/hash thành công. `torch.load(weights_only=True)` chỉ đọc snapshot do lượt này
tạo. Các checkpoint tốt lưu riêng `best-epoch-NN` để lần ngắt khi ghi checkpoint
mới không làm mất bản tương ứng snapshot trước. Không xóa checkpoint người dùng.
Một lượt có thể chiếm vài GB, tối đa khoảng 10GB tùy số epoch cải thiện. Drive đã
kiểm còn khoảng 80GB trước khi upload, không đổi quyền chia sẻ/public access.

Sau khi xong: `status.json` có finished và đường dẫn best_checkpoint_dir;
`metrics.json`, `history.json`; folder best có encoder/head safetensors,
normalization, model metadata, encoder-config và vocab/bpe. Không chỉ lưu head
rồi bỏ mất encoder đã fine-tune. Giữ cả artifact khi tải về tích hợp predictor.

## Code và kiểm chứng

- GPU trainer: `kol/phobert_colab.py`.
- Build bundle/notebook: `scripts/build-colab-bundle.py`.
- Drive uploader hiện hành: `.local/upload-colab-training.py`; trạng thái trong
  `.local/colab-drive-20261219.json` khi upload hoàn tất.
- 320 pytest passed/54 skipped; tests bundle tampering/path, atomic persistence;
  smoke CPU với tokenizer thật kiểm chunk dài, pooling theo bài có gradient,
  FP16 bridge có gradient và safe checkpoint load. 14 file bundle và syntax code
  cells đã kiểm; không có file credential.

Các kiểm tra local không chứng minh GPU đã được Colab cấp, notebook đã được chạy
hay chất lượng model mới. Chỉ cập nhật kết quả GPU sau khi quan sát status/metrics
thật trong Drive hoặc output Colab. Hướng dẫn CPU và kết quả V1/V2 ở [docs 32](32-phobert-training.md).
