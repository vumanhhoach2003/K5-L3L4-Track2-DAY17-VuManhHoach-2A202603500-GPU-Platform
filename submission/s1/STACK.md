# Stack GPU được ghi nhận

Nguồn: [`results/env.json`](../../results/env.json). Đây là bản tổng hợp thông tin môi trường; học viên cần đọc, kiểm chứng và tự giải thích khi vấn đáp.

```text
NVIDIA Tesla T4, compute capability 7.5, 15.360 MiB được báo bởi nvidia-smi
  -> NVIDIA driver 580.82.07
  -> CUDA runtime của bản PyTorch: 13.0
  -> cuDNN, giá trị torch.backends.cudnn.version(): 92800
  -> PyTorch 2.14.1+cu130
  -> Python 3.13.16 trên Linux x86_64
  -> torchvision / ResNet-18 / pipeline.py
```

Phiên bản torchvision không có trong `env.json`; không suy đoán phiên bản chưa được ghi nhận. Số CUDA mà `nvidia-smi` hiển thị mô tả khả năng hỗ trợ của driver; nó không chứng minh đã cài CUDA Toolkit hoặc `nvcc` riêng.

## Driver và runtime không tương thích

Nếu runtime yêu cầu driver mới hơn khả năng tương thích của driver đã cài, khởi tạo CUDA hoặc chạy kernel có thể thất bại, thường có thông báo như `CUDA driver version is insufficient for CUDA runtime version`. Lỗi thuộc ranh giới CUDA runtime/driver. Cần đối chiếu chính sách tương thích của phiên bản CUDA cụ thể; không kết luận mọi chênh lệch phiên bản đều lỗi vì có cơ chế minor/forward compatibility với điều kiện riêng.

Môi trường trong bằng chứng đã nhận GPU và chạy benchmark CUDA thành công. Lab này không yêu cầu cài thêm Toolkit vào Colab đã hoạt động.

## Image chỉ có kernel sm_90 trên T4

T4 trong bằng chứng có compute capability 7.5. Nếu các kernel của ứng dụng thực sự chỉ có mã máy `sm_90` và không có mã tương thích với T4, chúng không chạy được trên T4, thường báo `no kernel image is available for execution on the device`. Container có thể khởi động nhưng lỗi khi chạy kernel; cần build thêm mục tiêu phù hợp như `sm_75`. PTX dành cho kiến trúc mới hơn không tự làm kernel chạy được trên kiến trúc cũ hơn.

## Nguồn và hỗ trợ

- [NVIDIA CUDA Compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/)
- [NVIDIA CUDA Programming Guide](https://docs.nvidia.com/cuda/cuda-c-programming-guide/)
- Thông tin thiết bị và phiên bản lấy từ bằng chứng GPU của học viên. Bản tổng hợp và giải thích được hỗ trợ bởi Codex; học viên cần khai công cụ trong báo cáo theo RULES.md.
