# Train PhoBERT cho chủ đề bài viết

Đã chuẩn bị notebook để tiếp tục từ checkpoint V2 trên GPU; trạng thái và hướng
dẫn chạy nằm tại [training trên Colab](33-colab-training.md).

Thiết lập 19/12/2026 theo yêu cầu người dùng. **Đã train thành công baseline lúc
20:36** bằng PhoBERT local do người dùng tải từ nguồn chính chủ, kiểm checksum
đúng revision. Trước đó tải trực tiếp bị gated HTTP 401 và CLI đăng nhập bị Windows
Application Control chặn; không đổi chính sách hoặc dùng mirror. Hướng dẫn tải
bằng trình duyệt bên dưới giữ cho lần chuyển máy.

Checkpoint: `C:/Users/nguye/AppData/Local/kol-phobert/checkpoints/phobert-broad-v1-local-20261219-r2/`.
Đã nạp lại head + normalization và tái tính test metrics khớp. Bản report trong
`data/training/phobert-broad-v1-20261219/training-metrics.json`, pointer ở
`checkpoint-reference.json`. Head SHA256:
`20362176890563fed50ac3dc0aff2f7c3913d18c73087001baf2e543d44a1ddc`.

| Chỉ số | Kết quả |
| --- | --- |
| Dev micro-F1 | 0.58687 |
| Test micro-F1 | 0.45018 |
| Test macro-F1 (16 nhãn, gồm nhãn không có support) | 0.31899 |
| Test exact match | 0.37589 |
| Test không nhãn nào vượt ngưỡng | 0.31915 |

150 epoch train head, best weights theo dev loss; threshold 0.775 chọn trên dev.
Điểm còn hạn chế và chỉ đo đồng thuận với nhãn AI; chưa thay model chính. Nhánh
trained trong ứng dụng vẫn chưa cấu hình predictor thật.

## Bản đầu và dữ liệu

Máy hiện Intel Iris Xe, RAM khoảng 16GB; chưa thấy GPU NVIDIA. Bản đầu giữ nguyên
encoder `vinai/phobert-base` revision
`ce23bbd954438fd5299906435183a8f9c93d009a`, train lớp linear sigmoid đa nhãn trên
CPU cho **16 nhóm chủ đề lớn**. Đây là baseline học lớp phân loại, chưa fine-tune
toàn bộ encoder và chưa học các nhánh con. Đa nhãn/ngừng ở cha vẫn là thiết kế
thử nghiệm theo cây draft-0.2, không phải taxonomy đã được giảng viên duyệt.

Nguồn `data/annotations/drive-all-fast-auto-20261219/labels.jsonl`: 1647 classified,
loại 218 bài có nhãn chỉ dựa ảnh; 1429 bài còn lại có text được sử dụng bởi teacher.
Nguồn chữ chủ yếu title/description, không có STT/OCR mới. Gom caption trùng hoặc
Jaccard từ >=0.85 (với >=6 từ), loại 7 bản sao và 2 bài xung đột nhãn cùng chữ.
Dataset `data/training/phobert-broad-v1-20261219/`: **1420 mẫu**, train 1137,
dev 142, test 141. Gom nhóm trước rồi chia theo thời gian nguồn 80/10/10; mỗi nhóm
chỉ giữ một mẫu. Creator có thể xuất hiện ở nhiều tập: không phải creator holdout.
URL/@mention bị bỏ khỏi đặc trưng; creator/id/time chỉ dùng audit/chia tập.

Nhãn vẫn `llm_proposal`, là weak supervision AI. Các bài mixed text/image có thể
chứa thông tin ảnh không thể khôi phục từ chữ. Một số nhóm rất ít mẫu (health chỉ
4 train), test không có health/nature_pets. Báo cáo per-label support, micro-F1 và
macro-F1 là mức đồng thuận với nhãn AI, **không phải độ chính xác ground truth**.
Chưa có tập test được người kiểm chứng độc lập.

## Tiền xử lý và môi trường

Encoder nhận input tách từ. PyVi native CRF bị Application Control của Windows
chặn; không thay đổi chính sách máy. Đã chuyển sang VnCoreNLP 1.2 Java wseg,
revision `62bbc58fe5d113c898eae112656be97dcf50b3a0`, tải ba file chính chủ và
kiểm checksum. Java có sẵn; helper `scripts/java/SegmentCorpus.java` giữ ranh giới
mỗi bài dù có nhiều câu. Đã chạy tách từ thật cho 1420 bài. Không cắt bài dài:
chia token thành đoạn 254 + BOS/EOS <=256, masked mean rồi gộp theo số token.
Feature cache gắn model revision/policy/text. Mean/std normalization chỉ fit train.

Venv, encoder/cache và checkpoint đặt ở **`%LOCALAPPDATA%/kol-phobert/` trên C:**
để tránh ổ D còn khoảng 6GB. Không cài PyTorch vào runtime/app venv; không đổi
model hệ thống, bật bình luận hoặc khởi động lại stack.

Chuẩn bị khi chuyển máy (Java 11+ đã cài):

```powershell
$trainingRoot = Join-Path $env:LOCALAPPDATA 'kol-phobert'
.\.venv\Scripts\python.exe -m venv "$trainingRoot/venv"
& "$trainingRoot/venv/Scripts/python.exe" -m pip install --upgrade pip
& "$trainingRoot/venv/Scripts/python.exe" -m pip install torch==2.10.0 --index-url https://download.pytorch.org/whl/cpu
& "$trainingRoot/venv/Scripts/python.exe" -m pip install -r config/training-requirements.txt
& "$trainingRoot/venv/Scripts/hf.exe" auth login
```

Đăng nhập bằng token có quyền đọc model sau khi tài khoản được cấp quyền; không
gửi token vào chat hoặc lưu trong dataset/Git. Các bước môi trường trên đã chạy
trên máy hiện tại và đã có model local. Hai output thất bại trước đó ở
`checkpoints/phobert-broad-v1-20261219{,-r2}` có status blocked, **không có weights**.

Chạy train sau khi có quyền:

```powershell
.\scripts\train-phobert.ps1
```

**Nếu Windows Application Control chặn `hf.exe`:** không tắt chính sách hoặc chạy
lại executable bị chặn bằng cách khác. Đăng nhập bằng trình duyệt, hoàn tất quyền
truy cập model, rồi tải 4 file từ
[revision chính chủ đã ghim](https://huggingface.co/vinai/phobert-base/tree/ce23bbd954438fd5299906435183a8f9c93d009a):
`config.json`, `vocab.txt`, `bpe.codes`, `pytorch_model.bin` (file weights khoảng
543 MB). Đặt chung tại `%LOCALAPPDATA%/kol-phobert/base-model/`. Sau đó:

```powershell
.\scripts\train-phobert.ps1 -BaseDirectory "$env:LOCALAPPDATA/kol-phobert/base-model"
```

Luồng local kiểm kích thước/checksum từng file đúng metadata revision chính chủ
trước khi nạp; không cần token cho encoder local, không tải mirror hoặc bỏ gate.
`AutoModel`/tokenizer dùng local_files_only. VnCoreNLP vẫn chỉ tải từ repo chính
chủ khi thiếu, có checksum. Test xác nhận file thiếu/sai revision bị từ chối.
Launcher tự chọn thư mục `base-model` này nếu đã có weights, bao gồm khi train tiếp.

Launcher tạo output version theo timestamp. 150 epoch chỉ train head; chọn weights
bằng dev loss, chọn threshold toàn cục bằng dev micro-F1; test chỉ đánh giá sau đó.
Lưu `head.safetensors`, normalization, config/model/tree/dataset digest, metrics
và status. Encoder chính chủ vẫn ở cache revision đã ghim; cần giữ cả cache khi
chuyển máy hoặc tải lại bằng tài khoản được phép. `finished` chỉ có sau khi đã lưu
weights và metrics. Chưa có predictor HTTP, chưa bật trained trong hệ thống; xem
[hợp đồng tích hợp](30-trained-classifier.md).

## Train sâu hơn trên CPU

**Đã hoàn tất 21:27 ngày 19/12:** chạy 4 epoch rồi early stop vì 3 epoch sau
không vượt epoch 1. Chọn epoch 1, không lấy epoch cuối một cách mặc định.
Checkpoint mới:
`C:/Users/nguye/AppData/Local/kol-phobert/checkpoints/phobert-broad-v2-tail2-20261219/`.
Đã kiểm nạp lại delta hai block + head/normalization, tính lại test metrics khớp;
query weights ở cả block 10 và 11 thực sự đổi so với model base. Tổng tham số
được cập nhật **14.188.048**. Checkpoint v1 giữ nguyên.

| Chỉ số | V1 frozen + head | V2 fine-tune hai block cuối |
| --- | --- | --- |
| Dev micro-F1 | 0.58687 | 0.60498 |
| Test micro-F1 | 0.45018 | 0.51389 |
| Test macro-F1 (16 nhãn) | 0.31899 | 0.36598 |
| Test exact match | 0.37589 | 0.41844 |
| Test không nhãn nào vượt ngưỡng | 0.31915 | 0.19149 |

Các điểm vẫn đo đồng thuận với nhãn AI trên cùng test nhỏ, không phải ground
truth độc lập hoặc bằng chứng sẵn sàng production. Chưa bật predictor/model
trained trong hệ thống. Report và pointer V2 trong dataset:
`training-metrics-v2-tail2.json`, `checkpoint-reference-v2-tail2.json`.
Lịch sử dev micro-F1: epoch0 0.58874 (sau FP16 prefix/ngưỡng được xét lại),
epoch1 0.60498, epoch2 0.59109, epoch3 0.59441, epoch4 0.58929.

Theo yêu cầu train thêm ngày 19/12, module `kol.phobert_finetune` cho hai block
encoder cuối (index 10/11) và head học bằng gradient; 10 block đầu frozen.
Command:

```powershell
.\scripts\train-phobert.ps1 -FineTuneEncoder -MaxEpochs 8 -ContinueFrom "$env:LOCALAPPDATA/kol-phobert/checkpoints/phobert-broad-v1-local-20261219-r2"
```

Tối đa 8 epoch, dừng sau 3 epoch không cải thiện dev micro-F1 (dev loss để phân
xử khi bằng điểm); baseline epoch0 là một ứng viên được giữ. Threshold chọn trên
dev, test chỉ chạy sau khi chọn checkpoint. Không ép train tới hết nếu overfit.
AdamW: LR encoder 1e-5, head 1e-4, gradient accumulation 8 bài, clip norm 1.

Cache hidden từ 10 block đầu ở FP16 trên C để giải phóng encoder frozen trước khi
train; block cuối/head tính gradient FP32. Chuỗi dài giữ mọi token/chunk như bản
đầu. Delta hai block lưu `encoder-tail.safetensors`, cùng head/normalization/config
và history; cần giữ model base chính chủ. Predictor tương lai phải tái hiện cả
FP16 round-trip ở ranh giới prefix, không dùng nhầm feature cache của encoder cũ.
Launcher tự chọn luồng này khi ContinueFrom trỏ checkpoint có encoder adapted;
head-only từ chối kiểu checkpoint đó để tránh bỏ qua delta encoder.

Máy thiếu RAM nên tạm dừng đúng hai service annotation-ai/ollama-v2 đang rảnh trong
lượt chạy; khởi động lại sau đó, không xóa volume hoặc khởi động toàn stack.
Đã khởi động lại hai service này sau khi V2 fine-tune hoàn tất.

## Khi cào thêm dữ liệu

Gán nhãn dữ liệu mới và tạo bản labels tổng hợp giữ content/revision/provenance.
Tạo dataset version mới, giữ cả dữ liệu cũ để replay và khóa nhóm dev/test cũ:

```powershell
.\.venv\Scripts\python.exe -m kol.training_data --labels PATH_LABELS_TONG_HOP --output data/training/phobert-broad-v2 --previous data/training/phobert-broad-v1-20261219
.\scripts\train-phobert.ps1 -Dataset data/training/phobert-broad-v2 -ContinueFrom PATH_CHECKPOINT_V1
```

Model mới nạp lại head cũ, learning rate nhỏ hơn và dùng cả train cũ/mới; đây là
fine-tune head tiếp với optimizer mới, không phải resume optimizer giữa epoch.
Code từ chối nếu mất mẫu train cũ, đổi tokenizer/feature policy/tree/label mapping
hoặc thay dev/test. Nhóm mới vào train, nhóm trùng giữ split cũ; nếu dữ liệu mới
nối hai nhóm thuộc hai split khác nhau thì dừng để xử lý phiên bản dataset.
Không tự mở rộng head cho nhãn/cây mới và không tự thay checkpoint đang phục vụ.

Kiểm chứng: `tests/test_training_data.py` kiểm lọc nhãn ảnh, provenance, dedup,
conflict, split khóa, URL/mention và token chunk không mất dữ liệu. Các test không
chứng minh model đã train hoặc chất lượng dự đoán.
Full suite cuối 316 passed/54 skipped; smoke venv training thật với encoder giả xác
nhận train/lưu/nạp head để train tiếp hoạt động. Artifact synthetic riêng không
được dùng như checkpoint PhoBERT hoặc kết quả đánh giá dữ liệu thật.
Lượt thật sau đó đã chạy đủ 1420 feature và train 150 epoch thành công. Đã sửa
tokenizer trả tensor 1D bằng cách thêm batch dimension trước encoder; có bằng
chứng chạy inference thật toàn bộ corpus và kiểm tra nạp checkpoint/test metrics.
