# Microservices RCA — Research Decision & Contingency Report

**Ngày cập nhật:** 24/11/2026  
**Repository:** `Microservices-RCA`  
**Mục tiêu:** Tạp chí SJR Q1 ba năm liên tiếp, APC = 0 theo lộ trình xuất bản khả dụng, nghiên cứu có giá trị ứng dụng và ground truth khách quan.  
**Trạng thái:** Quyết định chọn lĩnh vực có điều kiện; chưa khóa novelty, thuật toán, hay tạp chí nộp chính thức.

> Tài liệu này tổng hợp các quyết định, đánh giá và kết quả tra cứu trong chuỗi trao đổi về EASE 2027 → nghiên cứu journal Q1 → Microservices RCA; bổ sung một số kiểm tra nguồn công khai ngày 24/11/2026. Không phải báo cáo systematic literature review hoàn chỉnh. Chưa có thực nghiệm mới, chưa tải/chạy toàn bộ benchmark, chưa chứng minh novelty hoặc xác suất được nhận bài. Các điểm số là đánh giá định hướng, không phải số liệu thực nghiệm.

## 1. Executive decision

**Chọn Microservices Root-Cause Analysis (RCA) làm hướng nghiên cứu chính.** Giữ Time-Aware RCA làm giả thuyết phương pháp, nhưng xây nền tảng đánh giá chung để có thể chuyển sang nghiên cứu thực nghiệm hoặc phương pháp luận nếu thuật toán không mang lại lợi ích. Chuẩn bị trước hai đề tài độc lập: Flaky Failure Triage và Budget-Aware Software Fault Localization.

| Ưu tiên | Phương án | Vai trò | Phụ thuộc vào RCA mới thắng baseline? |
|---|---|---|---|
| A | Time-Aware and Reliable RCA | Phương pháp chính | Có, đối với ít nhất một trade-off có ý nghĩa |
| B | Limits of Early RCA | Thực nghiệm về giới hạn bằng chứng | Không; vẫn cần phát hiện mới hoặc kết luận tương đương đủ chặt |
| C | Temporal Evaluation Bias Audit | Phương pháp luận đánh giá | Không; vẫn cần đóng góp khác biệt với prior art |
| D | Flaky Failure Triage | Dự phòng độc lập 1 | Không phụ thuộc kết quả RCA; novelty riêng chưa khóa |
| E (mới) | Budget-Aware Software Fault Localization | Dự phòng độc lập 2 | Không phụ thuộc RCA hoặc dữ liệu flaky test; novelty riêng chưa khóa |

**Hard go/no-go chậm nhất cuối tuần 6.** Không kéo dài RCA nếu tất cả A/B/C không còn đóng góp khoa học. Không xem D/E như bảo đảm có paper Q1; kiểm chứng feasibility và novelty của chúng từ tuần đầu.

### 1.1. Vì sao đổi từ WebRTC sang Microservices RCA?

- WebRTC Fault Diagnosis (hướng ban đầu của EASE 2027) có giá trị thực tiễn nhưng cần dựng testbed, tạo và xác minh lỗi, đồng bộ telemetry/video/audio và kiểm tra external validity. Chưa có benchmark đáp ứng toàn bộ yêu cầu đã được xác nhận.
- Microservices RCA đã có public benchmark với nhãn dịch vụ/nguyên nhân được chú thích và các baseline. Điều này chuyển công sức từ tạo dữ liệu sang kiểm chứng giả thuyết.
- Không mặc định multimodal, LLM, deep learning hay dashboard là novelty. Chỉ thêm thành phần nếu giải quyết được vấn đề và có bằng chứng lợi ích.
- Ràng buộc giữ nguyên: khoảng 24 tuần, RTX 3050 6 GB hoặc CPU, không API trả phí, không survey/MOS/ACR mới, không tuyển người dùng, không annotation thủ công quy mô lớn. Ưu tiên artifact có thể tái lập và hữu ích cho kỹ sư.

### 1.2. GitHub

- Name / local folder: `Microservices-RCA`
- Description: `An empirical research framework for reliable and time-aware root cause analysis in microservice systems, focusing on telemetry availability, diagnostic reliability, and reproducible evaluation.`
- Private; README; Python `.gitignore`; `main`; license tạm chưa chọn cho repo riêng (không vì vậy mà được bỏ qua license của dependencies/dataset).
- Initial commit: `Initialize microservices RCA research repository`
- Working title (chưa chốt): *Time-Aware and Reliable Root Cause Analysis for Microservice Systems: An Empirical Investigation of Telemetry Availability and Diagnostic Reliability.*

## 2. Tạp chí mục tiêu và điều kiện chi phí

### 2.1. Danh sách ưu tiên

Điểm fit bên dưới là thứ tự định hướng từ các trao đổi trước, không phải acceptance rate. Mục tiêu SJR dùng cùng subject category **Software** cho 2023–2025 (ba năm gần nhất được tìm thấy trong vòng tra cứu), không trộn JCR, CiteScore hay best quartile khác category. Dấu `?` = chưa có bằng chứng trực tiếp đủ rõ trong vòng kiểm tra này.

| Tạp chí | Fit/10 | SJR Software 2023 / 2024 / 2025 | APC và trạng thái | Hướng phù hợp nhất |
|---|---:|---|---|---|
| [Journal of Systems and Software (JSS)](https://www.scimagojr.com/journalsearch.php?q=19309&tip=sid) — Elsevier | 9.0 | ? / Q1 / ? | Subscription dự kiến không APC; trang publisher trả 403 trong vòng kiểm tra, chưa xác nhận phí bắt buộc | A, B; D/E nếu có công cụ và validation mạnh |
| [Information and Software Technology (IST)](https://www.scimagojr.com/journalsearch.php?q=18732&tip=sid) — Elsevier | 8.5 | Q1 / Q1 / ? | Subscription dự kiến không APC; chưa truy cập được trang phí chính thức | A, C, D, E; nhấn mạnh cải thiện quy trình kỹ thuật |
| [Empirical Software Engineering (EMSE)](https://www.scimagojr.com/journalsearch.php?q=18650&tip=sid) — Springer Nature | 8.5 | Q1 / Q1 / Q1 | Publisher xác nhận subscription không APC; OA tùy chọn có phí; còn kiểm tra khoản phụ nếu có | B, C, D, E; thực nghiệm chặt, reproducibility |
| [IEEE Transactions on Software Engineering (TSE)](https://www.scimagojr.com/journalsearch.php?q=18711&tip=sid) — IEEE | 7.0 | ? / Q1 / Q1 | Traditional route có sẵn; có mandatory overlength page charges nếu vượt giới hạn | A/C/E khi đóng góp tổng quát và validation đặc biệt mạnh |
| [ACM TOSEM](https://www.scimagojr.com/journalsearch.php?q=18121&tip=sid) | Không ưu tiên vì phí | ? / Q1 / Q1 | ACM chuyển sang full OA từ 01/01/2026; không mặc định APC = 0, chỉ cân nhắc nếu có xác nhận tài trợ/miễn phí phù hợp | Không đưa vào danh sách miễn phí mặc định |

**Kết luận kiểm chứng:** EMSE hiện có bằng chứng tốt nhất cho cả chuỗi Q1 Software 2023–2025 (từ các đoạn dữ liệu SCImago được lập chỉ mục) và lộ trình subscription không APC (trang chính thức). SCImago trả 403 khi mở trực tiếp bảng chi tiết, vì vậy cần lưu lại bảng quartile gốc trước khi khóa danh sách. Không tự suy ra Q1 Software 2025 của JSS chỉ từ Q1 Hardware and Architecture/Information Systems; không coi JSS/IST/TSE đã đủ mọi điều kiện. JSS vẫn là ứng viên ưu tiên về scope cho phương pháp ứng dụng, còn EMSE có thể là lựa chọn đầu cho Plan B/C.

### 2.2. Nguồn chính thức và việc cần xác minh trước nộp

- JSS: [journal](https://www.sciencedirect.com/journal/journal-of-systems-and-software) · [insights](https://www.sciencedirect.com/journal/journal-of-systems-and-software/about/insights) · [guide for authors](https://www.sciencedirect.com/journal/journal-of-systems-and-software/publish/guide-for-authors).
- IST: [journal](https://www.sciencedirect.com/journal/information-and-software-technology) · [insights](https://www.sciencedirect.com/journal/information-and-software-technology/about/insights) · [guide for authors](https://www.sciencedirect.com/journal/information-and-software-technology/publish/guide-for-authors).
- EMSE: [publishing options and fees](https://link.springer.com/journal/10664/how-to-publish-with-us). Trang này nói rõ subscription không APC; OA được niêm yết 3.390 USD tại thời điểm tra cứu (không cần chọn OA nếu không có yêu cầu từ nhà tài trợ).
- TSE: [hybrid publication](https://www.computer.org/digital-library/journals/ts/cfp-ieee-transactions-on-software-engineering) · [IEEE Computer Society author resources / overlength policy](https://www.computer.org/publications/author-resources).
- ACM: [thông báo về full OA 2026](https://ht.acm.org/ht2026/open-calls/submission-instructions/open-access-publishing-at-acm/).

APC = 0 khác với tổng chi phí = 0. Xác minh submission fee, page/overlength, color charges, article type, funder mandate và quyền lưu author-accepted manuscript. Subscription thường giới hạn quyền truy cập bản xuất bản; không phải diamond OA. Không dựa vào waiver chưa chắc chắn. Khi chốt journal, lấy bằng chứng có ngày kiểm tra và kiểm tra lại sát ngày nộp. Không gửi đồng thời một bản thảo đến nhiều journal.

## 3. Dữ liệu, oracle và khả năng triển khai

| Benchmark | Bằng chứng hiện có | Vai trò | Rủi ro / việc phải audit |
|---|---|---|---|
| [RCAEval](https://github.com/phamquiluan/RCAEval), [Zenodo](https://zenodo.org/records/14590730), [HF](https://huggingface.co/datasets/phamquiluan/RCAEval), [paper](https://arxiv.org/abs/2412.17015) | 735 failure cases, 3 hệ thống (Online Boutique, Sock Shop, Train Ticket), 11 loại lỗi; repository mô tả Parquet khoảng 3,4 GB và nhãn root cause | Primary, ưu tiên subset nhỏ | Khóa version/commit; modality khác nhau theo suite; timestamp và oracle; license dữ liệu; split theo case/system |
| [AnoMod](https://github.com/EvoTestOps/AnoMod), [paper](https://arxiv.org/abs/2601.22881) | Ứng viên đa nguồn logs/metrics/traces và tín hiệu khác từ trao đổi trước | External validation nếu tương thích | Chưa tái kiểm tra đầy đủ schema, số ca, oracle, license; không bắt buộc ghép dataset |
| [Fault Propagation-Aware Benchmark](https://operationspai.github.io/revisiting-rca-evaluation/), [FSE 2026](https://conf.researchr.org/details/fse-2026/fse-2026-research-papers/171/Rethinking-the-Evaluation-of-Microservice-RCA-with-a-Fault-Propagation-Aware-Benchmar), [paper](https://arxiv.org/abs/2510.04711), [artifact](https://zenodo.org/records/19494726), [record](https://zenodo.org/records/17105974) | Tác giả báo cáo 1.430 ca đã xác minh từ 9.152 lượt injection, 25 loại lỗi / 6 nhóm, nhãn phân cấp tới code | Stress test về độ khó/lan truyền lỗi | Kiểm tra artifact nào chứa dữ liệu thật, dung lượng, license, label mapping; không mặc định đủ 1.430 ca tải/chạy được trên máy |

### 3.1. Data contract

- Đơn vị độc lập là incident/failure case; không coi các window từ cùng incident là mẫu độc lập. Giữ `case_id`, `system_id`, fault family, version và manifest riêng.
- Root-cause service/component là target chính. Ground truth được chú thích hoặc fault injection không tự động chứng minh nguyên nhân nhân quả trong production. Không trộn service-level với code-level khi tính metric.
- Tách `event_time` (thời điểm sự kiện), `arrival_time` (thời điểm collector nhận dữ liệu), `decision_time` (thời điểm chẩn đoán) và `fault_injection_time` (metadata oracle). Nếu thiếu arrival time thì chỉ nghiên cứu event-time replay hoặc mô phỏng latency; không claim production real-time.
- Metadata tiêm lỗi, file path, tên scenario, ground-truth labels, future records và normalization fit trên test không được lọt vào features. Chỉ dùng timestamp tiêm lỗi để định nghĩa reference/oracle condition; không làm đầu vào deployment giả lập.
- Trước mọi thí nghiệm: tải mẫu, kiểm tra checksum, license theo phiên bản, timezone/time unit, coverage và baseline, tính nhất quán nhãn; log failed cases, không xóa im lặng. Không commit raw data vào GitHub.

## 4. Novelty audit — các nguy cơ đã phát hiện

### 4.1. Công trình cạnh tranh quan trọng

| Prior art | Nội dung đã biết | Hướng bị đe dọa |
|---|---|---|
| [BARO (2024)](https://arxiv.org/abs/2405.09330), [DOI](https://doi.org/10.1145/3660805) | Online change-point detection kết hợp RCA; nghiên cứu đầu vào và thời điểm lỗi | A/B/C: chỉ nói RCA online hoặc window ngắn là không đủ |
| [RCAEval](https://arxiv.org/abs/2412.17015) | Benchmark và baseline nhiều nguồn, công cụ đánh giá | A/B/C: không claim benchmark đa nguồn đầu tiên |
| [EASE-RCA (2026)](https://www.sciencedirect.com/science/article/abs/pii/S0164121226003997) | Service-level ranking và bằng chứng từ chuỗi metrics/logs/traces không cần trace topology, có báo cáo thời gian chẩn đoán; đăng JSS | A: explainability hoặc inference nhanh đơn thuần không đủ |
| [Rethinking the Evaluation of Microservice RCA (FSE 2026)](https://operationspai.github.io/revisiting-rca-evaluation/) | Benchmark có lan truyền lỗi và nhãn phân cấp; đánh giá lại 11 phương pháp và phát hiện hạn chế của benchmark cũ | B/C: audit chung về benchmark hoặc baseline đơn giản thắng SOTA đã có |
| [Beyond Fault Localization: A Trajectory-Level Study of LLM Agents for Microservice RCA (2026)](https://arxiv.org/abs/2608.21310) | Phân tích quá trình truy xuất và sử dụng bằng chứng của agent trên benchmark | A/B: evidence trajectory không tự động là mới |

Các tên MRCA, MicroIRC, TORAI, MHP-RCA, CARE, VerifyOps/VerifyRCA, Trustworthy RCA và *Too Many Cooks* cũng đã xuất hiện trong vòng rà soát trước. Chúng là **hàng đợi cần đối chiếu toàn văn và DOI chính xác**, không dùng để khẳng định novelty overlap định lượng trước khi xác minh. Các mô tả và điểm overlap của Deep Research trước chưa đủ thay cho một claim-by-claim matrix.

**Hệ quả:** multimodal fusion, missing telemetry, calibration/abstention, evidence explanation, cross-system generalization và cost-aware acquisition đều là vùng cạnh tranh. Khoảng trống ứng viên hẹp hơn là giao thức đánh giá và chính sách ra quyết định tuần tự với dữ liệu chỉ khả dụng tại thời điểm đó, đối chứng với các baseline cùng điều kiện thông tin và cùng ngân sách. Khoảng trống này vẫn chưa được xác nhận.

### 4.2. Ma trận novelty sơ bộ (không phải kết quả review hệ thống)

| Claim ứng viên | Rủi ro overlap | Việc phải chứng minh |
|---|---|---|
| Multi-source RCA | Rất cao | Không dùng làm claim độc lập |
| Online/time-aware RCA | Cao | Khác BARO và các protocol online ở nhiệm vụ cụ thể, không chỉ cắt window |
| Adaptive stop/abstain | Cao | So với fixed-window, confidence threshold và sequential policies; audit prior art |
| Temporal evidence limits | Trung bình–cao | Phát hiện có tính tổng quát hoặc equivalence hữu ích, không chỉ “thêm data tốt hơn” |
| Temporal evaluation bias | Trung bình–cao | Cô lập từng giả định; chứng minh khác biệt với BARO và FSE 2026 |

Trước khi khóa novelty: lập bảng 10–15 bài sát nhất theo problem, data, RQ, method, time assumptions, baselines, metrics, conclusions; lưu DOI, phiên bản, đoạn bằng chứng. Điểm overlap nếu dùng: 0 = khác bài toán; 5 = trùng một phần quan trọng; 10 = cùng câu hỏi, thiết lập và kết luận. Không gán điểm chính xác khi chưa đọc nguồn.

## 5. Plan A — Time-Aware and Reliable RCA (primary)

**Research problem:** Tại mỗi thời điểm sau cảnh báo, kỹ sư có bao nhiêu bằng chứng để định vị lỗi? Khi nào hệ thống nên đưa ra chẩn đoán, khi nào nên đợi hoặc từ chối kết luận?

**RQ-A1:** Với cùng lượng thông tin khả dụng, chính sách chẩn đoán tuần tự có cải thiện trade-off giữa accuracy, thời gian và coverage so với fixed-window policies không?  
**RQ-A2:** Lợi ích thay đổi như thế nào theo fault family, modality, system và độ trễ/thiếu dữ liệu?  
**RQ-A3:** Mức rủi ro chẩn đoán đã hiệu chỉnh trên validation có được duy trì ở held-out incidents/system không?

### 5.1. Proposed system

```text
Incident replay / alert anchor
           |
           v
  Timestamp-aware data gate <--- Metrics / Logs / Traces
           |
           v
  RCA backend (rules / BARO / other reproducible baselines)
           |
           v
  Ranked services + confidence / evidence references
           |
           v
  Decision policy: STOP / WAIT / ABSTAIN
           |
           v
  Diagnostic report + decision trace + evaluation
```

Bắt đầu bằng CPU-friendly RCA backends có sẵn; controller là phần phương pháp ứng viên, không cần train LLM. Chỉ phát triển fusion/model mới khi audit và pilot chứng minh cần thiết.

### 5.2. Công thức nghiên cứu đề xuất (chưa phải novelty đã xác minh)

Với incident `i`, tập dịch vụ ứng viên `S_i`, ground truth `y_i`, và thời điểm quyết định `t`:

- `E_i(t) = {e : available_time(e) <= t}`: dữ liệu khả dụng tại thời điểm `t` (hoặc timestamp sự kiện trong replay nếu không có arrival time).
- `r_i(t) = f(E_i(t))`: thứ hạng dịch vụ từ backend RCA.
- `q_i(t)`: confidence đã hiệu chỉnh trên validation, ước lượng xác suất top-k chứa root cause; không coi raw score là xác suất.
- `tau_i = min {t : q_i(t) >= theta AND policy constraints satisfied}`: thời điểm quyết định đầu tiên; nếu không đạt trước `T_max`, abstain.

Một hàm loss ứng viên, chỉ sử dụng sau khi thống nhất chi phí hoặc làm sensitivity analysis:

`L_i = c_wrong * I[stop and incorrect] + c_wait * elapsed_time + c_data * processed_data + c_abstain * I[abstain]`

Các đại lượng cần chuẩn hóa đơn vị hoặc định giá rõ. Không chọn trọng số sau khi nhìn kết quả test. Nếu không có chi phí vận hành thật, báo cáo Pareto frontier và các kịch bản chi phí giả định, không claim ROI thực tế.

### 5.3. Baselines và tiêu chí thành công

So sánh với simple anomaly score/z-score, BARO, RCD, CIRCA, ít nhất một multi-source baseline tái lập được, fixed-window policies và cùng backend với confidence threshold đơn giản. Chọn bộ baseline cuối sau audit compatibility; không bắt buộc mọi thuật toán hỗ trợ mọi modality. Full-incident hindsight và oracle fault time chỉ là reference conditions, không phải online competitor công bằng.

Plan A chỉ được coi là có tín hiệu tốt nếu cải thiện accuracy, hoặc đạt accuracy không kém hơn trong biên đã định trước đồng thời cải thiện latency/chi phí, hoặc cải thiện trade-off risk–coverage có ý nghĩa. Không tuyên bố thắng SOTA chỉ từ một split hay một mức threshold.

## 6. Plan B — Limits of Early RCA (fallback nội bộ 1)

**Working title:** *The Limits of Early Root Cause Analysis: An Empirical Study of Temporal Evidence Availability in Microservice Systems.*

- B1: So sánh đường cong accuracy–observation horizon của nhiều backend trên cùng incidents, cùng anchor, cùng tập candidate services.
- B2: Định lượng mức thay đổi khi thêm modality trên đúng tập incident có đủ dữ liệu; tách giá trị thông tin khỏi thay đổi sample composition.
- B3: Xác định fault families, propagation patterns hoặc môi trường có giới hạn chẩn đoán sớm rõ ràng; báo cáo độ bất định và replication giữa benchmark.
- Nếu hiệu ứng gần 0, kiểm tra CI và equivalence/non-inferiority với biên có ý nghĩa kỹ thuật đã khóa. Không diễn giải p > 0.05 là bằng chứng hai phương pháp tương đương.

**Go:** phát hiện thực nghiệm mới, có ý nghĩa kỹ thuật và lặp lại được, hoặc kết luận tương đương đủ chính xác để thay đổi quyết định thu telemetry. **No-go:** chỉ thấy “nhiều dữ liệu hơn thì tốt hơn”, hoặc hiệu ứng không ổn định/đã có prior art. BARO và FSE 2026 là đối chứng bắt buộc.

## 7. Plan C — Temporal Evaluation Bias Audit (fallback nội bộ 2)

**Working title:** *Auditing Temporal Evaluation Bias in Microservice Root Cause Analysis.*

Kiểm tra tác động của các giả định về thông tin mà protocol cung cấp cho thuật toán:

| Điều kiện reference | Điều kiện deployment-like | Cách cô lập |
|---|---|---|
| Oracle injection onset | Alert onset từ detector hoặc alert log hợp lệ | Giữ backend và incidents; thay anchor, kiểm tra cách tính thời gian |
| Full-incident records | Causal prefixes / dữ liệu tới decision time | Giữ decision horizon hoặc báo cáo rõ hindsight comparison |
| Đầy đủ telemetry | Missingness / delay định trước | Giữ cùng case cohort và masks; latency mô phỏng ghi rõ |
| Same-system evaluation | Held-out-system (nếu schema hỗ trợ) | Giữ nguyên pipeline, không tune trên test |

Không gọi mọi khác biệt giữa full-window và early-window là “bias” hay “leakage”: full-window có thể hoàn toàn hợp lệ nếu nhiệm vụ gốc là postmortem RCA. Chỉ gọi optimism/bias khi protocol không phù hợp với claim online/deployment đã định nghĩa. Báo cáo alert misses, false positives nếu có normal periods và độ trễ detector; nếu dataset chỉ gồm fault cases thì không suy ra false alarms production.

**Go:** audit phát hiện hoặc loại trừ được một sai lệch có ý nghĩa trong một estimand rõ ràng, với đối chứng paired, và khác đóng góp FSE 2026/BARO. **No-go:** không có timestamps đủ tin cậy, hoặc kết luận đã được công bố; không đổi tên Plan B thành Plan C để cứu bài.

## 8. Plan D — Flaky Failure Triage (independent fallback 1)

**Bài toán:** Phân biệt test failure có liên quan đến tính không ổn định của test với failure do lỗi phần mềm; hỗ trợ CI quyết định rerun, investigate hoặc abstain, không tự động bỏ qua failure nguy hiểm.

### 8.1. Dataset và ground truth

- [230,439 Test Failures Later: An Empirical Evaluation of Flaky Failure Classifiers (2024)](https://ieeexplore.ieee.org/abstract/document/10638563): 230.439 failure messages, 498 flaky tests từ 22 dự án Java, theo công bố của tác giả.
- [Zenodo dataset](https://doi.org/10.5281/zenodo.10531160), [artifact](https://github.com/AlshammariA/FailureLogClassifiers), [data processing description](https://github.com/AlshammariA/FailureLogClassifiers/blob/main/processing-dataset/README.md). True-failure portion được thu bằng mutation testing (PIT), không được gọi toàn bộ là lỗi production thực tế. 230.439 messages không phải 230.439 lỗi độc lập.
- [IDoFT](https://github.com/TestingResearchIllinois/idoft): dữ liệu flaky tests bổ sung để kiểm tra provenance/reproduction nếu phù hợp; không mặc định có cặp true-failure logs tương đương.

### 8.2. Research framing và rủi ro cập nhật

Ứng viên ban đầu: quyết định triage dưới chi phí bất đối xứng, bởi dự đoán nhầm true failure thành flaky có thể nghiêm trọng hơn rerun không cần thiết. Tuy nhiên, **vòng kiểm tra 24/11/2026 tìm thấy artifact rất sát**: [Failure-log ranking and selective dismissal across projects](https://zenodo.org/records/23645351), dùng dữ liệu Alshammari et al. và selective classification. Chưa đọc manuscript đầy đủ. Vì vậy không được xem cross-project selective dismissal hoặc abstention đơn thuần là novelty.

Câu hỏi cạnh tranh cần audit: chi phí/rủi ro thay đổi thế nào khi chuyển từ mutation-generated failures sang verified real regressions, hoặc khi thiết kế sequential rerun policy có ground truth kết quả rerun? Chỉ thực hiện nếu nguồn dữ liệu bổ sung thật sự chứa các nhãn cần thiết. Không ghép tùy tiện Defects4J/IDoFT vào dataset để tạo nhãn giả. Nếu thiếu oracle cho rerun outcomes thì đánh giá offline triage, không claim tiết kiệm rerun thực tế.

Baselines: exact/normalized log matching, TF-IDF + classifier, phương pháp của artifact 2024, calibrated/threshold policies và prior art 2026 nếu tái lập được. Split theo project/test identity và nhóm log gần trùng; metrics: true failure false-dismissal rate, risk–coverage, precision/recall, chi phí theo kịch bản. Prototype: CI triage report với bằng chứng và khuyến nghị investigate/rerun, không cần khảo sát.

**Go:** có khoảng trống khác biệt với paper 2024 và artifact 2026, dữ liệu hợp lệ, baseline tái lập. **No-go:** mutation-only evidence không đủ cho claim, không có nhóm độc lập để test, hoặc novelty bị chiếm. Khi đó chuyển sang Plan E đã audit trước.

## 9. Plan E (bổ sung) — Budget-Aware Software Fault Localization (independent fallback 2)

**Working title:** *Budget-Aware Fault Localization: An Empirical Study of Diagnostic Evidence and Ranking Stability in Software Debugging.*

### 9.1. Lý do chọn

Đây là đề tài khác RCA ở mức code và test execution, khác D ở target định vị vị trí lỗi thay vì phân loại failure. Không phụ thuộc telemetry microservices, flaky labels hay GPU lớn. Có thể dùng spectrum-based fault localization (SBFL) với CPU và test coverage đã lưu để giảm chi phí thiết lập môi trường.

**Workflow ứng dụng:** failing test → lấy coverage/results hiện có → xếp hạng method/class nghi vấn → bổ sung test evidence trong giới hạn ngân sách → báo cáo danh sách kiểm tra hoặc trạng thái chưa đủ bằng chứng. Không tự sửa code, không cần khảo sát developer.

### 9.2. Dữ liệu sẵn và oracle

| Dataset | Bằng chứng | Cần kiểm tra |
|---|---|---|
| [Defects4J](https://github.com/rjust/defects4j) | Benchmark Java có buggy/fixed versions, fault-triggering tests, metadata. README hiện liệt kê 854 active bugs và 10 deprecated; số 835 trong trao đổi trước thuộc phiên bản cũ | Pin release, Java version, test coverage availability, patch location mapping và license từng phần |
| [Existing fault-localization data](https://bitbucket.org/rjust/fault-localization-data) | README Defects4J dẫn đến artifact liên quan | Kiểm tra truy cập, format, scope, version, quyền tái sử dụng; ưu tiên coverage matrices thay vì rerun tất cả |
| [BugsInPy](https://arxiv.org/abs/2401.15481), [repo](https://github.com/soarsmu/BugsInPy) | Công bố gốc 493 lỗi / 17 dự án Python; phiên bản sau có thể khác | Chỉ dùng để replication nếu lấy được spectra tương thích; không bắt buộc hai ngôn ngữ ngay từ đầu |

Ground truth dựa vào developer fix và test tái hiện lỗi. Patch-touched lines không nhất thiết là tất cả hoặc duy nhất các nguyên nhân; dùng mapping method/class và ghi rõ trường hợp deletion, multi-location fixes, ambiguous labels. Test được thêm sau bug report/fix không mặc định khả dụng trước khi chẩn đoán.

### 9.3. Novelty ứng viên — không mặc định đã mới

**RQ-E1:** Khi giới hạn số passing tests hoặc ngân sách thực thi, các SBFL rankings thay đổi tới mức nào so với full-suite reference, trên cùng failing tests và bug cases?  
**RQ-E2:** Có thể ưu tiên bổ sung bằng chứng theo mức bất ổn của ranking để giữ khả năng định vị lỗi với ít test executions hơn không?  
**RQ-E3:** Kết luận có giữ được nếu tách tests sẵn trước fix khỏi tests được thêm sau fix và đánh giá held-out projects không?

Baseline: full-suite Ochiai/Tarantula/DStar (công thức chuẩn), stack-trace-only nếu có, random budgeted sampling nhiều seed, coverage-diversity selection, fixed-budget policies và strongest test selection/localization baseline sau audit. So sánh cùng test pool và cùng ngân sách; dùng số lượt test như proxy nếu không có runtime; không quy đổi thành phút tiết kiệm nếu chưa đo.

**Đã có đối thủ cạnh tranh cần đọc trước:**

- [Revisiting Defects4J for Fault Localization in Diverse Development Scenarios (MSR 2025)](https://doi.org/10.1109/MSR66628.2025.00022): đã nghiên cứu test được thêm/chỉnh sau bug report/fix và ảnh hưởng của setup đến fault localization. RQ-E3 không đủ làm novelty độc lập.
- [An empirical study of fault localization in Python programs (EMSE 2024)](https://doi.org/10.1007/s10664-024-10475-3): đánh giá nhiều kỹ thuật FL, accuracy/efficiency trên BugsInPy. Không claim nghiên cứu FL Python đầu tiên.
- [On Context Switching in Spectrum-Based Fault Localization (2026)](https://ieeexplore.ieee.org/abstract/document/11369960): đã có cost proxy xét chuyển method/class khi kiểm tra lỗi.
- [Denoising Fault Localization with Test Line Proximity (FSE 2026)](https://doi.org/10.1145/3808110): đã sử dụng weighting theo temporal proximity trong FL; không coi weighting bằng chứng thông thường là mới.
- [MADAG Strategy (2023)](https://doi.org/10.3390/app13020819): test selection/prioritization cho fault localization. Cần so sánh trực tiếp với các phương pháp chọn test đã có, không coi budget-aware test selection nói chung là khoảng trống.

Khoảng trống ứng viên là **đo độ ổn định của thứ hạng dưới ngân sách và thiết kế quyết định thu thêm bằng chứng có kiểm soát**, trong thiết lập test availability hợp lệ. Phải đối chiếu thêm bài gần nhất; nếu đã có cùng policy và protocol thì bỏ. Dự phòng này không phải lời khẳng định novelty mới.

### 9.4. Kế hoạch pilot và đường lui

- Trong tuần 1–2: xác minh artifact coverage, chạy 1–2 projects / khoảng 20–30 bugs nếu có thể; kiểm tra test and patch mapping, tái lập ít nhất Ochiai và random selection.
- Tính Top-k, MRR/Mean First Rank, EXAM (quy định tie handling và granularity), rank stability, test count, runtime nếu đo thực tế; bootstrap ở cấp bug/project.
- Nếu policy không thắng, nghiên cứu empirical ranking stability chỉ khi có phát hiện mới hoặc equivalence hữu ích. Nếu cả hai không đủ, hard no-go thay vì thêm ML tùy tiện.
- Ưu tiên EMSE cho empirical study; IST/JSS nếu có đóng góp workflow/method rõ; TSE chỉ khi evidence đủ mạnh. Áp dụng cùng yêu cầu SJR/APC của mục 2.

## 10. So sánh phương án và kịch bản thất bại

Điểm 0–10 dưới đây là heuristic từ trao đổi trước cho A–D; E được bổ sung và D hạ novelty do artifact 2026 tìm được. Trọng số bằng nhau; điểm trung bình làm tròn một chữ số. Không dùng làm bằng chứng khả năng được nhận bài. Readiness cao phản ánh có benchmark công khai, không hàm ý đã tái lập hoặc mọi trường cần thiết đều có.

| Tiêu chí | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|
| Dataset readiness | 9 | 9 | 9 | 9 | 9 |
| Novelty tiềm năng | 7 | 6.5 | 6.5 | 5 | 5.5 |
| Khả thi | 8 | 9 | 9 | 8.5 | 8 |
| Giá trị ứng dụng | 9 | 8 | 7.5 | 9 | 8.5 |
| Ít phụ thuộc vào thắng baseline | 5 | 9 | 9 | 7 | 8 |
| Trung bình | **7.6** | **8.3** | **8.2** | **7.7** | **7.8** |

B/C đạt điểm an toàn cao vì là câu hỏi thực nghiệm, không vì chắc chắn có novelty. D/E gần nhau; kiểm tra cả hai, chọn theo oracle, availability và claim audit, không theo chênh lệch 0,1 điểm. Plan E có thể được ưu tiên nếu coverage artifact dễ chạy và Plan D trùng selective dismissal.

| Kịch bản | Quyết định |
|---|---|
| A có cải tiến trade-off có ý nghĩa | Theo A, dùng B/C bổ trợ và báo cáo giới hạn |
| A không thắng, nhưng có phát hiện temporal evidence đáng kể | Theo B nếu độc lập và mới |
| A/B thất bại, C tìm thấy hoặc loại trừ một sai lệch quan trọng | Theo C nếu thiết kế đủ mạnh và khác prior art |
| A/B/C đều âm tính không kết luận được hoặc trùng novelty | Dừng RCA; chuyển D/E đã audit và có pilot |
| D cũng trùng hoặc thiếu oracle | Chuyển E nếu pass gates |
| E cũng không còn đóng góp | Dừng và mở vòng chọn đề tài khác, xuất artifact/technical report nếu có giá trị; không ép Q1 |

**Negative result != nghiên cứu thất bại**, nhưng không tự động là đóng góp. Phân biệt: (1) hiệu ứng âm có ý nghĩa; (2) hiệu ứng tương đương trong biên thực tiễn đã định trước; (3) dữ liệu quá ít/CI quá rộng, không kết luận được; (4) giả thuyết đã bị prior art giải quyết. Trường hợp 3/4 không thể được cứu chỉ bằng viết lại introduction.

## 11. Thiết kế thực nghiệm dùng chung cho A/B/C

### 11.1. Fair comparison

1. Khóa dataset version, case cohort, ground-truth granularity, horizon grid, alert anchor, outcome và cost definition trước final test.
2. Tách train/validation/test theo incident; báo cáo leave-one-system-out khi khả thi. Không đánh giá window-level random split. Threshold, calibration, hyperparameter chỉ chọn bằng train/validation. Tránh tuning qua benchmark test nhiều lần.
3. Cùng incident, cùng backend, cùng time anchor và cùng dữ liệu khả dụng khi so sánh policy. Hindsight/reference và oracle conditions ghi riêng. Thử từng yếu tố trước, factorial design khi đủ tài nguyên; không gộp cả bốn thay đổi rồi quy tác động cho một yếu tố.
4. Baseline rule/heuristic đơn giản bắt buộc bên cạnh SOTA; strong baseline tái lập được quan trọng hơn số lượng model.
5. Prefix windows minh họa 10/30/60/120/300 giây chỉ là ứng viên; chọn lại từ sampling rate và coverage của dataset, không mặc định phù hợp.

### 11.2. Metrics

- Accuracy@1/@3/@5, Avg@5 hoặc MRR theo định nghĩa benchmark; multi-root nếu oracle hỗ trợ thì dùng set-based metric phù hợp.
- Decision latency: từ alert anchor, tách observation waiting, compute time, và ingestion delay nếu có; báo cáo p50/p95, deadline coverage; không loại abstentions để tạo latency đẹp.
- Risk–coverage, selective error, Brier/reliability khi confidence probabilistic; calibration on validation, evaluate trên held-out.
- Data use: records/bytes xử lý hoặc truy xuất, wall-clock, peak RAM/CPU. Dataset bytes offline không phải network/storage savings production.
- Failure analysis theo fault family, severity và system nếu metadata cho phép. Báo cáo unknown/missing cases.

### 11.3. Thống kê và pre-registration

Paired effect sizes và 95% confidence intervals ở cấp incident; cluster/bootstrap có xét grouping phù hợp. Chỉ có ba hệ thống RCAEval nên system-level generalization còn hạn chế, không tạo hàng nghìn pseudo-replicates từ windows. Pilot dùng để ước lượng variance, power/precision và chọn practical margin; không tùy tiện chốt “cải thiện 5%” làm ngưỡng khoa học. Nếu đánh giá equivalence/non-inferiority, xác định margin trước khi xem final test; điều chỉnh multiple comparisons phù hợp, công bố cả null/negative outcomes. Ghi rõ exploratory vs confirmatory.

### 11.4. Application artifact không cần khảo sát

CLI hoặc web demo mỏng để replay incident, cập nhật danh sách dịch vụ nghi vấn, hiển thị timestamp/evidence reference, confidence, trạng thái WAIT/STOP/ABSTAIN và lý do. Xuất JSON/CSV decision trace để tái lập. Đo localization accuracy, diagnostic latency, compute/data cost, traceability completeness. Các proxy này không chứng minh developer productivity hoặc user satisfaction; không cần dashboard phức tạp, không claim automated remediation nếu chưa có oracle recovery.

## 12. Milestones và kill criteria (24 tuần)

| Mốc | Deliverable | Quyết định |
|---|---|---|
| W1 | Literature matrix A/B/C, D/E; xác minh link, license, timestamp và nhãn; lấy mẫu dataset | Loại claim đã trùng; ưu tiên data-ready |
| W2 | RCA baseline chạy trên subset và manifest; pilot coverage/logs của D/E | Không chạy model lớn nếu oracle hoặc baseline chưa hợp lệ |
| W3 | Prefix replay + no-future/leakage tests + paired protocol | Nếu không có arrival time, hạ claim xuống event-time replay; nếu không có event time hợp lệ, bỏ temporal framing |
| W4 | Pilot A/B/C và precision estimate; xác minh D/E closest prior art | Giữ ứng viên có tín hiệu hoặc câu hỏi đáng kiểm chứng |
| W5–6 | Decision memo; protocol freeze hoặc pivot | **Hard no-go RCA** nếu cả A/B/C không có novelty hợp lý, oracle fail, hoặc feasibility không đạt. Không đợi 6 tháng |
| W7–12 | Main evaluation, strong baselines, ablations, calibration, robustness | Khóa final test; kiểm tra reproducibility |
| W13–16 | Replication, failure analysis, resource metrics | Giới hạn claim nếu external validity thấp |
| W17–20 | Draft, figures/tables từ scripts, adversarial review, journal audit | Chọn journal theo đóng góp thực tế |
| W21–24 | Submission-ready paper + artifact | Không đồng nghĩa sẽ được journal chấp nhận trong 24 tuần |

Trong 2 tuần đầu, dành khoảng 80% thời gian cho RCA và 20% cho audit nhẹ D/E. Không xây ba hệ thống hoàn chỉnh song song. Nếu pivot, chuyển D/E sang repo riêng, tái sử dụng experiment registry, statistical scripts, split validation, CI và reporting; không giả định dữ liệu hay model RCA tái sử dụng trực tiếp.

## 13. Repository structure và việc cần làm trước

```text
Microservices-RCA/
  README.md
  .gitignore
  docs/
    research_decision.md
    literature_matrix.csv
    benchmark_audit.md
    experimental_protocol.md
    risk_register.md
    go_no_go.md
  configs/
  src/
    data/              # dataset adapters / validation
    replay/            # time gate / alert anchors
    baselines/         # wrappers / uniform ranking contract
    policies/          # fixed / adaptive / abstain
    evaluation/       # paired metrics / uncertainty
  tests/              # no future data, split, label, metrics
  scripts/
  data/README.md      # download instructions, no raw data in git
  artifacts/         # small reports / manifests; large outputs ignored
```

Definition of done cho pilot: có dataset version/checksum, labels riêng, ít nhất một baseline chạy được, output rank và metrics tái lập, no-leakage tests, manifest, chi phí tài nguyên được ghi. Chưa cần dựng dashboard, LLM, deep-learning model hay viết claim SOTA. Chưa có file/code nào trong cấu trúc trên được xác nhận đã triển khai.

## 14. Hàng đợi cần xác minh trước khi khóa hướng

- Đọc toàn văn BARO, EASE-RCA, FSE 2026 benchmark và các công trình sequential/uncertainty/cost-aware RCA đã nêu; lập claim-by-claim matrix với nguồn cụ thể.
- Audit RCAEval/AnoMod/FSE artifact về dữ liệu thực sự tải được, timestamps, alert availability, modality granularity, labels, license, version và runnable baseline. Không giả định 735 + 1.430 là tổng mẫu độc lập.
- Kiểm tra D: 2026 selective dismissal manuscript, domain shift giữa mutation và real failure, rerun outcome availability. Kiểm tra E: precomputed spectra, test availability, ranking stability và cost-aware FL literature.
- Xác minh đầy đủ Q1 Software ba năm và phí chính thức cho journal đã chọn, không chỉ dựa vào snippet. Lưu bằng chứng có ngày và page charge conditions.
- Đặt practical effect/equivalence margins, power/precision, protocol pre-registration sau pilot, trước final test.

## 15. Tài liệu và phạm vi sử dụng

- Nguồn nội bộ: `EASE_2027_CODEX_HANDOFF.md` (11/11/2026), các kết luận và phương án A–D trong chuỗi trao đổi đến 24/11/2026. Tài liệu handoff ban đầu mô tả WebRTC, không phải bằng chứng novelty cho microservices RCA.
- Các nguồn chính đã kiểm tra bổ sung được liên kết trực tiếp tại mục 2–9. Dữ liệu benchmark và số liệu của nghiên cứu khác là thông tin do tác giả công bố, không phải kết quả do dự án này tái lập.
- Không coi các mô tả Deep Research trước là xác nhận toàn văn nếu thiếu DOI, nguồn hoặc bằng chứng trực tiếp. Không có acceptance rate đáng tin để ước tính cơ hội Q1.

**Final decision:** giữ `Microservices-RCA` làm repository chính; khởi động bằng literature/data audit và baseline replay; ưu tiên A, chuẩn bị B/C từ đầu; giữ D và E làm hai đường lui độc lập đã có benchmark ứng viên công khai. Chỉ khóa phương pháp sau khi qua gate. Nếu không có đóng góp khoa học, dừng đúng lúc thay vì cứu bài bằng tuyên bố không được kiểm chứng.
