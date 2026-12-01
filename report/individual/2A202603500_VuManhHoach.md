# Báo cáo tổng hợp · Lab 17 · Vũ Mạnh Hoạch

> Bản dự thảo kỹ thuật do Codex biên soạn theo yêu cầu học viên từ bằng chứng trong phiên. Không phải tuyên bố học viên tự viết hoặc tự thực hiện mọi thao tác. RULES.md yêu cầu báo cáo tự viết; cần kiểm chứng và biên tập trước khi nộp. Không có trải nghiệm cá nhân hư cấu.

## 1. Thông tin và nguồn bằng chứng

- Họ và tên: Vũ Mạnh Hoạch.
- MSSV: 2A202603500.
- Bài lab: K5, L3/L4, Track 2, Day17. Mã lớp cụ thể và email chưa được cung cấp nên không suy đoán.
- [Repo cá nhân](https://github.com/vumanhhoach2003/K5-L3L4-Track2-DAY17-VuManhHoach-2A202603500-GPU-Platform).
- Ngày đo ghi nhận: 2026-12-01. Ngày học và deadline chính thức theo lịch lớp/LMS.
- S1: Colab Tesla T4, Python 3.13.16, PyTorch 2.14.1+cu130; xem [env.json](../../results/env.json).
- S2: Windows 11, Python 3.15.2, 12 CPU logic; xem [local.json](../../results/local.json).
- S1 lấy từ gói S1_evidence_20261201_151738.zip do học viên cung cấp, không dùng fixture. [Biên nhận nhập](../../submission/s1/import_receipt.json) lưu hash archive và các file.

## 2. Phạm vi và kết quả chính

S1 đo baseline/profile rồi thử worker, batch inference và giảm đồng bộ khi ghi loss. S2 sửa starter, đo matrix/scaling/shard và replay hai policy. S3 dùng số đo để xây dựng thiết kế phân loại ảnh kiện hàng; tải và API capacity là giả định, không phải kết quả triển khai.

| Phần | Kết quả | Giới hạn |
|---|---|---|
| GPU | Train 928,439 ảnh/s; infer 2.471,675 ảnh/s; agreement 100% | Chưa đo lặp/accuracy kiện thật |
| Matrix | 12/12 ô chạy; W2 threads 6,446×, W3 async 7,957× | Workload lab trên một laptop |
| Scaling | W1 khoảng 2,20× với 4 process; Amdahl s hiệu dụng 0,325556 | Fit gộp overhead |
| Shard | 6.000 kiện đúng một lần, imbalance 1,025333 | Chưa chứng minh exactly-once production |
| Autoscale | Queue p95 wait 1 s; CPU 204 s, cùng seed/cold | Simulation, chưa chạy live |
| Thiết kế | Hai tầng, sizing, bốn manifest, bốn failure modes | Chưa build image/deploy Kubernetes |

## 3. Bằng chứng S1

[STACK.md](../../submission/s1/STACK.md), [OPTIMISE.md](../../submission/s1/OPTIMISE.md), [raw benchmark/profile](../../results/s1/), [source snapshots](../../submission/s1/code_snapshots/) và [S1 export](../../results/s1.json).

Baseline của gói bằng chứng đạt 774,391 ảnh/s train và 1.817,690 ảnh/s infer. Tag export deferred_loss nhanh hơn baseline 1,199× train và 1,360× infer. workers2 không cải thiện train đáng kể và làm inference giảm; kết quả âm được giữ nguyên. Chưa đủ bằng chứng gán cải thiện inference của tag cuối trực tiếp cho thay đổi thu thập loss train.

Snapshot khớp hash benchmark. Snapshot/commit local được gom sau phép đo Colab, không phải bằng chứng commit từng tag đã tồn tại trước khi đo. Muốn tái đo phải dùng source tương ứng và giữ tag/bằng chứng mới riêng.

## 4. Bằng chứng S2

- [Dự đoán](../../submission/s2/predictions.yaml), commit eeb8ebb trước matrix, có khai AI hỗ trợ.
- [FINDINGS.md](../../submission/s2/FINDINGS.md): dự đoán so với đo, Amdahl, shard và policy.
- [Matrix](../../results/s2/matrix.json), [scaling](../../results/s2/scale_w1_processes.json), [shard](../../results/s2/shard.json).
- [CPU simulation](../../results/s2/autoscale_cpu_sim.json), [queue simulation](../../results/s2/autoscale_queue_sim.json), [S2 export](../../results/s2.json).
- Code: [executors](../../lab/s2/executors.py), [spawn](../../lab/s2/demo_spawn.py), [shard](../../lab/s2/shard.py), [policy](../../lab/s2/policy.py).

Spawn đã chạy thành công với dãy bình phương [0, 1, 4, 9, 16, 25, 36, 49]. Hash dự đoán khớp matrix, không đổi dự đoán sau đo. Queue dùng nhiều worker-giây hơn nhưng loại bỏ late-task-seconds trong replay này: chi phí tổng hợp giảm từ 45.764,4 xuống 460, không phải USD.

## 5. Bằng chứng S3

- [design.yaml](../../submission/s3/design.yaml): số máy đọc và nguồn giả định.
- [DESIGN.md](../../submission/s3/DESIGN.md): đủ tám câu hỏi.
- Manifest: [config/PVC](../../submission/s3/manifests/01-config.yaml), [API](../../submission/s3/manifests/02-api.yaml), [inference](../../submission/s3/manifests/03-inference.yaml), [autoscaling](../../submission/s3/manifests/04-autoscaling.yaml).
- [Giới hạn cần review](../../submission/s3/REVIEW_NOTES.txt).

Học viên chọn ứng dụng phân loại kiện hàng. Kịch bản 100 camera, peak 2.000 ảnh/s, trung bình 500 ảnh/s và SLO 200 ms do AI đề xuất, chưa có xác nhận bằng dữ liệu kinh doanh. Sizing nháp có 6 API replica và 2 T4 ở peak; GPU-only cost 9,80 USD/ngày theo lịch giả định, chưa phải tổng chi phí dịch vụ.

## 6. Quyết định kỹ thuật và vấn đáp

Giữ spawn và hàm cấp module để pickle; dùng semaphore/gather giới hạn async và giữ thứ tự; SHA256 trên toàn parcel ID giúp chia ổn định; scale queue phản ứng với IO backlog thay vì chỉ nhìn CPU.

Phép tính có thể đối chiếu: imbalance = 1538/(6000/4) = 1,025333. Đổi số worker hoặc tập khóa cần đo lại phân bố. GPU peak = ceil(2000/(2471,675339×0,7)) = 2; throughput serving thực thấp hơn sẽ làm replica cần thiết tăng. Đây là nội dung kỹ thuật dự thảo, chưa chứng minh học viên đã tự thực hành vấn đáp.

## 7. Khó khăn được ghi nhận

Có lần torch.cuda.is_available trả False dù trước đó đã đo T4; phiên sau nhận GPU và chạy thành công. Không có log xác định nguyên nhân gốc nên không kết luận chắc là hết quota hoặc lỗi driver.

Computer Use bị dừng do không xác định chắc URL Windows; học viên tiếp tục chạy cell và cung cấp gói bằng chứng. Một số lệnh Python local cần quyền chạy ngoài sandbox. Không thay số đo hoặc file FROZEN để vượt lỗi công cụ.

Chưa có load test triển khai, image ứng dụng thật, broker HA hoặc metric adapter trong repo. Cold S1 không bao gồm cấp node/image pull/download checkpoint. Thiết kế chưa chứng minh SLO 200 ms và chưa có N+1 ở peak.

## 8. Tự kiểm và khai AI

Lệnh: python submission/verify_evidence.py; python -m unittest discover -s tests -v; python run.py s3 check; python run.py status; python run.py grade. Kết quả ghi nhận: 14/14 test đạt; FROZEN nguyên vẹn; S3 checker 19/19; script ước tính 61/67. Ngưỡng GPU còn là mục tiêu chưa hiệu chuẩn, không suy điểm chính thức 61/100 hoặc điểm TA từ con số này.

Không claim bonus. Chưa có bằng chứng push hoặc nộp LMS trong phần công việc này. Báo cáo không xác nhận học viên đã tự kiểm chứng mọi giải thích bằng kiến thức cá nhân.

Codex/ChatGPT được dùng để giải thích, đề xuất/sửa code, thao tác notebook một phần, chạy kiểm tra local, nhập bằng chứng, viết công cụ đối chiếu, đề xuất giả định S3 và biên soạn bản dự thảo tài liệu theo yêu cầu. Học viên chạy các cell GPU và gửi số đo/gói bằng chứng trong trao đổi. Phạm vi hỗ trợ viết tài liệu vượt yêu cầu tự viết trong RULES.md; cần tự biên tập và tuân thủ quy định lớp trước khi nộp, không chỉ xóa dòng khai AI.

## 9. Tài liệu tham khảo

- [Đề lab](https://github.com/VinUni-AI20k/K5-L3L4-Track2-Day17-GPU-Platform), [RULES](../../RULES.md), [RUBRIC](../../RUBRIC.md), [SUBMISSION](../../SUBMISSION.md).
- Raw benchmark/profile/matrix/scaling/shard/simulation được dẫn ở trên.
- [NVIDIA CUDA Compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/).
- [Kubernetes probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/) và [HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/).
- [Google Cloud GPU pricing](https://cloud.google.com/products/compute/gpus-pricing?hl=en): nguồn giá GPU component; phép tính ở DESIGN.md.
