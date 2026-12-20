# MM12-P1 · Báo cáo Pha A

**Thiết kế thăm dò sẵn sàng để duyệt. Pha B chưa được phép chạy.** Xác nhận độc lập vẫn ở **HOLD_SAMPLE**. Dự toán đĩa nằm trong 5 GB. Chưa xác nhận thời gian chạy, đỉnh RAM khi xử lý Parquet hay cửa sổ cảnh báo chính thức của cả 77 ca. Chưa có nhãn kết quả P1.

[Giao thức V2.1](MM12_P1_PROTOCOL_V2.md) · [Bảng fold](../../artifacts/audits/MM12_P1_EXPLORATORY_FOLDS_V2.json) · [Kiểm kê tệp và sàng lọc P4](../../artifacts/audits/MM12_P1_SIZE_AND_P4_SCREENING.json)

## 1. Bằng chứng và giới hạn thời gian

Hai kiểm tra đầu tiên xác nhận `ada5d61d417f3a955d6e7ba479cc12f9d0dd2217` tồn tại và cây làm việc sạch. Nhánh local `research/mm12-p1-phase-a` xuất phát từ đó. Verifier kiểm lại 107/107 tệp trong cache preflight, khớp từng SHA-256 và cây Git. Không tải lại manifest hoặc answer key. Không mở các tập khóa, không đọc telemetry hoặc chạy mô hình.

Chỉ 1/77 ca service có `metadata.run_id`. Gói nhãn định nghĩa `time_range_start/end` là khoảng sự cố, không có cặp trường `alert_window.start/end` chính thức. **alert_window của cả tập là UNVERIFIED**. Để không mở task.json, Pha A dùng khoảng sự cố làm phép kiểm tra thay thế, không suy ra khoảng tiêm lỗi. Trong 77 ca, 71 có alert_trigger_time nằm trong khoảng đã ghi, 6 thiếu giá trị. Có 57 mốc bắt đầu phân biệt, từ tháng 3 đến tháng 4 năm 2026. Khoảng thời gian dài tối thiểu 169,17 giây, trung vị 303,02 giây, tối đa 860,02 giây.

So sánh 2.926 cặp task theo UTC, nửa mở [start,end). Khoảng cách là mốc bắt đầu muộn hơn trừ mốc kết thúc sớm hơn. Chọn trước ngưỡng sát nhau 5 phút cho bảng mô tả, đồng thời báo dải 10 và 30 phút để thấy độ nhạy.

| Khoảng cách | Cặp task | Khác nhóm lỗi–dịch vụ |
|---|---:|---:|
| Chồng lấn | 52 | 0 |
| Chạm biên | 0 | 0 |
| Trên 0 đến 5 phút | 0 | 0 |
| Trên 5 đến 10 phút | 1 | 0 |
| Trên 10 đến 30 phút | 3 | 3 |
| Trên 30 phút | 2.870 | 2.728 |

36 ca tham gia ít nhất một cặp chồng lấn. 41 ca không chồng lấn với ca nào. Cả 52 cặp chồng lấn ở cùng phía trong từng fold. Khoảng pre mở rộng vẫn có thể trùng. Khi được duyệt phải kiểm lại theo cửa sổ thật, loại phần giao theo giao thức và báo số ca còn đủ hai cửa sổ. Không coi 24 cặp là 24 lần chạy độc lập.

## 2. Sáu outer folds

Outer grouped CV, mỗi fold có đúng một lần chia dev/cal nội bộ. Khóa cặp theo `expected_fault_id` và target service khớp oracle. Seed 42. Gán G01–G24 theo thứ tự SHA-256 tính trên mảng JSON gồm seed và các ID đã sắp. Khởi tạo mỗi outer_test với một cặp không chứa ca P0, lần lượt thêm cặp còn lại từ lớn đến nhỏ vào fold ít ca nhất còn chỗ, hòa theo số nhóm rồi chỉ số fold. Mỗi inner_cal lấy 5/20 nhóm còn lại, đúng một nhóm không chứa P0. Tối thiểu hóa lần lượt độ lệch so với 1/4 số ca train, tổng bình phương số lần đã dùng các nhóm đó làm cal, rồi hash. Không dùng kết quả mô hình.

| Fold | Nhóm outer_test | Ca test | P0 | Còn lại trong 59 | Chưa phơi nhiễm theo cặp | Ca dev | Ca cal |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | G04 G10 G19 G22 | 15 | 3 | 12 | 1 | 47 | 15 |
| 2 | G06 G09 G20 G23 | 14 | 3 | 11 | 1 | 47 | 16 |
| 3 | G02 G12 G14 G18 | 12 | 3 | 9 | 1 | 49 | 16 |
| 4 | G05 G11 G13 G15 | 12 | 3 | 9 | 2 | 49 | 16 |
| 5 | G01 G03 G16 G17 | 12 | 3 | 9 | 3 | 49 | 16 |
| 6 | G07 G08 G21 G24 | 12 | 3 | 9 | 3 | 49 | 16 |
| **OOF** | **24 nhóm** | **77** | **18** | **59** | **11** | — | — |

Mỗi dev có 15 nhóm, 11 ca P0. Mỗi cal có 5 nhóm, 4 ca P0. JSON ghi từng ID, số nhóm, số ca và mức phơi nhiễm cho cả ba vai trò. 11 ca thuộc sáu nhóm chưa phơi nhiễm là tập con của 59 ca chưa tải trong P0. Việc đưa P0 vào OOF chỉ áp dụng cho thăm dò v2. Khóa xác nhận gốc không thay đổi.

## 3. Dung lượng và rủi ro vận hành

GitLab GraphQL, dự án 110, commit `69cf36430b43024d02530c610b1a4738b5c9a7fb`. Truy vấn tree theo từng thư mục task, kiểm pageInfo và danh sách đủ bảy tệp. Chỉ truy vấn path, oid, size, rawSize, storedExternally, externalStorage. 13 lô theo thứ tự ID, tối đa sáu task mỗi lô. Dùng **rawSize** từ RepositoryBlob. Với 385 tệp LFS, payload 2.723.447.436 byte, loại 50.521 byte kích thước các con trỏ khỏi phép tính. 154 JSON có size bằng rawSize. Không có tệp SIZE_UNVERIFIED. Đây là metadata ở commit ghim, chưa kiểm tính đọc được của payload.

| Tệp cho 77 ca | Byte |
|---|---:|
| traces.parquet | 2.056.571.841 |
| logs.parquet | 635.914.986 |
| metrics.parquet | 27.054.108 |
| alerts.parquet | 2.004.535 |
| events.parquet | 1.901.966 |
| topology.json | 15.502.191 |
| task.json | 105.278 |
| **Tổng 539 tệp** | **2.739.054.905** |
| Dự phòng 50% làm tròn lên | 1.369.527.453 |
| **Dự toán đĩa** | **4.108.582.358** |
| **Còn lại trong 5.000.000.000** | **891.417.642** |

Tính lại cả 18 ca P0, không trừ cache đã mất. Tổng con 639.596.508 byte khớp hồ sơ P0. Chọn dự phòng 30% cho cache và đặc trưng, 20% cho tệp tạm, chỉ giữ một bản dữ liệu, không nhân theo fold hoặc seed. Nếu phải sao chép toàn bộ dữ liệu, riêng hai bản đã vượt trần.

**60 phút có rủi ro vượt.** Giả định 1 giây chi phí mỗi tệp, 5 giây xử lý mỗi ca, 600 giây fit và tổng hợp, 300 giây chi phí khác. Tổng giả định ngoài truyền tải là 1.824 giây. Với tốc độ thuần 1 / 2 / 5 MB/s, dự toán lần lượt 76,1 / 53,2 / 39,5 phút. Cần khoảng 1,543 MB/s trở lên nếu các giả định khác đúng. Không đo tốc độ tải telemetry. Retry, độ trễ cao hoặc nhiều lần quét có thể làm vượt trần.

**4 GB RAM chưa được chứng minh.** Ca lớn nhất 51.137.381 byte, tệp lớn nhất 41.006.288 byte ở dạng lưu trữ. Kích thước sau giải nén, dictionary và chuỗi chưa biết. Mục tiêu working set 3 GB, chừa 1 GB overhead. Chỉ xử lý một ca theo batch, giải phóng trước ca tiếp theo và tái dùng đặc trưng nhỏ. Không gom tất cả bảng vào RAM.

## 4. Giao thức và giới hạn quyết định

Dùng hiệu chỉnh ngưỡng chọn lọc thực nghiệm. Không có bảo đảm conformal. Cấm văn bản tự do, kiểm tra định danh cả trong tên cột và giá trị. Mẫu số 77 OOF. Mỗi kịch bản quyết định cần K ≥ 9 để độ rộng miền chung đạt 0,10. Chọn target-trace-drop làm kịch bản AURC chính, so với M-only bằng tỷ lệ trả lời đúng trên 77 ca. Ưu tiên duy nhất là thiếu coverage, không đạt tiêu chí thuật toán, bất định, rồi mới đề nghị duyệt P2. Không có nhãn nào được gán cho Pha A.

**Giới hạn cấu trúc của caller-trace-drop.** Nếu xóa mọi caller trực tiếp, đích đúng sẽ thiếu cạnh bắt buộc để RANK. Khi đó dự đoán được nhận có thể chỉ là ứng viên sai. Độ phủ có thể quá hẹp hoặc hai nhánh cùng có Selective AC@1 bằng 0. Không diễn giải việc không đảo chiều là bằng chứng chịu lỗi. Báo riêng số mask rỗng và tỷ lệ từ chối. Khoảng bootstrap theo cặp chỉ là mô tả nội bộ.

## 5. AIOps2025 · chỉ sàng lọc metadata

[README và mục License](https://www.aiops.cn/gitlab/aiops-live-benchmark/agenticopseval/-/blob/69cf36430b43024d02530c610b1a4738b5c9a7fb/AIOps2025/README.md) ghi 400 ca chaos injection trên Kubernetes với HipsterShop, TiDB, Redis. Cấu trúc groundtruth có instance_type ở cấp service, pod, node, đối tượng instance, loại lỗi, thời điểm đầu/cuối và key_observations. Chưa biết số ca từng cấp hoặc khả năng đọc cạnh caller. Không mở input.json, groundtruth.jsonl hay archive.

Giấy phép [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), Dan Pei 2025, ghi trong README. Không thấy LICENSE riêng. Manifest checksums.md5 liệt kê 18 gói tháng 6/2025. Tổng payload nén theo rawSize là **9.741.961.087 byte**, vượt trần 5 GB nếu tải toàn bộ. README ước tính khoảng 12 GB khi giải nén. Không kiểm MD5 payload. Stack và thời gian khác RCA100 gợi ý ứng viên ngoài, chưa xác minh quan hệ nguồn hoặc trùng chiến dịch. Độc lập **UNKNOWN**. Không mở P4.

## 6. Kiểm chứng và điểm dừng

- SHA-256 lịch sử của V2 tại `0d9244a` là `24df3d74bbee1a16cf63997f858f446e14384d72dd1f883bc02e8737def23072`.
- SHA-256 V2.1 sau bản vá A2 là `fba49155dbc8c16ed6ccf9130e074d0e1f1ec680850c01306ef4a5c4e1244678`. Giữ nguyên fold, số liệu kiểm kê và thứ tự Gate. Chưa chạy mô hình hoặc đo timing.
- SHA-256 fold là `344fdf4e20bf89f7d13bbea70c841a222d6255357d401035fa8ee8d0ab3d82c3`.
- SHA-256 kiểm kê là `e3c4606c34fd19db0e549efe3a4e156d5fd1a12f748c30ec5a0c144c4bb938c6`.
- Với hai JSON, bỏ duy nhất trường sha256 cấp gốc, sắp khóa, dùng UTF-8, không escape Unicode, không chèn khoảng trắng giữa các phần tử. Verifier [phase_a](../../scripts/audits/mm12_p1_phase_a.py) kiểm lại cả liên kết với protocol và khóa gốc.

Verifier P0, preflight, kiểm cache byte và tái tạo fold đều qua. 45/45 test đích danh qua, gồm 21 preflight và 24 Pha A. CPU, giới hạn bộ nhớ ảo 1.750.000 KiB mỗi tiến trình, RSS lớn nhất của tiến trình con trong lượt kiểm tra 29.580 KiB. Khoảng 9 phút, 141.205 byte nội dung phản hồi HTTP cho metadata và tài liệu, 0 byte telemetry. Không push, không merge, không chạy workflow. Chỉ lặp ngoại tuyến từ thư mục repo với .venv đã kích hoạt.

```bash
python -m scripts.audits.mm12_p0_audit
python -m scripts.audits.mm12_p1_preflight
python -m scripts.audits.mm12_p1_phase_a
pytest tests/test_mm12_p1_preflight.py tests/test_mm12_p1_phase_a.py -q
```

Khi cache riêng còn tồn tại, thêm `--verify-cache /tmp/mm12p1.ABNv641f` vào lệnh verifier preflight và phase_a để đối chiếu byte và tái tạo cặp. Không tự tải nếu thiếu. **Dừng tại Pha A và chờ duyệt.**
