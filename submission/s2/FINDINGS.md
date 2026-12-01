# S2 — Kết quả xử lý song song và autoscaling

> Bản dự thảo kỹ thuật do Codex tổng hợp từ kết quả thật theo yêu cầu học viên. Phần giải thích được AI hỗ trợ, không được nhận là bài tự viết chưa qua kiểm chứng. RULES.md yêu cầu học viên tự viết phân tích; cần đọc và biên tập trước khi nộp.

## Dự đoán và matrix

Môi trường: Windows 11, Python 3.15.2, 12 CPU logic; `n_workers = 8`. [Dự đoán](predictions.yaml) được lưu tại commit `eeb8ebb` trước matrix; file có khai AI hỗ trợ và giả định CPython bật GIL. Hash ghi trong [matrix.json](../../results/s2/matrix.json) khớp file dự đoán hiện tại. Dự đoán không được sửa sau khi đo.

Speed-up `S = T_sequential / T_mode`. Matrix có 12 ô, gồm 3 ô tuần tự làm mốc và 9 ô dưới đây. Số đo làm tròn ba chữ số thập phân.

| Workload | Mode | Dự đoán S | Đo S | Thời gian s |
|---|---|---:|---:|---:|
| W1 Python CPU | threads | 0,900 | 0,997 | 1,324689 |
| W1 Python CPU | processes | 3,000 | 1,626 | 0,812458 |
| W1 Python CPU | async | 1,000 | 1,013 | 1,304043 |
| W2 SHA256 | threads | 3,000 | 6,446 | 0,208612 |
| W2 SHA256 | processes | 2,000 | 2,230 | 0,603075 |
| W2 SHA256 | async | 1,000 | 0,983 | 1,368042 |
| W3 IO | threads | 7,000 | 8,149 | 0,863039 |
| W3 IO | processes | 4,000 | 5,355 | 1,313337 |
| W3 IO | async | 7,500 | 7,957 | 0,883864 |

Thời gian tuần tự W1/W2/W3 lần lượt là 1,320680 / 1,344736 / 7,032729 giây.

W1 threads gần 1×, phù hợp giới hạn thực thi bytecode Python khi GIL bật; chi phí threads không tạo speed-up đáng kể. W1 processes thấp hơn dự đoán 3×: chỉ có 16 task, tổng chạy tuần tự khoảng 1,32 giây, nên spawn, import và giao tiếp chiếm tỷ lệ lớn. CPU logic không tương đương cùng số core vật lý độc lập. Chưa có profile chi phí từng thành phần nên đây là giải thích có cơ sở, chưa phải phép đo riêng overhead.

W2 threads tốt hơn dự đoán: `hashlib` nhả GIL khi xử lý các block lớn, cho phép phần C tính song song; tránh overhead khởi động process. W2 processes cũng nhanh hơn tuần tự nhưng kém threads. Async của W1/W2 gọi hàm CPU đồng bộ trực tiếp trong event loop; không có điểm chờ IO để chồng lấp, nên gần 1×.

W3 dành phần lớn thời gian chờ server, nên threads và async chồng lấp IO tốt. Processes cũng chồng lấp IO nhưng có overhead khởi động. Threads đo 8,149× với 8 worker không chứng minh mở rộng CPU vượt tuyến tính: đây là benchmark IO có scheduling, độ trễ và nhiễu đo; cần lặp để đánh giá sai số. Async và threads trong một lượt này gần nhau, không có bằng chứng async luôn nhanh hơn.

## Spawn, pickle và thứ tự kết quả

`demo_spawn.py` chuyển phần tạo pool vào `main()` có guard `if __name__ == '__main__'`; import module trong process con không tạo pool lặp. Giữ start method `spawn`.

`run_processes` dùng hàm hỗ trợ `_call_task` ở cấp module thay lambda và truyền hàm/task qua `map`; pool dùng context spawn rõ ràng. `run_async` dùng semaphore giới hạn số task đang chạy và `gather` giữ thứ tự đầu vào. Ba test riêng xác nhận spawn trả đúng thứ tự, async hoàn tất khác thứ tự vẫn trả đúng thứ tự, concurrency không quá giới hạn và danh sách rỗng hoạt động. Bộ kiểm tra có sẵn cùng các test mới đạt 14/14.

## Scaling W1 và Amdahl

Nguồn: [scale_w1_processes.json](../../results/s2/scale_w1_processes.json). Đây là thí nghiệm riêng với mốc một process, khác mốc tuần tự của matrix.

| n | T(n), s | S(n) = T(1)/T(n) | S(n)/n |
|---:|---:|---:|---:|
| 1 | 1,458505 | 1,000 | 100,0% |
| 2 | 0,933966 | 1,562 | 78,1% |
| 4 | 0,662200 | 2,203 | 55,1% |
| 8 | 0,666651 | 2,188 | 27,3% |

Fit `T(n)/T(1) = s + (1-s)/n` bằng bình phương tối thiểu trên n = 2, 4, 8, giữ mốc T(1) cố định. Đặt `x = 1 - 1/n`, `y = T(n)/T(1) - 1/n`, ta có `s = Σxy/Σx² = 0,325556`.

Nếu mô hình giữ đúng ở n lớn, trần lý tưởng `1/s` khoảng 3,072×. Đây là tỷ lệ tuần tự hiệu dụng của thí nghiệm, gộp cả spawn/IPC và overhead; không có nghĩa chính xác 32,56% source code là tuần tự. Fit không mô tả overhead phụ thuộc n hoặc tranh chấp tài nguyên. Trong các điểm đã đo, 4 process nhanh hơn 8 một chút; chưa có đo lặp để khẳng định khác biệt nhỏ đó bền vững.

## Shard

Chia theo toàn bộ `parcel_id`, băm SHA256 ổn định và lấy modulo số worker. Tránh `hash(str)` thay đổi giữa process và tránh khóa tiền tố kho gây lệch dữ liệu.

[shard.json](../../results/s2/shard.json) ghi 6.000 kiện được xử lý đúng một lần, 0 mất, 0 trùng. Tải worker là 1.513 / 1.485 / 1.464 / 1.538 kiện; `imbalance = 1538 / (6000/4) = 1,025333`, đạt ngưỡng ≤ 1,25.

Modulo hash cố định không phải consistent hashing: thay số worker có thể chuyển nhiều khóa sang worker khác. Thí nghiệm này chứng minh chia đúng với tập dữ liệu và số worker đã đo; không chứng minh worker xử lý idempotent hoặc broker exactly-once trong production.

## Hai policy autoscale

Nguồn: [autoscale_cpu_sim.json](../../results/s2/autoscale_cpu_sim.json), [autoscale_queue_sim.json](../../results/s2/autoscale_queue_sim.json). Cùng seed 1667 và `cold_s = 0,2088631029996577` từ S1. Đây là discrete-time simulation; không nhận là kết quả live cluster.

| Chỉ số | CPU | Queue |
|---|---:|---:|
| Số task đã phục vụ | 2.305 | 2.305 |
| p95 wait, s | 204 | 1 |
| Tỷ lệ vi phạm wait SLO 2 s | 95,0976% | 0% |
| Worker-seconds | 290 | 460 |
| Late task-seconds | 227.372 | 0 |
| Chi phí tổng hợp | 45.764,4 | 460 |
| Số lần thay đổi scale | 0 | 9 |

Chi phí `C = worker_seconds + 0,2 × late_task_seconds`; không phải USD. Queue dùng thêm 170 worker-giây, tăng khoảng 58,6% tài nguyên, nhưng giảm chi phí tổng hợp khoảng 99,0% do tránh chờ quá SLO.

Policy CPU nhắm 60% CPU, trong khi worker IO của simulation sử dụng tối đa khoảng 15% CPU nên không tăng worker dù backlog tăng. Policy queue ước lượng arrival rate từ biến thiên backlog cộng service rate, làm mượt theo thời gian; tính năng lực thoát backlog trên horizon ít nhất bằng một khoảng quyết định hoặc cold start. Desired là tổng worker gồm Ready và Starting, tránh cộng trùng worker đang khởi động. Lịch sử recommendation trì hoãn scale-down để giảm dao động.

Policy có dùng CPU quy đổi thành mức bận với đặc tính 15% của workload lab để ước lượng service rate; tín hiệu scale chính vẫn là backlog. Giả định này cần hiệu chỉnh khi thay workload, không nên coi là policy queue tổng quát cho mọi hệ thống. Benchmark public kiểm cold 10–40 giây cho thấy đạt tiêu chí chi phí; điểm seed ẩn và production chưa được xác nhận.

S2 chỉ chứng minh cơ chế hàng đợi phản ứng tốt hơn CPU cho workload IO này. Không dùng p95 1 giây để chứng minh SLO 200 ms của S3, vì khác workload, độ phân giải simulation và phạm vi latency.

## Tái kiểm

Chạy `python submission/verify_evidence.py` để đối chiếu hash và tính các tỷ lệ trên từ JSON gốc. Chạy `python run.py grade` để tự kiểm; điểm script không thay thế phần TA và vấn đáp. Không thay dự đoán hoặc raw JSON sau khi xem kết quả.
