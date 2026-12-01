# Thiết kế phân loại ảnh kiện hàng LogiX-VN

> Bản dự thảo do Codex biên soạn theo yêu cầu học viên. Ứng dụng do học viên chọn; giả định tải và capacity API do AI đề xuất, chưa được xác nhận bằng dữ liệu ứng dụng. RULES.md yêu cầu tự viết thiết kế; học viên cần kiểm chứng và biên tập trước khi nộp. Đây là thiết kế, chưa phải dịch vụ đã triển khai.

## 1. Ứng dụng và tải

Client là camera tại trạm phân loại. Mỗi request chứa một ảnh và mã kiện, nhận nhãn cùng phiên bản model. Kết quả thiếu tin cậy hoặc quá deadline được chuyển sang kiểm tra thủ công.

Giả định ban đầu 1 camera gửi tối đa 20 ảnh/s; scale 100 lần thành 100 camera, peak 2.000 request/s. Trung bình 500 rps, peak/average = 4. Lịch tương ứng: 4 giờ ở 2.000 rps và 20 giờ ở 200 rps. Một request chứa một ảnh. Đây là kịch bản giả định, chưa phải số camera hoặc tần suất băng chuyền thực tế.

SLO đề xuất là p95 end-to-end 200 ms từ lúc API nhận request hợp lệ đến khi kết quả sẵn sàng. Chưa có phép đo chứng minh SLO này.

## 2. Nút thắt và bằng chứng

[S1 export](../../results/s1.json) cho throughput 2.471,675339 ảnh/s trên T4, batch 64; p95 model-call theo batch 6,297 ms. Pipeline gồm CPU resize/normalize, truyền tensor và GPU inference, không phải GPU compute thuần. Profile baseline có chờ dữ liệu 6,105 ms và move+compute 17,416 ms/bước.

API chỉ validation nhẹ, lưu ảnh và enqueue; decode/resize/normalize nằm ở worker model để không đếm lại công việc trong X của S1. Decode ảnh từ network và tải object storage khác Dataset lab nên cần benchmark lại.

[S2](../../results/s2.json) cho W1 processes 1,626× và threads 0,997×: logic Python CPU nặng cần cân nhắc process. W2 threads 6,446× cho thư viện C nhả GIL; W3 async 7,957× cho IO nên API có thể dùng async với concurrency limit. Queue simulation đạt p95 wait 1 s so với CPU 204 s; kết quả hỗ trợ chọn tín hiệu queue, không chứng minh SLO 200 ms của ứng dụng khác.

## 3. Sizing, Little và cold start

Các số máy đọc nằm trong [design.yaml](design.yaml). Cả hai tầng có share = 1 và target utilization ρ = 0,7.

| Tầng | X, rps/replica | Nguồn | Replica peak | Min |
|---|---:|---|---:|---:|
| API | 500 | Giả định, cần benchmark riêng | ceil(2000/(500×0,7)) = 6 | 2 |
| Model | 2471,675339 | Pipeline S1, batch 64 | ceil(2000/(2471,675339×0,7)) = 2 | 1 |

Không suy X API từ workload S2 vì công việc khác nhau. Batch timeout 20 ms có thể tạo batch nhỏ hơn 64, làm capacity model khác phép đo bão hòa; X trên chỉ là cơ sở sizing sơ bộ.

Little dùng thời gian trung bình giả định ở trạng thái ổn định: API W = 0,01 s nên L = 2000×0,01 = 20; model W = 0,05 s nên L = 100. W này là ngân sách thiết kế, không phải p95 benchmark. Tổng hai W không tự chứng minh end-to-end p95.

Cold S1 là 0,208863103 s: λT_cold = 417,726206 request ở peak. API cold giả định 2 s tương ứng 4.000 request đến. Lượng đến trong cold không phải số replica dự phòng và phải xét năng lực của các worker đang Ready.

Timer S1 bao gồm tạo model, load state vào model, prepare và batch đầu; không bao gồm đọc file checkpoint bằng torch.load, tạo loader, pull image, cấp node hoặc tải model qua mạng. Nếu cold triển khai là 30 s thì peak có 60.000 request đến; cần worker warm, pre-scale và admission/manual fallback, không hy vọng queue tự bảo đảm deadline 200 ms khi thiếu năng lực.

## 4. Kiến trúc và scale

```mermaid
flowchart LR
    C[Camera: ID và ảnh] --> A[API: validation, admission]
    A --> O[(Object storage)]
    A --> Q[(Broker bền vững: ID, URI, deadline)]
    Q --> W[T4 worker: decode, batch, ResNet-18]
    O --> W
    W --> R[(Result store: ID và model version)]
    R --> A
    A --> C
    W --> M[Metrics: pending, queue age, latency]
    M --> H[HPA]
    H --> W
    A --> F[Thủ công khi quá deadline]
```

API và worker là Deployment. Broker/object storage/result store là thành phần managed hoặc provision riêng; chưa được triển khai trong bốn manifest. Queue chứa URI và metadata, tránh nhân bản payload ảnh lớn. API có thể trả job ID, client lấy kết quả sau; end-to-end latency phải tính cả việc lấy kết quả.

API scale theo concurrency, mục tiêu 500×0,7×0,01 = 3,5 request/replica. Model scale theo tổng pending gồm waiting và đang phục vụ, target 64/replica, min 1/max 2. Với L model giả định 100, metric gợi ý 2 replica. Queue age và deadline cần theo dõi bổ sung vì queue count có thể phản ứng muộn.

HPA cần external metrics adapter/exporter; tổng metric theo service/namespace không được đếm trùng gauge từ nhiều replica. Scale-down ổn định 60 s. CPU không là tín hiệu duy nhất cho IO/GPU vì CPU thấp vẫn có thể tồn backlog. Pre-scale trước peak là quy trình vận hành bổ sung, chưa có controller theo lịch trong manifest; phải chờ worker Ready.

## 5. GPU và quota

Chọn T4 để dùng số đo cùng loại GPU. Mỗi replica yêu cầu nguyên 1 GPU, dedicated allocation; chưa dùng time-slicing/MPS/MIG. Dedicated GPU giảm tranh chấp GPU nhưng không loại bỏ tranh chấp CPU/network/storage.

Một T4 có capacity mục tiêu 2471,675339×0,7 ≈ 1.730,173 rps. Hai T4 đáp ứng peak danh nghĩa; một GPU hỏng lúc peak làm capacity còn lại thấp hơn tải. Thiết kế dùng admission/manual fallback để bảo vệ tính đúng và deadline, chưa cam kết N+1 đầy đủ. Muốn N+1 ở peak cần 3 GPU warm và điều chỉnh min/max/cost.

Một nhóm dùng namespace/node pool phục vụ này. Khi nhiều nhóm chia cluster, cần ResourceQuota và admission theo ngân sách GPU; dùng Kueue cho batch training để không chiếm hết serving capacity. Chưa triển khai Kueue hoặc đo multi-tenant trong repo.

## 6. Manifest

| File | Nội dung |
|---|---|
| [01-config.yaml](manifests/01-config.yaml) | Namespace, ConfigMap, PVC |
| [02-api.yaml](manifests/02-api.yaml) | API Deployment và Service |
| [03-inference.yaml](manifests/03-inference.yaml) | T4 Deployment, model mount, probes và Service |
| [04-autoscaling.yaml](manifests/04-autoscaling.yaml) | Hai HPA external metrics |

Image registry.example.invalid là placeholder, chưa build/deploy. Cần provision broker, storage class RWX, checkpoint đúng phiên bản, node pool T4, NVIDIA driver/plugin và metrics adapter. Chưa có server-side dry-run hoặc cluster test.

/readyz phải trả lỗi tới khi checkpoint hợp lệ, model đã load và warm-up GPU thành công; app phải thực hiện điều đó. Startup probe cho 300 s. Worker chưa Ready không được nhận job; shutdown cần drain/requeue có giới hạn. Một replica với maxSurge = 0 có downtime khi cập nhật; đây chưa phải zero-downtime deployment.

## 7. Failure modes

| Tình huống | Detect | Respond |
|---|---|---|
| Ảnh camera hỏng/quá lớn | invalid_image, decode_error và payload bytes theo camera | Giới hạn payload, từ chối đầu vào lỗi, báo camera; không retry vô hạn |
| Ảnh mờ/ánh sáng đổi | Confidence/nhãn lệch, audit thủ công | Manual fallback, sửa camera, đánh giá lại model; confidence không thay accuracy |
| GPU OOM/mất worker khi burst | OOM, restart, readiness, queue age, end-to-end p95 | Loại worker lỗi, giảm batch, retry giới hạn; manual fallback khi quá deadline |
| Broker redeliver cùng kiện | Duplicate ID, redelivery và model-version conflict | Idempotency theo parcel_id/model version; ghi bền vững rồi ack; không phát lệnh phân loại trùng |

Broker/result store cần HA/backup riêng nếu yêu cầu chịu lỗi hạ tầng. Model lab chưa được kiểm định accuracy trên kiện thật; cần dữ liệu và kiểm định trước khi điều khiển băng chuyền.

## 8. Chi phí và phương án rẻ hơn

Dùng mức T4 0,35 USD/GPU-giờ từ [Google Cloud GPU pricing](https://cloud.google.com/products/compute/gpus-pricing?hl=en), kiểm tra 2026-12-01. Đây là GPU component; region, cấu hình VM và hợp đồng thực tế cần kiểm tra khi triển khai.

| Kịch bản | GPU-giờ/ngày | GPU USD/ngày |
|---|---:|---:|
| Min cả 24 giờ | 24 | 8,40 |
| Peak cả 24 giờ | 48 | 16,80 |
| 4 giờ 2 GPU, 20 giờ 1 GPU | 28 | 9,80 |

Request/ngày = 500×86400 = 43.200.000. GPU-only cost/1.000 request theo lịch trên = 9,8/43.200.000×1000 = 0,000226851852 USD. Chưa gồm VM CPU/RAM, API, broker, storage, network, phí cluster, N+1 hoặc nhân lực. Không trình bày giá này là tổng hóa đơn; chi phí ngoài GPU có thể đáng kể.

Phương án rẻ hơn theo GPU/ngày: một T4 chạy 24 giờ, 8,40 USD, giảm 1,40 USD/ngày. Đổi lại peak 2.000 rps vượt capacity mục tiêu khoảng 270 rps; phải giảm sampling/admission hoặc chấp nhận manual fallback/latency cao hơn. Không coi đây là phương án cùng SLO và cùng khả năng chịu lỗi. Chưa đo tail latency khi chạy utilization cao hơn.

## Kiểm chứng còn cần trước triển khai

Benchmark API và end-to-end với ảnh/batch thực, đo service cold đầy đủ, thử lỗi worker/broker và duplicate delivery, đo accuracy/manual fallback; cập nhật capacity và tổng cost theo kết quả. s3 check chỉ kiểm một số công thức và YAML, không thay thế các phép thử này.

Nguồn kỹ thuật: [Kubernetes probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/), [HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/), [GPU scheduling](https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/) và raw evidence S1/S2 đã dẫn.
