# Airflow quản lý lịch thu thập creator

Từ 16/12/2026, Airflow sở hữu lịch thu thập; collector không còn tự gọi scheduler.
Chu kỳ từng creator vẫn lưu ở `v2_watches.interval_hours`, mặc định 6 giờ/10 bài.
Đăng ký, tạm dừng và tiếp tục nguồn vẫn thao tác trên dashboard. Giữ nguyên
`next_run_at` khi chuyển cơ chế, không thu bù mọi khoảng thời gian máy tắt.

## Hai DAG

| DAG | Lịch và nhiệm vụ |
| --- | --- |
| `kol_collection_schedule` | Mỗi phút gọi API dispatch nguồn đến hạn, tạo workflow riêng cho từng collection task |
| `kol_collection_run` | Không có cron; được DAG lịch kích hoạt, chờ cào kết thúc rồi chờ kết quả canonical/profile |

Một phút là nhịp kiểm tra lịch, **không phải cào mỗi phút**. Khi nguồn đến hạn và
không có task queued/running, transaction tạo task mới và đặt lần kế tiếp bằng
thời điểm dispatch + chu kỳ của nguồn. Lượt mới vẫn có thể bị hoãn vì backpressure,
collector offline hoặc nguồn chưa sẵn sàng; thời điểm đến hạn không bảo đảm bắt đầu đúng giây.

Collector nhận task từ PostgreSQL, giữ budget tải/media, claim/lease, chống trùng,
checkpoint từng bài và bàn giao outbox hiện có. Kafka/Spark/worker AI tiếp tục chạy
liên tục; Airflow không tạo consumer hay gọi model trực tiếp. Sensor dùng
`mode=reschedule`, không giữ slot Celery trong khi chờ.

Workflow `collection__<task_id>` có hai bước:

1. `wait_for_collection`: chờ completed/partial; failed/cancelled báo lỗi.
2. `wait_for_content_profile`: chờ receipt normalization và desired job của các
   bài accepted hoàn tất. Job lỗi báo failed; partial/quarantine báo failed sau
   khi bài accepted được xử lý, không che lỗi nguồn bằng số bài đã có nhãn.

`needs_review` là kết quả xử lý hoàn tất hợp lệ nhưng không có nhãn đóng góp.
Lượt completed không có bài mới cũng có thể thành công. Không suy chất lượng AI
từ màu xanh của DAG. Workflow timeout tối đa 12 giờ; hết timeout không hủy/xóa
collection hoặc job đang chạy. Xem tiến độ thật trong dashboard/API trước khi retry.

## Retry, pause và chuyển tiếp

Migration `009_airflow_collection.sql` thêm `v2_collection_dispatches`, lưu batch
task ID bất biến theo Airflow run ID. Retry dispatch trả lại batch cũ, không
đẩy lịch hoặc cào thêm. Trigger dùng run ID xác định và
`skip_when_already_exists=True`, không reset workflow cũ. Dispatcher nhận tiếp
task queued/running chưa được gắn batch từ trước khi chuyển cơ chế.

Khóa transaction và unique index vẫn ngăn hai task active cùng watch. Khi pause,
task queued chuyển cancelled; task đang chạy dừng qua heartbeat như trước. Resume
đặt nguồn đến hạn ngay; task cancelled giữ nguyên, lần sau tạo task/workflow mới.
Lease bị ngắt được collector phục hồi tối đa 3 attempts; dispatcher đánh failed
khi hết lease/budget. Airflow không retry provider STT hoặc model vô hạn.

API mới dưới `/v2/pipeline/automation`:

- `POST /dispatch`, body `{"dispatch_id":"AIRFLOW_RUN_ID"}`: dispatch có tác động
  thật, chỉ workflow lịch gọi trong vận hành bình thường.
- `GET /tasks/{task_id}/progress`: trạng thái collection, accepted/quarantine,
  pending/completed/failed và complete; read-only.
- `GET /status`: thêm scheduler owner=airflow, DAG ID và heartbeat của dispatch
  mới nhất; quá 3 phút không có batch mới thì online=false. Đây là bằng chứng API
  đã nhận dispatch, không thay healthcheck toàn bộ Airflow hoặc trạng thái DAG trigger.

## Triển khai và vận hành

Build ứng dụng mới, dừng collector cũ, áp dụng migration 009 rồi recreate API và
collector. Giữ migration 001–008 nguyên vẹn; không xóa volume/checkpoint hoặc
đổi lịch nguồn. DAG mount sẵn từ `dags/`, không cần build lại Airflow.

Hai DAG mới mặc định pause khi tạo. Sau khi API/migration đã sẵn sàng:

```powershell
docker compose exec -T airflow-scheduler airflow dags unpause kol_collection_run
docker compose exec -T airflow-scheduler airflow dags unpause kol_collection_schedule
docker compose exec -T airflow-scheduler airflow dags list-runs kol_collection_schedule -o json
```

Mở Airflow http://localhost:8080, tìm hai DAG trên để xem từng lượt, log và lỗi.
DAG lịch không chờ inference nên nguồn chậm không chặn lần kiểm tra lịch tiếp theo.
DAG theo dõi giới hạn 32 run active; vượt giới hạn sẽ chờ Airflow, collector vẫn
chịu budget riêng. Chưa benchmark ở quy mô nhiều nguồn.

Pause DAG lịch ngừng tạo lượt mới; **không hủy task đã giao**. Muốn dừng một
nguồn, pause watch trên dashboard. Pause riêng DAG theo dõi không dừng cào/AI đã
giao; phải giữ DAG này unpaused để quan sát tiến độ. Không bật lại scheduler trong
collector khi Airflow lỗi: kiểm tra API, DAG pause/import errors và Celery.

## Kiểm chứng

```powershell
python -m pytest -q tests/test_collection_workflow.py
python scripts/check_streaming.py tests/test_automation.py tests/test_streaming.py tests/test_creator_profiles.py tests/test_dashboard_status.py
node scripts/check_dashboard.cjs
docker compose exec -T airflow-scheduler airflow dags list-import-errors -o json
```

DB tests dùng schema tạm; kiểm tra retry batch, chuyển lịch, pause/resume, lease,
receipt và canonical. Sensor tests dùng dữ liệu giả; kiểm tra DAG import và lượt
Celery thật phải báo riêng. Không ép nguồn đến hạn hoặc gọi crawl/model/STT chỉ
để kiểm tra chuyển lịch. Minh chứng triển khai cụ thể nằm trong PROJECT_CONTEXT.md.
