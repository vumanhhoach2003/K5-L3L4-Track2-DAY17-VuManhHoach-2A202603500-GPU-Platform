# S1 — Phân tích các lượt đo GPU

> Bản dự thảo kỹ thuật do Codex tổng hợp theo yêu cầu của học viên từ JSON và source đã có. Không phải lời xác nhận học viên tự viết. RULES.md yêu cầu học viên tự viết phân tích; cần đọc, kiểm chứng và biên tập bằng cách hiểu của mình trước khi nộp. Không sửa số đo để khớp giải thích.

## Bằng chứng và phạm vi

Môi trường là Colab Tesla T4, Python 3.13.16, PyTorch 2.14.1+cu130. Xem [STACK.md](STACK.md) và [env.json](../../results/env.json). Bộ benchmark và profiler được giữ nguyên. Các lượt đo dùng cùng MSSV `2A202603500`.

Raw benchmark ở [results/s1/](../../results/s1/); source từng tag ở [code_snapshots/](code_snapshots/). Script `python submission/verify_evidence.py` đối chiếu SHA256 rút gọn của snapshot với `config.pipeline_sha` trong từng benchmark. Các snapshot được gom lại sau khi đo, không được mô tả thành commit đã tồn tại trước thời điểm đo. Baseline trong gói bằng chứng là lượt 774,391 ảnh/s train và 1.817,690 ảnh/s infer; không dùng các số 727/1.736 từ một lượt khác từng xuất hiện trong trao đổi.

## Profile trước thay đổi

[profile_baseline_summary.json](../../results/s1/profile_baseline_summary.json) ghi median chờ dữ liệu `6,104766 ms` và chuyển dữ liệu cộng tính toán `17,416319 ms` mỗi bước. Tỷ lệ chờ dữ liệu trên tổng hai median khoảng 26%; đây chỉ là phép so sánh chỉ báo, không phải phân rã chính xác wall time toàn epoch. Profiler dùng vòng bước fp32 baseline nên không đo trực tiếp hiệu quả các thay đổi trong `train_one_epoch`.

Các giả thuyết cần kiểm tra là: chuẩn bị dữ liệu có thể chồng lấp bằng worker; batch inference 16 có thể chưa tận dụng GPU; gọi `loss.item()` mỗi bước train gây đồng bộ CPU/GPU. Mỗi giả thuyết được kiểm tra bằng benchmark có tag riêng.

## Bảng đo

Đơn vị throughput là ảnh/giây; epoch và cold là giây; p95 là mili giây. Số trong bảng được làm tròn để đọc, JSON gốc giữ nguyên độ chính xác.

| Tag | Train img/s | Epoch s | Tail loss | Infer img/s | p95 ms | Cold s | Agreement |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 774,391 | 12,913 | 1,913735 | 1.817,690 | 3,706 | 0,210574 | 1,000 |
| workers2 | 779,018 | 12,837 | 1,854272 | 1.695,518 | 8,540 | 0,276666 | 1,000 |
| workers0_control | 815,566 | 12,261 | 1,900226 | 1.814,155 | 3,744 | 0,188561 | 1,000 |
| infer_batch64 | 812,595 | 12,306 | 1,877915 | 1.845,959 | 7,705 | 0,326892 | 1,000 |
| deferred_loss | 928,439 | 10,771 | 1,823100 | 2.471,675 | 6,297 | 0,208863 | 1,000 |

## 1. workers2 — thay đổi không giúp ích

Nút thắt được nhắm đến là thời gian chuẩn bị batch. Thay duy nhất `NUM_WORKERS: 0 -> 2`, giữ batch train/infer bằng 16 và giữ xử lý ảnh như cũ. Giả thuyết là worker chuẩn bị ảnh trong khi GPU xử lý batch trước.

So với baseline, train chỉ tăng `779,018 / 774,391 = 1,006×`; inference giảm còn `0,933×`; p95 tăng từ 3,706 lên 8,540 ms và cold tăng. Một lượt đo chưa đủ xác nhận thay đổi train nhỏ là có ý nghĩa. Kết quả không ủng hộ giữ 2 worker trong cấu hình này.

Giải thích hợp lý là ảnh nhỏ và xử lý từng batch ít việc, trong khi process/IPC/lập lịch worker gây overhead; môi trường Colab chỉ báo 2 CPU. Đây là giả thuyết giải thích phù hợp số đo, chưa phải kết luận từ profile worker hoặc kiểm định thống kê. Không thể suy rộng rằng DataLoader nhiều worker luôn chậm.

## 2. workers0_control — đối chứng khi quay về 0 worker

Khôi phục duy nhất `NUM_WORKERS: 2 -> 0`, giữ nguyên các yếu tố khác. Source hash trùng baseline: `39106c29a962b173`.

Inference trở lại 1.814,155 ảnh/s, gần baseline 1.817,690; p95 trở lại khoảng 3,744 ms. Train đạt 815,566 ảnh/s dù code trùng baseline, cao hơn khoảng 5,3%. Điều này cho thấy có biến thiên giữa các lượt; không gán mọi khác biệt throughput cho thay đổi code. Lượt này là đối chứng, không coi là một kỹ thuật tối ưu độc lập.

## 3. infer_batch64 — thử batch inference lớn hơn

Từ đối chứng, đổi duy nhất `INFER_BATCH: 16 -> 64`; train vẫn batch 16 và worker 0. Giả thuyết là giảm số lượt gọi model trên mỗi ảnh và tăng lượng việc mỗi batch.

So với `workers0_control`, throughput inference tăng từ 1.814,155 lên 1.845,959 ảnh/s, khoảng 1,8%; p95 batch tăng từ 3,744 lên 7,705 ms. Throughput train gần như không đổi, phù hợp vì batch train không thay. Mức tăng inference nhỏ nên chưa đủ chứng minh tối ưu bền vững.

Batch 64 có thể phục vụ nhiều ảnh hơn mỗi lượt nhưng tăng thời gian chờ gom batch của một dịch vụ thực. Benchmark chưa đo thời gian gom batch hoặc network. Không dùng p95 theo batch để khẳng định SLO end-to-end của một request đã đạt.

## 4. deferred_loss — giảm đồng bộ khi thu thập loss

Giữ worker 0, batch train 16, batch infer 64 như `infer_batch64`. Thay cách thu thập loss: lưu `loss.detach()` trên thiết bị; đồng bộ khi log mỗi 100 bước; cuối epoch chuyển toàn bộ danh sách thành float CPU một lần. Giữ loss trả về là `list[float]`, không giữ đồ thị autograd của từng bước.

Train tăng từ 812,595 lên 928,439 ảnh/s, khoảng `1,143×`; epoch giảm từ 12,306 xuống 10,771 giây. Tail loss từ 1,877915 xuống 1,823100, không xấu hơn baseline; agreement inference đạt 100%. Cơ chế giảm các lần đồng bộ trong vòng train phù hợp với cải thiện quan sát được, nhưng vẫn cần chạy lặp để định lượng nhiễu.

Inference cũng tăng lên 2.471,675 ảnh/s. Vì thay đổi code nằm ở thu thập loss train, còn cấu trúc inference và batch giữ nguyên, không kết luận giảm `.item()` trực tiếp làm inference nhanh hơn. Các lượt có trọng số sau train khác nhau và biến thiên môi trường; chưa có repeated inference trên cùng checkpoint để tách các yếu tố này.

## Kết quả được export và giới hạn

Tag chọn là `deferred_loss`, được export vào [results/s1.json](../../results/s1.json): `X_gpu_img_s = 2471.675339029059`, `T_cold_s = 0.2088631029996577`. So baseline, train nhanh `1,199×`, inference nhanh `1,360×`; mọi tag có agreement 1,0. Agreement đo mức khớp với bản tham chiếu, không phải accuracy trên dữ liệu kiện hàng thực.

Cold start được đo theo timer trong benchmark: tạo model, nạp state vào model, chuẩn bị model và batch đầu. Đọc checkpoint bằng `torch.load` và tạo loader nằm trước timer; node provisioning, image pull và tải checkpoint qua mạng không thuộc số 0,209 giây. S3 phải phân biệt phạm vi này với cold start production.

Chưa đạt mục tiêu speed-up tạm thời của rubric cho T4; không thay số đo hay bộ chấm để vượt ngưỡng. Cần thêm phép đo lặp và profiling phục vụ nếu muốn tăng độ tin cậy hoặc tiếp tục tối ưu. Chi phí bộ nhớ của danh sách loss tăng theo số bước; với epoch dài nên thu thập theo đoạn thay vì giữ toàn bộ trên GPU.
