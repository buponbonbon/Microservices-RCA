# MM12-P1-PREFLIGHT · HOLD_SAMPLE

**Không đủ bằng chứng để xác nhận bốn phần độc lập.** Đã xác minh byte manifest và answer key của RCA100 v1.1. Trong 77 ca service thuần, chỉ một ca có trường `metadata.run_id`. Không có bảng ánh xạ chiến dịch đầy đủ. Không cấp quyền chạy P1.

[Biên nhận từng tệp](../../artifacts/audits/MM12_P1_DATA_VERIFICATION.json) · [Khóa dừng](../../artifacts/audits/MM12_P1_SPLIT_LOCK.json) · [Giao thức chưa kích hoạt](MM12_P1_PROTOCOL.md)

## Xác minh dữ liệu

- HEAD local và GitHub main cùng ở `c9dc453655c7c378e6dfcf99402e68892c78c69e`. Tạo nhánh local `research/mm12-p1-preflight` tại mốc đó. Chỉ dùng hồ sơ P0 đã khôi phục để lấy pin, checksum đối chiếu và danh sách ca đã xem.
- [AgenticOpsEval, RCA100 v1.1](https://www.aiops.cn/gitlab/aiops-live-benchmark/agenticopseval/-/tree/69cf36430b43024d02530c610b1a4738b5c9a7fb/RCA100) được ghim bằng commit `69cf36430b43024d02530c610b1a4738b5c9a7fb`. Không dùng tag riêng hay mirror. Kiểm tra HEAD qua API metadata LICENSE trả 404. Đường dẫn raw chính thức tới LICENSE và README ở đúng commit đều trả HEAD 200. Điều khoản [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) dựa trên hồ sơ giấy phép cùng commit. Không tải lại nội dung LICENSE nên không gọi checksum giấy phép là phép đo mới. Ghi công Alibaba Cloud AIOps Team, nêu thay đổi, tuân thủ phi thương mại và ShareAlike khi chia sẻ bản chuyển thể. Không đưa byte answer key, ánh xạ đáp án từng ID hay dữ liệu thô vào Git.
- GET trực tiếp 107/107 tệp HTTP 200, 0 pointer LFS. Manifest 515 byte và 106 tệp answer key 706.068 byte, tổng 706.583 byte. Mỗi tệp có SHA-256 tính mới trên byte nhận được. Manifest khớp `t001..t103`. README trong gói nhãn ghi v1.1. Cây Git dựng lại từ byte mới khớp `815e306681f20b3af44453a4d7e3404bf4b49ec7`. Kiểm tra song ánh cả hai chiều và đối chiếu incident_id, case_id cho 103/103 ca.
- Đối chiếu tập root_cause_entities với tên trong raw_ground_truth.outcome.target_entities. Chấp nhận service thuần khi tên khớp và có đúng một đích apm.service. Kết quả 77 service, 15 node, 0 pod, 0 multi_level, 11 unspecified. Không dùng tên thư mục, log hay task.json làm nhãn.

## Kiểm tra nhóm

Cả 77 ca thuộc một workspace/region, có 77 incident_id và 57 mốc bắt đầu khác nhau. Khoảng thời gian quan sát từ 15/03 đến 28/04/2026 UTC. Sắp theo time_range_start, rồi time_range_end sau chuẩn hóa UTC, cuối cùng theo task_id khi hòa. Trường time_order chỉ là thứ tự. Bảng `distribution.pairs` trong khóa ghi từng loại lỗi, dịch vụ, số ca và các thứ hạng 1–77. Có 20 loại lỗi, 8 dịch vụ, 24 cặp, riêng inventory chiếm 55/77.

| Cách nhìn dữ liệu | Số cụm | Cỡ cụm × số cụm |
|---|---:|---|
| Cùng loại lỗi và dịch vụ | 24 | 1×9, 2×5, 3×3, 4×2, 5×2, 8×1, 11×1, 12×1 |
| Cửa sổ [start,end) chồng lấn bắc cầu trong cùng nguồn | 53 | 1×41, 2×7, 3×3, 6×1, 7×1 |
| Nối cặp trùng, chồng lấn hoặc chung chuỗi run | 24 | 18 cụm có P0 gồm 66 ca, 6 cụm còn lại gồm 11 ca |
| Nhóm độc lập đã xác minh trên toàn tập | Chưa xác định | Không có ánh xạ đủ cho 77 ca |

Không có campaign_id hoặc batch_id trong metadata service. Một ca có run_id, một ca có follower_run_id. Chỉ 4 ca chứa chuỗi rca_run_ trong raw_ground_truth và không có chuỗi nào dùng chung giữa các ca. Tham chiếu trong văn bản không chứng minh đó là ID lần tiêm lỗi. Không có bằng chứng rằng những cửa sổ tách nhau đến từ các chiến dịch khác nhau. Các cụm mô tả chỉ kiểm tra rủi ro rò rỉ. Ngay cả nếu giữ nguyên các cụm theo cặp, 11 ca chưa phơi nhiễm còn lại không đủ cho cả eval và P4 theo sàn vận hành đề xuất. Quyết định HOLD đã bắt buộc do thiếu bằng chứng nhóm, độc lập với các sàn này.

## Khóa và điểm dừng

Bốn danh sách thực thi đều rỗng. `executable=false`. Cả 18 ca sau chỉ được dự phòng cho P1_dev, chưa gán vào split có hiệu lực.

`t010 t014 t015 t018 t027 t033 t039 t049 t050 t059 t062 t066 t068 t075 t077 t079 t085 t095`

Không cấp ca cho P1_cal, P1_eval hay P4_confirm. Không chia ngẫu nhiên. Seed 42 được ghi nhận và chưa dùng. Không có điểm số. Cần bảng nguồn chính thức ghép từng task với chiến dịch, lần chạy và cụm sự cố chung nguồn, sau đó kiểm tra lại cỡ nhóm, khóa mới và phê duyệt trước khi chạy. Không mở bất kỳ tập khóa nào.

- SHA-256 khóa theo JSON chuẩn hóa bỏ trường sha256 cấp gốc là `8710c6f211fdabb4d6b3f5fae566b0f830bc36400e39a6a8fe8cef25d95dc894`.
- SHA-256 giao thức là `aabeb203a2d3375bb2335a8e743892c7a401eca64791f9ef8903283a17718cc7`.
- Giao thức đề xuất ngưỡng vận hành, cách chia đôi cửa sổ, alpha, cách tính điểm và tiêu chí cải thiện AURC để người dùng duyệt. Các giả định này chưa được thực nghiệm kiểm chứng.

## Kiểm thử

Từ gốc repo với .venv, hai verifier ngoại tuyến qua. Verifier P0 chỉ kiểm số liệu đã khôi phục. Verifier preflight đọc lại cache riêng, khớp 107 checksum và toàn bộ phân bố. 21/21 unit test đích danh qua. Kiểm thử giao nhau dùng bốn tập giả lập không rỗng, kiểm tra cả sáu cặp, rò rỉ cùng nhóm, ca P0 lọt vào eval/P4 và từ chối kích hoạt khóa rỗng. Đây không phải chứng nhận có split thực.

```bash
source .venv/bin/activate
python -m scripts.audits.mm12_p0_audit
python -m scripts.audits.mm12_p1_preflight
pytest tests/test_mm12_p1_preflight.py -q
```

Kiểm lại byte khi cache còn tồn tại trong phiên bằng `python -m scripts.audits.mm12_p1_preflight --verify-cache /tmp/mm12p1.ABNv641f`. Không tự tải khi thiếu cache. CPU, giới hạn bộ nhớ ảo mỗi tiến trình 1.750.000 KiB, đỉnh RSS tiến trình con ở lượt kiểm thử 28.876 KiB. Khoảng 6 phút, không tải telemetry, không chạy mô hình hay workflow.
