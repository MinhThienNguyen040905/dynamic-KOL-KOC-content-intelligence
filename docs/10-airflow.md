# Điều phối bằng Airflow

**16/12/2026:** Airflow quản lý lịch creator qua `kol_collection_schedule` (kiểm
tra mỗi phút, giữ chu kỳ riêng 6 giờ mặc định) và `kol_collection_run` (theo dõi
cào → pipeline → profile). Collector chỉ thực thi task, không tự lên lịch nữa.
Xem [hướng dẫn lịch creator](28-airflow-collection-scheduling.md).

Cập nhật **11/12/2026**: **Airflow 3.1.8 + CeleryExecutor + Redis**, theo yêu cầu tổ chức dự án giống mẫu SE363. Giữ Airflow 3; không đưa ABSA trở lại phạm vi.

## Thành phần

| Service | Vai trò |
| --- | --- |
| `airflow-postgres` | Metadata DB riêng, không trộn với DB nội dung |
| `redis` | Celery broker, queue ở volume `redis-data` |
| `airflow-init` | Migration và tạo auth lần đầu, không reset mật khẩu đã có |
| `airflow-api-server` | UI/API http://localhost:8080 và task execution API |
| `airflow-scheduler` | Lập lịch, gửi task đến Celery |
| `airflow-dag-processor` | Đọc/đăng ký DAG từ `dags/` |
| `airflow-worker` | Thực thi task, concurrency mặc định 1 |
| `airflow-triggerer` | Trigger cho deferrable task |

Dockerfile ở `base/airflow.Dockerfile`, dependency Celery/Redis dùng constraints đúng release. DAG mount read-only từ `dags/`, code từ `projects/kol_content_intelligence/src`; `PYTHONPATH` trỏ đúng thư mục này. Airflow không cài dependency Spark/AI vào môi trường riêng của mình.

Log task giữ ở named volume `airflow-logs`, metadata ở `airflow-postgres-data`, auth ở `airflow-auth`. `logs/` tại root dành cho export log local. JWT/config nhất quán giữa các thành phần. Cổng UI chỉ bind loopback, SimpleAuthManager hiện phục vụ local.

## Khởi động

```powershell
docker compose up -d --build
docker compose ps -a
docker compose logs --tail 60 airflow-init airflow-api-server airflow-scheduler airflow-worker
docker compose exec -T airflow-scheduler airflow config get-value core executor
docker compose exec -T airflow-scheduler airflow dags list-import-errors
docker compose exec -T airflow-scheduler airflow dags list
```

`airflow-init` exit 0 là bình thường. UI dùng user `admin`; mật khẩu khởi tạo lấy từ `AIRFLOW_ADMIN_PASSWORD` trong `.env`, mặc định local `airflow_local_dev`. Sửa biến sau lần đầu không tự sửa mật khẩu đã lưu. Không xóa auth/metadata volume để xử lý lỗi đăng nhập.

## Kiểm chứng Celery không gọi model

DAG `kol_system_check` có ba task kiểm tra API/database, AI readiness và Kafka V2. Không nhập bài mới hoặc gọi inference/STT.

```powershell
docker compose exec -T airflow-scheduler airflow dags unpause kol_system_check
docker compose exec -T airflow-scheduler airflow dags trigger kol_system_check
docker compose exec -T airflow-scheduler airflow dags list-runs kol_system_check --output json
```

Task phải được scheduler gửi qua Redis, Celery worker thực thi và báo thành công qua execution API. Healthcheck container đơn lẻ không thay minh chứng chạy task.

## Pipeline V2

DAG `kol_v2_pipeline` mặc định pause, `schedule=None`, một run đồng thời, timeout 12 giờ, không tự retry provider. Trigger qua UI với tham số:

```json
{"source_run":"TEN_RUN_DRIVE","limit":3,"stt":false,"ocr":false}
```

Task enqueue import → sensor chờ import/jobs/profile theo bài gốc. Không dùng số media thay số bài. Lỗi import/job làm DAG thất bại rõ ràng; sensor dùng reschedule để trả slot worker. Run ID ứng dụng được suy ổn định từ Airflow run ID. Xem [V2](19-v2-pipeline.md) trước khi bật STT/OCR hoặc tăng số bài.

Kafka, Spark, media worker và AI là service dài hạn do Docker quản lý. DAG điều phối lượt hữu hạn, không tạo consumer trùng hoặc xóa checkpoint. Khởi động container không tự trigger nhập Drive hoặc API trả phí.

## Replay V1

`kol_replay_pipeline` giữ hợp đồng V1 và input synthetic `data/samples/demo.jsonl`, lịch 15 phút nhưng pause khi tạo. Bật service V1 trước:

```powershell
docker compose --profile legacy up -d ai worker spark
docker compose exec -T airflow-scheduler airflow dags unpause kol_replay_pipeline
docker compose exec -T airflow-scheduler airflow dags trigger kol_replay_pipeline
docker compose exec -T airflow-scheduler airflow dags pause kol_replay_pipeline
```

Workflow kiểm tra service → validate manifest/checksum → publish Kafka → sensor chờ raw/kết quả → tổng kết. Retry cùng DAG run giữ event/run ID; run khác tách riêng. Không đưa JSONL V2 vào replay/checkpoint V1.

## Vận hành

```powershell
docker compose logs --tail 100 airflow-worker airflow-scheduler airflow-dag-processor
docker compose exec -T redis redis-cli ping
docker compose stop
```

`docker compose down` giữ volumes; không dùng `down -v` để sửa lỗi. Chỉ tăng `AIRFLOW_WORKER_CONCURRENCY` sau khi đo RAM/CPU cùng Spark/Ollama. Tham khảo [Docker Compose Airflow 3.1.8](https://airflow.apache.org/docs/apache-airflow/3.1.8/howto/docker-compose/).
