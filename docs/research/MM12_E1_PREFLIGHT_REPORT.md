# MM12-E1 · Kiểm tra nguồn đo độc lập

**Quyết định duy nhất — `HOLD_E1`**

Chưa xác minh được nguồn nào có chiến dịch độc lập với cả RCA100 v1.1 và Mendes. AIOps2025 có 122 nhãn đơn dịch vụ có thể kiểm đếm trực tiếp. Không có bảng nối những ca đó với các lần thu thập độc lập. Không chọn nguồn, không khóa giao thức chạy E1 và không cấp quyền tải mẫu. Giữ nguyên `HOLD_P1_COVERAGE` và `HOLD_SAMPLE`.

Mốc Git là `9b008bd3e951557220c7df380dbdcd602152eda2`. [Ma trận và biên nhận](MM12_E1_CANDIDATE_AUDIT.json) lưu URL, kích thước và SHA-256 metadata. Các checksum của gói dữ liệu là giá trị công bố. Không tải hoặc băm payload. Không mở tập khóa, không chạy mô hình, không chấm lại V2.1, không mở P2–P4.

## Tám tiêu chí

| Tiêu chí | AIOps2025 | RCABench FSE | AnoMod |
|---|---|---|---|
| 1. Nguồn và độc lập | HipsterShop, TiDB, Redis trên Kubernetes, tháng 6/2025. Độc lập UNKNOWN | TrainTicket, FSE, ngày thu UNKNOWN. Độc lập UNKNOWN | SocialNetwork và TrainTicket, ngày thu UNKNOWN. Độc lập UNKNOWN |
| 2. Oracle | 400 ca gồm 122 đơn dịch vụ, 73 đa đối tượng mạng, 123 pod, 82 node | 1.430 ca phân cấp theo tác giả. Số ca đơn dịch vụ, pod, node và khác UNKNOWN | Số ca và số lượng từng cấp UNKNOWN |
| 3. Chiến dịch | 400 UUID, 17 ngày bắt đầu theo giờ Bắc Kinh. Số nhóm độc lập UNKNOWN | 9.152 lượt tiêm được báo cáo. Số nhóm độc lập UNKNOWN | 13 bộ ba tệp mỗi hệ theo MM08-A3. Số nhóm độc lập UNKNOWN |
| 4. Phân bố | Trong 122 ca có 10 dịch vụ, 11 loại lỗi, lớn nhất 39/122 = 31,97% | 25 loại lỗi trên toàn benchmark theo tác giả. Phân bố trên ca đơn dịch vụ UNKNOWN | Phân bố dịch vụ và loại lỗi UNKNOWN |
| 5. Cửa sổ | 400/400 khoảng lỗi UTC khớp index. Khoảng bình thường xác nhận UNKNOWN | Cửa sổ pre, lỗi và căn chỉnh theo ca UNKNOWN | Chỉ ghi nhận thời điểm thu ở metadata trước. Cửa sổ và căn chỉnh UNKNOWN |
| 6. Đo được trên span | Có danh mục M/L/T theo ngày. Độ đầy đủ từng ca và ánh xạ cạnh UNKNOWN | Có schema chung của nền tảng. Độ phủ và ánh xạ cạnh của release UNKNOWN | Có bộ ba M/L/T theo thư mục. Độ phủ và ánh xạ cạnh từng ca UNKNOWN |
| 7. Đĩa 5 GB | 9 741 961 087 byte nén, vượt trần | 13 444 974 981 byte nén bản gốc, vượt trần | 201 917 396 byte nén, dung lượng làm việc UNKNOWN |
| 8. Giấy phép | CC BY-NC 4.0 theo README | CC BY 4.0 theo bản lưu Zenodo 17105974 | CC BY 4.0 theo bản lưu Zenodo 18342898 |

Với cả ba nguồn, khả năng ghép hai cơ chế trên cùng ca, cùng hàng span và đúng số hàng xóa mà không truyền nhãn vào mô hình là `UNKNOWN`. Chưa có tập con khóa trước theo chiến dịch với bằng chứng đủ cho trần 5 000 000 000 byte gồm raw, cache và tệp tạm. RAM và thời gian chạy benchmark đều là `NOT_MEASURED`.

## Bằng chứng và dữ kiện còn thiếu

### AIOps2025

[GitLab tại commit đã ghim](https://www.aiops.cn/gitlab/aiops-live-benchmark/agenticopseval/-/tree/69cf36430b43024d02530c610b1a4738b5c9a7fb/AIOps2025) cho phép đọc metadata công khai. Đã đối chiếu Git blob OID của README, chỉ mục, bảng nhãn và danh sách MD5 với cây thư mục. 18 trường rawSize từ GraphQL khớp [kiểm kê Pha A](../../artifacts/audits/MM12_P1_SIZE_AND_P4_SCREENING.json). Size của con trỏ LFS không tham gia phép cộng.

Trong 195 hàng instance_type=service, 122 hàng có instance dạng chuỗi trùng service khác rỗng, không có nguồn/đích mạng. 73 hàng còn lại có instance dạng danh sách, service trống và hai đầu mạng. Không quy các hàng đó về một đích. Không nâng nhãn pod lên service. Trên 122 hàng, phân bố là adservice 39, checkoutservice 18, cartservice 12, currencyservice 9, recommendationservice 9, emailservice 8, paymentservice 7, productcatalogservice 7, shippingservice 7 và frontend 6. Bảng JSON ghi số lượng từng loại lỗi.

Ghép 1–1 theo UUID, cả hai mốc nhãn đều có trong mô tả chỉ mục. Mốc sớm nhất 2025-06-05 16:10:02 UTC, muộn nhất 2025-06-28 12:26:28 UTC. Thời lượng từ 1 đến 1.500 giây. Không có khoảng lỗi chồng nhau. Có 18 gói theo ngày, trong đó 29/06 không có thời điểm bắt đầu lỗi theo giờ Bắc Kinh. Tên tệp theo UTC+8, log và metric theo UTC, trace theo epoch mili giây. Khoảng trống giữa hai lỗi chưa được xác nhận là bình thường. Chỉ 39/122 nhãn đơn dịch vụ có key_observations nhắc cả ba modality. Đây là số đếm chú thích. Độ phủ telemetry thực tế chưa biết.

Còn thiếu ID chiến dịch và lịch sử tái sử dụng, khoảng bình thường đã xác minh, độ phủ M/L/T theo ca, schema giải đích duy nhất từ caller, bộ đếm span và kiểm tra tách nhãn, cùng ngân sách một tập con theo nhóm và điều kiện truy cập tự động.

### RCABench

Đối chiếu [trang dự án FSE](https://github.com/OperationsPAI/revisiting-rca-evaluation/blob/a654cf79f9a550a10f54f5c1d19e5169cee4bd13/index.html) với [bản lưu metadata](../../artifacts/manifests/public_metadata_snapshot.json). [Zenodo 17105974](https://zenodo.org/records/17105974) công bố ngày 12/09/2025. Gói reviewer 19494726, 2 414 028 byte, Apache-2.0, chỉ hỗ trợ tái lập quy trình kiểm tra nhẹ. Không chuyển giấy phép đó sang bộ dữ liệu.

[Cấu hình leaderboard](https://github.com/OperationsPAI/rcabench-leaderboard/blob/a045386370157f66c27de4d2c45895d088929c3b/config/benchmark.json) dự kiến 1.422 ca. [Manifest bản chuyển đổi](https://github.com/AgentiX-E/rcabench-data/releases/tag/rcabench-shape-v1) cũng ghi 1.422 ca, bảy gói theo loại lỗi, tổng 2 888 936 013 byte nén. SHA-256 của manifest khớp digest release. Kích thước và digest khai báo từng gói khớp metadata release. Không có bảng nối với 1.430 ca gốc. Không cộng các bản phát hành, không coi loại lỗi là nhóm độc lập. Dung lượng làm việc của bản chuyển đổi vẫn UNKNOWN.

[Schema AegisLab](https://github.com/OperationsPAI/AegisLab-doc/blob/65cefb34d67b72452334e7050874d68914f3060e/content/dataset-creators/dataset-management/dataset-structure/_index.md) mô tả span, parent và dịch vụ phát. Còn thiếu xác nhận schema trên đúng bản FSE, bộ nhãn đơn dịch vụ và phân bố đích, bảng nối chiến dịch, khoảng bình thường và lỗi, quy tắc căn thời gian, khả năng ghép span, dung lượng theo nhóm và quyền dùng bản phân phối. [README leaderboard](https://github.com/OperationsPAI/rcabench-leaderboard/blob/a045386370157f66c27de4d2c45895d088929c3b/README.md) lưu ý cần xác nhận điều kiện tái phân phối.

### AnoMod

[README đã ghim](https://github.com/EvoTestOps/AnoMod/blob/fdece0e54d9a0a0d286ed16f9fe52b493be88277/README.md) chuyển dữ liệu sang [Zenodo 18342898](https://zenodo.org/records/18342898). Dùng [bản lưu metadata](../../artifacts/manifests/extra_audit_details.json) cho kích thước và giấy phép. [MM08-A3](MM_08_A3_RESULTS_20261215.md) ghi 1.158 thành viên M/L/T có tổng kích thước khai báo 2 400 621 330 byte. Không đọc lại các tệp đó. Chưa có bảng nối chiến dịch, đích tiêm rõ ràng, phân bố dịch vụ, cửa sổ lỗi và bình thường, schema caller, độ phủ từng ca, chi phí làm việc và quyền truy cập tự động. Không suy nhãn từ tên thư mục.

## Giới hạn nguồn và kiểm tra

Các endpoint Zenodo và Hugging Face đã thử trả về `UNVERIFIED_PROXY_BLOCKED`. Các liên kết văn bản pháp lý Creative Commons cũng bị chặn. Các mã giấy phép ở trên dựa vào README hoặc metadata đã lưu. CC BY cho phép chia sẻ và chuyển thể với ghi công, dẫn giấy phép, giữ thông báo và chỉ rõ thay đổi. CC BY-NC còn giới hạn mục đích phi thương mại. Không áp hạn chế bổ sung trái giấy phép. Quyền chạy benchmark tự động không cần đăng ký trên từng máy chủ vẫn `UNKNOWN`.

Phạm vi ứng viên dựa trên mục RCA trong [benchmark audit](../benchmark_audit.md), [quyết định nghiên cứu](../research_decision.md) và kiểm kê Pha A. Các dự án trùng tên về lỗi chương trình, các kế hoạch dự phòng về kiểm thử phần mềm và danh mục chung của nền tảng nằm ngoài nhóm benchmark RCA vi dịch vụ đã nêu. Không truy cập các split khóa của RCAEval hay Mendes. [Khóa P1](../../artifacts/audits/MM12_P1_SPLIT_LOCK.json) chỉ có run_id ở 1/77 ca RCA100. Ngày thu khác nhau chưa đủ để xác minh độc lập.

- Ba verifier offline P0, P1 preflight và Phase A ở chế độ mặc định đều qua. 8/8 kiểm thử trong `tests/test_mm12_e1_preflight.py` qua, gồm kiểm tra SHA-256 của 33 tệp P0/P1 so với checkpoint.
- `NOT_RUN_OUT_OF_SCOPE` áp dụng cho hai chế độ `--verify-cache`, trình tải, smoke, xử lý, fit và chấm Phase B, verifier cần dữ liệu thô, các test khác và toàn bộ pytest repo.
- 0 byte telemetry. 34 phản hồi metadata HTTP 200 có tổng 975.259 byte nội dung. 13 endpoint bị proxy chặn và 3 đường dẫn tra cứu trả HTTP 404. Tệp kiểm kê chứa metadata tổng hợp và các biên nhận. Không xuất UUID, hàng ground truth, mô tả sự cố hoặc nội dung quan sát.
