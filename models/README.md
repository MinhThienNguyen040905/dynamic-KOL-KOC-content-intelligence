# Model runtime

Docker mặc định lưu model Ollama trong `models/ollama/` (ngoài Git/build context).
Đặt `OLLAMA_MODELS_DIR` trong `.env` để tái sử dụng thư mục model đã có.
`scripts/prepare_docker.py --reuse-local-models` cấu hình lại mount đến
`.local/ollama-models/`; không sao chép hoặc tải lại hàng GB model.

`models-v2` kiểm tra model có sẵn trước khi tải model thiếu. Digest thực tế được AI
service kiểm tra qua `/ready` và ghi vào kết quả; không coi tag là bằng chứng chất lượng.
