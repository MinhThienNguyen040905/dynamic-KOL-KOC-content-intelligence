# KOL/KOC Content Intelligence

Mã nghiệp vụ Python nằm trong `src/kol/`, giữ tên import `kol` và lệnh `python -m kol.<module>`.
Metadata package ở `../../pyproject.toml`; chạy cài đặt và test từ repository root.

- V2: `drive_import`, `media_pipeline`, `ollama_service`, `v2_events`, `v2_worker`,
  `v2_streaming`, `v2_store`, `v2_api`.
- V1 tương thích: `replay`, `streaming`, `worker`, `ai`, `profiles`.
- SQL migration, taxonomy mirror và HTML được đóng gói cùng package.

Dockerfile nằm ở `../../base/`, DAG ở `../../dags/`, dữ liệu giữ tại `../../data/`.

Tool crawler ngoài repo phiên bản cũ còn tìm `<project-root>/src/kol/`. Khi gọi
`export-project`, truyền `--project-root` trỏ đến thư mục này và `--project-python`
trỏ đến Python của venv ở repository root. Validator vẫn dùng code chính thức ở
đây; không cần tạo bản sao schema hoặc sửa raw để tương thích.
