# Kế hoạch nâng chất lượng nghiên cứu DT083 vòng hai

Ngày lập: 2026-11-30, Asia/Saigon.

Trạng thái: **R01–R09 đã có bằng chứng nghiệm thu nghiên cứu. Run quality-v2-confirm-02 hoàn tất confirmation/benchmark lúc09:23 ngày2026-12-01; audit cuối đạt09:47, report/handoff và ZIP v2 được kiểm lại sau đó. Kết quả âm: E2 primary recall5/10 thấp hơn E1 3.18pp, CI95%[-5.53;-1.06]pp; không xác nhận cải thiện. 219 nhóm mới gồm109 validation/110 confirmation. Xem quality_v2_final_report.md và quality_v2_handoff.md để đọc kết luận, giới hạn và bằng chứng.**

Mục tiêu: giảm báo nhầm và cải thiện phát hiện mã hóa mô phỏng tỷ lệ thấp, đồng thời giữ phép so sánh tái lập, độc lập và có giới hạn diễn giải rõ ràng. Tiếp tục phát triển Python/CLI; không làm website, GUI, watcher, driver hoặc cơ chế dừng tiến trình.

## 1. Agent bắt đầu từ đâu

1. Đọc hướng dẫn repository áp dụng, kiểm tra `git status --short`, không sửa hoặc xóa thay đổi có sẵn của người dùng.
2. Đọc [báo cáo vòng một](partial_final_report.md), [bàn giao](partial_handoff.md), [protocol cũ](partial_encryption_protocol.md) và [kế hoạch đã hoàn thành](KE_HOACH_PHAT_TRIEN.md).
3. Đọc bảng nhiệm vụ R01–R09 ở mục 10; thực hiện nhiệm vụ chưa xong đầu tiên đủ phụ thuộc.
4. Sau mỗi nhiệm vụ, ghi code/config/run/artifact và lệnh kiểm tra làm bằng chứng. Không đánh dấu DONE chỉ vì code đã viết.
5. Tự xử lý quyết định kỹ thuật thông thường trong phạm vi. Nếu thiếu nguồn, quyền hoặc tài nguyên, ghi rõ việc chưa làm và tiếp tục các phần độc lập.

Đây là kế hoạch mới, không mở lại hoặc sửa kết quả nghiệm thu T01–T10. Các module/config/lệnh vòng hai trong tài liệu là **đề xuất cần triển khai**, trừ khi ghi rõ đã có.

## 2. Bằng chứng xuất phát và mục tiêu cụ thể

Theo báo cáo vòng một, run `partial-real-full-01` dùng 64 KiB/đoạn, budget 256 KiB/tệp, ba seed. Những số sau là số đã công bố trong báo cáo, không phải kết quả kiểm chứng lại ở tác vụ lập kế hoạch:

| Quan sát | Ý nghĩa cho vòng hai |
| --- | --- |
| Uniform recall khoảng 50,21–58,87%; FPR 12,67–23,33% tùy model | Ưu tiên chất lượng quyết định cấp tệp trước khi tăng số chiều thực nghiệm |
| Recall ở 5% mã hóa chỉ khoảng 16,67–26,67% | Phải tách lỗi lấy mẫu không trúng và lỗi nhận diện đoạn hỗn hợp |
| Adaptive tiết kiệm 21,93–26,15% byte, mọi dự đoán trùng uniform | Đóng góp hiện tại là giảm chi phí; không coi đây là cải thiện recall |
| Prevalence 92,86%; mỗi seed chỉ có 25 test source groups | Không chọn theo precision cao hoặc dùng số biến thể thay số nguồn độc lập |
| Nguồn từ Commons, kích thước 300–1024 KiB | Cần đánh giá dịch chuyển nguồn và hạn chế chọn mẫu |

Mục tiêu vòng hai:

- **Q1:** chọn ngưỡng/quy tắc cấp tệp theo ràng buộc FPR có giảm báo nhầm, và mất bao nhiêu recall?
- **Q2:** train với đoạn hỗn hợp có tăng recall ở tỷ lệ mã hóa 5–10% tại cùng mục tiêu FPR và ngân sách đọc không?
- **Q3:** kết quả còn giữ được trên nguồn chưa từng dùng và nhóm định dạng/nguồn khác không?

Mức FPR nghiên cứu chính dự kiến là **5%**, mức phụ là **10%**. Đây là operating targets để lựa chọn trên validation, không phải cam kết triển khai. Mức 1% chỉ báo thăm dò khi đủ dữ liệu; không tuyên bố đạt từ vài chục negative groups.

## 3. Giữ nguyên vòng một và tạo dữ liệu xác nhận mới

### 3.1 Bảo toàn artifact

- Giữ nguyên `runs/partial-real-full-01`, source snapshot, model bundles, lock và gói ZIP đã nghiệm thu.
- Trước khi thay đổi code, kiểm tra snapshot/hash và hướng dẫn replay; tạo manifest tham chiếu vòng một cho vòng hai. Không tự commit/push.
- Dùng run prefix `quality-v2-`; gói bàn giao mới mang tên khác, không ghi đè `results/DT083_submission.zip`.
- Không sửa `STATUS.md` theo hướng xóa giới hạn/lịch sử. Khi có kết quả mới, thêm mục riêng có ngày, phạm vi và nguồn artifact.

### 3.2 Dữ liệu cũ đã được xem

Toàn bộ dữ liệu vòng một được phép dùng cho phân tích khám phá hoặc train/development của vòng hai, nhưng không còn là holdout xác nhận độc lập cho cải tiến đã chọn từ kết quả đó. Đổi seed, đổi layout hay tạo ciphertext mới trên cùng nguồn không tạo ra nguồn test độc lập.

### 3.3 Phân vùng vòng hai

Tạo manifest tách rõ:

1. `train`: fit model và mọi preprocessing cần học.
2. `validation`: chọn nhãn hỗn hợp, model, segment/file threshold và aggregation.
3. `confirmation_test`: nguồn mới không giao nguồn/nhóm/nội dung với mọi nguồn đã dùng để phát triển phương pháp, chỉ mở sau lock.

Nguồn mới phải đối chiếu với toàn bộ 150 nguồn vòng một, không chỉ 65 nguồn từng vào test. Kiểm tra work/source identity, exact hash và near-duplicate theo cơ chế có sẵn; công bố giới hạn heuristic.

Không tự lặp ba split mới trên toàn bộ corpus rồi gọi chúng là ba holdout độc lập. Ưu tiên một confirmation holdout cố định; ba seed mới chỉ thay train/model RNG trong development. Đăng ký trước seed chính dùng cho primary analysis; các seed phụ là sensitivity, không chọn seed tốt nhất sau test.

### 3.4 Quy mô dự kiến và tính độc lập

- Mục tiêu ban đầu: thêm ít nhất 200 nhóm nguồn độc lập, chia khoảng 100 validation và 100 confirmation, ngoài nguồn train đang dùng. Đây là mốc vận hành, không phải bảo đảm đủ độ mạnh thống kê.
- Train ban đầu có thể dùng nguồn vòng một; nếu thêm nguồn train, chúng phải được phân vùng trước và không trừ ngầm vào số nhóm confirmation đã chốt.
- Mỗi nhóm tạo controls và các ratio/layout, tất cả biến thể luôn nằm cùng partition. Định nghĩa nhóm nguồn trước khi split.
- Giữ cohort cùng điều kiện 300–1024 KiB để so sánh chính; tập khác kích thước/nguồn là đánh giá chuyển miền riêng.
- Ưu tiên bổ sung ít nhất một bộ nguồn khác Commons nếu truy nguyên và điều kiện sử dụng cho phép. Nếu chưa có, ghi kết luận chỉ áp dụng nguồn hiện có.
- Với 100 nhóm, FPR mức 1% rất khó đánh giá chắc chắn. Số biến thể original/GZIP của cùng nguồn không nhân đôi số quan sát độc lập.
- Nếu không thu được quy mô dự kiến, xuất kết quả exploratory cùng bất định; không đổi mục tiêu thành “đã chứng minh FPR thấp”.

Chỉ tạo bản sao mã hóa có kiểm soát trong corpus quản lý. Giữ kiểm tra round-trip, byte ngoài vùng, nonce duy nhất, metadata ngoài classifier và loại khóa khỏi gói bàn giao như vòng một.

## 4. Thiết kế thí nghiệm theo từng lớp cải tiến

### E0 — Mốc đối chiếu trên dữ liệu vòng hai

- Replay snapshot vòng một trên corpus cũ để kiểm tra tính tương thích khi cần; đây là kiểm tra kỹ thuật, không phải test mới.
- Đánh giá bundle vòng một trên development mới, rồi chạy lại trên confirmation sau lock để có baseline cùng cohort.
- Baseline chính giữ uniform, 64 KiB, 256 KiB/tệp, margin 0 và feature definitions cũ.
- Lưu predictions của B0/B1/M1/M2; không chỉ trình bày model thuận lợi.

### E1 — Ngưỡng và aggregation, không train lại classifier

Giữ bundle/features cố định; chỉ thay cách quyết định cấp tệp:

- Threshold score của từng model; B0 là entropy, không dùng grid xác suất của RF cho B0.
- Số positive segments cần để cảnh báo: `k = 1` hoặc `k = 2`.
- Với RF, grid khởi đầu: 0.30 đến 0.95 bước 0.05 và ngưỡng 1.00. B0 dùng candidate quantiles chỉ từ score train/development, khai báo grid trước lựa chọn.
- Quy tắc mặc định: ưu tiên ứng viên có FPR validation theo từng nhóm control original và GZIP đều <= mục tiêu. Trong tập khả thi, chọn recall trung bình của hai tỷ lệ 5% và 10% cao nhất; tie theo recall tổng, FPR thấp hơn, config ID ổn định.
- Nếu không có ứng viên khả thi, báo `no_feasible_candidate`; có thể báo Pareto trade-off nhưng không nới FPR sau khi xem test.
- Cấu hình có FPR thấp nhờ không cảnh báo gì phải được hiển thị recall bằng 0, không gọi là thành công.

Điều kiện này dựa trên FPR quan sát để chọn ứng viên, chưa phải bảo đảm FPR quần thể. Báo CI và số nhóm song song.

### E2 — Huấn luyện Random Forest trên đoạn hỗn hợp

Chỉ triển khai sau E1 để không lẫn lợi ích threshold với lợi ích train.

- Giữ nguyên năm/sáu feature của M1/M2 và RF hyperparameters ban đầu; không đồng thời mở grid lớn về model.
- Sinh training segments trên nguồn train với các mức overlap 0%, (0%,25%), [25%,50%), [50%,100%) và 100%. Tạo đủ dữ liệu từng bin, không đọc nhãn test để định bin.
- Vùng ground truth chỉ dùng tạo nhãn/đánh giá. Model vẫn chỉ nhận thống kê byte, không nhận ratio, overlap, offset, path hoặc source ID.
- Candidate chính: nhãn đoạn dương khi overlap >=25%; candidate phụ >=50%. Đoạn overlap dương thấp hơn ngưỡng được loại khỏi fitting nhị phân, giữ để đánh giá; không gán chúng là âm chắc chắn.
- Đây là nhãn học thay thế, không đồng nhất nhãn file. Báo phạm vi và tỷ lệ đoạn bị loại; không gọi score là xác suất tệp mã hóa.
- Negative training phải gồm dữ liệu gốc và dữ liệu nén thực tế, tách rõ khỏi nhiệm vụ train compressed/encrypted cũ. Định danh task/model schema mới, không ghi đè M1/M2 cũ.
- Giới hạn số đoạn/tệp và trọng số để nguồn nhiều biến thể không chi phối. Chuẩn hóa tổng trọng số mỗi source group như nhau, rồi khai báo cách cân bằng lớp; chỉ tính trọng số trên train.
- Chọn một cấu hình E2 bằng validation cùng mục tiêu FPR của E1. Không so E2 threshold tối ưu với E1 threshold mặc định rồi quy cải thiện cho training.
- Tạo ablation trên cùng ngân sách segment train và source groups: A = full-encryption + compressed như nhiệm vụ cũ; B = A thêm original negatives; C = B thêm mixed positives. Giữ cách weighting/feature/hyperparameters nhất quán, công bố số mẫu từng lớp. Điều này tách tác động negative enrichment khỏi mixed training.

### E3 — Xác nhận và chuyển miền

- Khóa E0/E1/E2, ma trận so sánh và primary contrast trước khi mở confirmation.
- Primary contrast: cấu hình E2 được validation chọn so với cấu hình E1 được validation chọn, trên cùng tệp, uniform và budget.
- Nếu E2 không có ứng viên khả thi hoặc không đem lại lợi ích development, vẫn báo kết quả và có thể giữ E1 làm đầu ra chính; không bắt buộc nâng độ phức tạp.
- Kiểm tra theo tỷ lệ mã hóa, layout, source type, base transform và nguồn thu thập.
- Adaptive early stopping dùng lại sau khi xác nhận rule là đơn điệu theo số positive. Với cùng offsets và rule k-positive, fixed/adaptive phải cho cùng dự đoán; equality là bất biến cần kiểm tra, không phải bằng chứng tăng chất lượng.
- Nếu thay aggregation thành tỷ lệ phiếu hoặc trung bình score, không giữ early-stop cũ mặc định; cần chứng minh điều kiện dừng an toàn hoặc tắt stopping.

## 5. Chỉ số, mục tiêu kết luận và bất định

### Primary metrics

- Recall ở 5% và 10%; primary recall là trung bình đều của hai giá trị, với trọng số nguồn/base/layout được khóa trước.
- FPR original, FPR GZIP và FPR chung với tỷ trọng control đã khai báo. Không để negative dễ che negative khó.
- Paired delta recall E2–E1 cùng paired delta FPR; báo số nguồn độc lập và confusion counts.
- Inconclusive rate; positive inconclusive tính là miss trong recall chính. Báo metric có điều kiện trên decided cohort như phụ lục.

### Secondary metrics

- Recall theo toàn bộ ratio/layout/source; F1/precision trên prevalence thiết kế được công bố.
- PR/ROC và đường recall–FPR dùng mô tả, không chọn threshold mới từ confirmation curves.
- Minh họa precision theo prevalence giả định 1%, 5%, 10% bằng công thức Bayes từ TPR/FPR, nếu mẫu số hợp lệ. Gắn nhãn phân tích kịch bản, không phải đo ở môi trường thực; nếu FPR quan sát bằng 0, không diễn giải precision=100% như đảm bảo.
- Byte đọc, median/p95 latency, CPU/RSS với protocol đo. Không trộn tốc độ predict model với tốc độ toàn pipeline.

### Quy tắc kết luận

- Mục tiêu kỹ thuật là pipeline đúng, audit đạt, báo cáo có thể truy nguyên; không yêu cầu số đẹp để nghiệm thu code.
- Chỉ gọi là cải thiện chất lượng được xác nhận nếu primary paired recall delta có CI95% hoàn toàn trên 0, đồng thời kết quả FPR confirmation thỏa mục tiêu quan sát và không có trade-off FPR chưa công bố.
- Phải báo paired FPR delta CI và upper uncertainty của FPR. Nếu CI quá rộng để hỗ trợ tuyên bố kiểm soát FPR, dùng kết luận “kết quả quan sát hứa hẹn, chưa đủ bằng chứng về FPR quần thể”.
- Ngưỡng cải thiện thực tiễn dự kiến: +5 điểm phần trăm recall tại 5–10% mã hóa. Đây là mốc đánh giá hiệu quả, không dùng để lựa dữ liệu/test.
- Bootstrap paired theo source group, giữ nguyên mọi biến thể của nhóm; 2000 replicates có seed, báo số replicates hợp lệ.
- Với 0 false positives, không dùng CI bootstrap suy biến [0,0] để chứng minh FPR bằng 0. Báo thêm xác suất “nhóm có ít nhất một false alert” và khoảng nhị thức của chỉ số nhóm nếu giả định độc lập nhóm phù hợp; không gọi đó là CI của file FPR.
- Các subgroup/seed/model phụ là exploratory; không chọn kết quả có ý nghĩa nhất trong nhiều bảng rồi coi là primary.

## 6. Phân tích lỗi cần hoàn thành trước train lại

R02 phải xuất danh sách và thống kê:

1. False positives theo original/GZIP và định dạng; điểm entropy/chi-square/feature distributions giữa TP/FP/TN/FN trên development.
2. False negatives do không có mẫu giao vùng mã hóa và do mẫu có giao vùng nhưng không cảnh báo.
3. Recall theo các bin overlap; một đoạn chạm vài byte mã hóa không có nghĩa classifier có đủ bằng chứng.
4. Ảnh hưởng của k-positive khi tệp chỉ có 1 đoạn hợp lệ hoặc mã hóa tập trung trong 1 vùng.
5. Mỗi ví dụ phải có source group, variant ID, trace và lý do; kiểm tra byte thật khi cần, không chỉ diễn giải bảng summary.

Việc đã thấy test vòng một được ghi là phân tích hậu nghiệm để hình thành giả thuyết. Không dùng nó làm bằng chứng xác nhận giả thuyết mới.

## 7. Ma trận và tài nguyên

### Bắt buộc

- Size 64 KiB, budget 256 KiB, cùng cohort và uniform positions giữa các model/rule.
- Ratios 0/5/10/25/50/100%, head/middle/scattered theo semantics vòng một; không nhân control 0/100 theo layout.
- Original/GZIP controls; AES-GCM mô phỏng, giữ nguồn nguyên vẹn.
- E0 cả bốn model; E1 threshold/rule search; E2 M1/M2 và ablations hữu hạn.
- Seed chính 42; seed phụ 123/2026 để đo nhạy cảm huấn luyện trên cùng partition đã khóa.

### Tùy chọn sau khi hoàn thành bắt buộc

- Size 128/256 KiB hoặc budget khác; cần model matching size và cohort chung đủ điều kiện.
- Calibration xác suất với partition calibration riêng hoặc group cross-validation chỉ trong development. Không cần calibration chỉ để tìm operating threshold.
- Negative enrichment vòng sau, định dạng mới, thuật toán mã hóa khác hoặc sampling vị trí thông minh; mỗi thay đổi cần protocol riêng.

Không nhân toàn bộ size × budget × model × threshold × sampler thành benchmark đọc byte. Có thể tính score development một lần cho fixed uniform rồi chọn threshold từ score cache; ghi rõ đây là selection, không phải đo inference latency. Benchmark ứng viên đã khóa phải đọc byte thật, tính cả stopping.

Vòng một ghi full span khoảng 120 phút, không phải dự báo vòng hai. R04/R05 pilot phải đo fit/score/search, dung lượng corpus, group count và dự báo từng stage. Chỉ mở rộng sau khi biết chi phí; không hứa hoàn thành trong một số giờ/ngày cố định.

## 8. Tích hợp với code hiện có

| File/module hiện có | Việc vòng hai cần làm |
| --- | --- |
| `source_import.py`, collector scripts | Phân vùng nguồn mới; đối chiếu tất cả nguồn vòng một; lưu provenance và near-duplicate audit |
| `partial_corpus.py` | Giữ biến đổi có kiểm soát; thêm training-segment truth/overlap export riêng |
| `file_inference.py` | Hỗ trợ threshold/rule override có version và lock; không mutate bundle cũ |
| `partial_cli.py` | Nhánh/schema v2 rõ ràng hoặc CLI riêng; giữ replay v1 hoạt động |
| `partial_evaluation.py` | FPR-constrained selection, metric weighted đã khai báo, paired comparisons nhiều model |
| `partial_reporting.py` | Tách exploratory/development/confirmation, primary/secondary |
| `tests/` | Regression v1, source isolation, threshold selection, weighting, no-test-access và mixed-label invariants |

File mới dự kiến:

- `docs/quality_v2_protocol.md`: quyết định cuối trước test, gồm metric weighting, grid, target, primary contrast và exclusions.
- `configs/quality_v2_smoke.json`, `quality_v2_pilot.json`, `quality_v2_confirm.json`: schema version riêng.
- `src/dt083/quality_selection.py`: lựa chọn theo FPR, không đọc confirmation truth.
- `src/dt083/mixed_training.py`: tạo training segments, weighting và bundles có task/schema mới.
- `scripts/run_quality.py`: entry point mới nếu tách CLI dễ bảo toàn v1 hơn.
- `docs/quality_v2_final_report.md`: kết luận và giới hạn từ kết quả thật.

Agent được đổi cách tổ chức module khi có lý do, nhưng phải cập nhật plan và lệnh sử dụng. Không đổi feature semantics của v1 trong khi nghiên cứu quyết định/training.

Artifact tối thiểu trong `runs/quality-v2-<name>/results/`:

```text
baseline_reference.json
source_partition_audit.json
development_error_analysis.csv
candidate_grid.json
validation_candidates.csv
selected_candidates.json
training_label_counts.csv
training_group_weights.csv
locked_protocol.json
confirmation_predictions.csv
confirmation_metrics.csv
paired_group_ci.csv
prevalence_scenarios.csv
benchmark_protocol.json
verification.json
RESULTS.md
progress.json
```

Trước confirmation, lock code/config/model/feature schema, nguồn/split, candidate IDs, threshold/rule, metric weighting và environment. Lệnh confirmation phải từ chối thiếu/mismatch lock. Resume không ghi đè predictions bằng cấu hình mới.

## 9. Kiểm thử và nghiệm thu

- Tests vòng một còn đạt; ghi số test thực tế, không chép lại “86 passed” nếu chưa chạy.
- Không cùng source/work/group/hash giữa development và confirmation; kiểm tra cả dữ liệu vòng một.
- Overlap và nhãn mixed đúng ở 0%, 25%, 50%, 100%, biên đoạn và vùng rải rác; metadata truth không lọt vào feature.
- Trọng số nhóm tổng đúng, không có nguồn tăng trọng số chỉ vì nhiều segments; fitting chỉ dùng train.
- Threshold search trả đúng candidate theo FPR/recall/tie rule; có test không có ứng viên khả thi, thiếu lớp và score cực trị.
- B0 entropy dùng miền riêng; RF score chưa calibration không hiển thị thành xác suất mã hóa.
- Test aggregation k=2 với tệp chỉ một đoạn; inconclusive/miss không biến mất khỏi mẫu số.
- Fixed/adaptive cùng rule đơn điệu cho cùng dự đoán; early stop không đọc thêm; byte budget tính đủ.
- Confirmation data không bị loader selection đọc; tham số không đổi sau khi mở test.
- CI giữ nguyên cụm nguồn và xử lý zero events; confusion counts được recompute từ predictions.
- Smoke và replay trên môi trường thứ hai; khóa/private/byte bên thứ ba không vào gói công bố.

## 10. Bảng nhiệm vụ cho agent

| ID | Công việc | Phụ thuộc | Đầu ra và điều kiện DONE | Trạng thái |
| --- | --- | --- | --- | --- |
| R01 | Bảo toàn vòng một, viết protocol v2 | Không | baseline_reference.json kiểm read-only toàn run v1/ZIP; docs/quality_v2_protocol.md khóa primary metric/targets/grid/weighting | DONE |
| R02 | Phân tích FP/FN và overlap từ dữ liệu cũ | R01 | quality-v2-development-audit-01: 8400 uniform file observations, 3443 unique segments re-read/hash; feature/overlap/error examples/k1-k2/one-segment tables | DONE |
| R03 | Thu thập, phân nhóm và khóa partition nguồn mới | R01 | Tải220/220; loại1 MPO metadata JPEG trước split; quality-v2-confirm-02/source_partition_audit:219 new groups,109 validation/110 confirmation; audit đối chiếu toàn150 v1; source exclusions có hash/lý do | DONE |
| R04 | E0/E1: baseline và FPR-constrained selection | R02 | quality-v2-confirm-02: chọn lại trên109 validation groups; candidate_grid/validation_candidates/selected_candidates; 1962 ứng viên toàn grid, không dùng confirmation để chọn | DONE |
| R05 | E2: mixed training và ablations | R04 | 36 bundles,75 train groups,16800 bank views,1200 fit segments/bundle (600/600), weights/caps/labels/provenance/fit costs và pilot/resource estimates đã lưu | DONE |
| R06 | Khóa protocol và ứng viên xác nhận | R03–R05 | locked_protocol/lock_commit lúc08:54:27 trước confirmation_opened08:54:39; code/config/source/model/weight/env hashes và16 rules/primary contrast đã khóa | DONE |
| R07 | Confirmation, paired CI và benchmark | R06 | 49280 predictions (16 rules×3080 files),110 groups; paired CI2000, FPR/group binomial intervals,24640 benchmark jobs; fixed/adaptive equality và receipt/resume đạt | DONE |
| R08 | Viết kết luận, giới hạn, báo cáo mới | R07 | docs/quality_v2_final_report.md và confirmation report; kết quả âm/trade-off, mọi target/ablation/sensitivity nằm trong CSV; không tune sau test | DONE |
| R09 | Kiểm tra tái lập và bàn giao v2 | R08 | 102 tests đạt cả hai venv; validation replay585984 scores/96 decisions; audit cuối6132 file/16800 train-segment round-trips, weights/CI/trace/budget/benchmark đạt; fresh smoke/replay và ZIP v2 có verification, v1 nguyên vẹn | DONE |

R03 thu thập có thể tiến hành song song về mặt công việc với R02/R04 nhưng không bắt buộc nhiều agent. Các công việc development chưa có validation mới phải đánh dấu exploratory trên dữ liệu cũ; kết quả chọn cuối phải chạy lại theo partition v2.

### Điều kiện dừng một hướng

- E1 không có candidate khả thi: báo giới hạn và đường trade-off, không hạ yêu cầu sau khi xem confirmation.
- E2 không tốt hơn E1 trên development: giữ E1 làm ứng viên chính nếu phù hợp; ghi E2 là kết quả âm, không thêm mô hình vô hạn để tìm số tốt.
- Không đủ nguồn xác nhận: hoàn thành code/smoke/exploratory report, đánh dấu R06/R07 chưa đạt và ghi cụ thể dữ liệu cần bổ sung.
- Đã mở confirmation rồi muốn sửa phương pháp: lập vòng nghiên cứu mới với holdout mới; không gọi phép chạy lại trên test cũ là xác nhận độc lập.

## 11. Bàn giao và nhật ký

Nghiệm thu vòng hai yêu cầu: protocol rõ, dữ liệu truy nguyên, E0/E1/E2 hoặc lý do dừng có bằng chứng, confirmation độc lập nếu tuyên bố xác nhận, chi phí đo thật, tests/replay, báo cáo và gói bàn giao mới.

Kết quả âm vẫn có giá trị nghiên cứu nếu thiết kế và đo lường đúng. Báo cáo phải trả lời “điều chỉnh nào có tác dụng, tác dụng bao nhiêu, đánh đổi gì, trên dữ liệu nào”, không chỉ liệt kê số tests hoặc số predictions.

Sau mỗi phiên, bổ sung nhật ký:

```text
Ngày giờ và nhiệm vụ:
Trạng thái trước -> sau:
Code/config đã thay đổi:
Nguồn/partition đã sử dụng:
Đã mở confirmation test chưa:
Lệnh kiểm tra và kết quả:
Run ID / artifact bằng chứng:
Quyết định, sai khác so với kế hoạch:
Việc chưa xong và bước tiếp theo:
```

Nhật ký khởi tạo 2026-11-30: đã lập kế hoạch vòng hai dựa trên báo cáo và code hiện có. Chưa sửa thuật toán, train hoặc chạy thí nghiệm v2. Hành động tiếp theo: R01, rồi R02 để xác định các nhóm báo nhầm và bỏ sót trước khi thay model.

### Phiên triển khai 2026-11-30, bắt đầu 18:49 (+07:00)

- R01/R02 TODO→DONE có artifact; R03/R04/R05/R09→DOING; R06/R07/R08 chưa nghiệm thu. **Confirmation chưa mở.** Bảng tiến độ không lấy fixture hoặc code đã viết thay cho kết quả xác nhận thực.
- Bảo toàn: không sửa các module top-level dt083 v1, không sửa source snapshot/run/model/lock hoặc results/DT083_submission.zip đã nghiệm thu. Subpackage mới src/dt083/quality_v2 giữ v1 code_hash glob không đổi. baseline_reference.json lưu read-only hashes toàn partial-real-full-01 và ZIP; v1 full --resume exit0, replay v2 xác nhận mọi hash v1 không đổi. SHA256 ZIP v1 vẫn 5256fc1dbffbc8c21f437f1b30e979ad6b7c0c605cc9de7e77d48bb09ba9c919.
- Protocol v2: docs/quality_v2_protocol.md và usage.md đăng ký target5/10%, k1/2, B0 entropy quantiles chỉ từ train, RF grid0.30..1.00, equal group/source/base/layout primary recall5/10, primary seed42. Model v1 frozen seed42; confirmatory E2 dùng cùng75 train source IDs trước exclusions. Seeds123/2026 chỉ E2 RNG, cùng partition; không dùng bundle v1 đã train khác nguồn để giả vờ cùng development.
- R02: scripts/quality_v2_reference.py tạo 8400 uniform file observations, kiểm byte/hash3443 unique segments, feature distributions TP/FP/TN/FN/original/GZIP/source, overlap bins, ví dụ trace và k1/k2/one-segment. Có source/variant/hash/offset/score/truth để truy nguyên, nêu rõ mixed_or_classifier_miss không phải nguyên nhân ML đã chứng minh.
- R03: scripts/collect_quality_sources.py chạy nền, plan220 file mới (44 JPEG/PNG/PDF/OGG/WebM), loại source/work/server hash của toàn150 v1 trước fetch. Đã tải21/220 tại19:18, HTTP429/Retry-After600s; **tiến trình vẫn hoạt động**, không dừng downloader khi kết thúc phiên. Trạng thái live ở quality-v2-acquisition-01/status.json và collector.log; số files dự kiến không được gọi là số nhóm độc lập.
- Source gate: grouping v1+new trước partition qua source_import (exact/work/group/dHash/chunk), loại new group dính v1; cần >=200 eligible groups và >=100 validation/confirmation, fixed salted group partition. Source loader/training/selection từ chối confirmation trước verified lock. Source thứ hai ngoài Commons chưa thu thập, kết luận chuyển miền chưa được hỗ trợ.
- E1 trước E2: pipeline prepare→derive_validation→baseline_select→train→select→report. E1 grid khả thi yêu cầu cả original/GZIP FPR<=target, không feasible trả status riêng, no-alert giữ recall0. E2 bank có overlap0/.125/.25/.375/.5/.75/1, cutoff.25/.5; overlap dưới cutoff bị loại fitting; A/B/C cùng cap16/group, matched groups, class/group weights, class_weight=None. Exclusions/IDs/counts/weights/effective params/provenance được xuất.
- Smoke03 và pilot01 đã đủ6 stages; chỉ exploratory từ nguồn đã xem. Smoke03 replay .venv-repro:8960 score rows/32 selected decisions, tolerance1e-12; old reference hashes unchanged. Smoke mới từ .venv-repro quality-v2-smoke-fresh-01 đủ stages và replay tương tự đạt.
- Pilot01:30 train groups/15 validation groups, RF100, 6720 bank segments,12 bundles, total fit2.45s; bank36.74s/E1 score6.78s/E1 search12.32s/E2 score0.14s/search22.50s. Resource summary và forecast từng component (không phải completion-time promise) tại results/resource_summary.json, fit_timings.csv, confirmatory_resource_estimate.json. Space allowance~21.56GB, free~79GB lúc kiểm tra, chưa thay số đo confirmation bằng estimate.
- Kết quả pilot: target5 E1 primary recall0.02778 và E2 0.05556, cả hai 0/15 false alerts mỗi control; target10 E1 0.23889/E2 0.13333, đều1/15 false alerts mỗi control. Không bỏ kết quả E2 thua hoặc coi0FP là population FPR0: group-any-alert exact interval upper~21.8% với15groups. Không chọn final candidate trên pilot cũ; phải chạy lại validation mới.
- Tests: 101 passed trong .venv (89.15s) và .venv-repro (87.93s), exit0; results/tests-quality-v2-development*.xml. Gồm regressions v1, threshold selection/missing/zero events, weighting/labels/caps, isolation toàn150 v1/alias hash và partition100/100 bằng fixture, no-test loader, lock/input/rule tampering và confirmation fixture→metrics/CI/benchmark/resume. Fixture tổng hợp không được đưa vào số liệu nghiên cứu.
- Scripts supervisor continue_quality_study.py đã chạy nền: đo pilot, chờ collector PID hiện có, retry bảo thủ nếu HTTP hết lượt, rồi development mới→source gates→lock→confirm→replay/resume→report/package nếu mọi điều kiện đạt. Source thiếu/code mismatch/stage lỗi thì dừng rõ; không ghi đè test hoặc tự hạ target. Logs supervisor.log/supervisor.err.log cùng run acquisition. Không khởi chạy nhiều collectors/supervisors.
- Code guard R06/R07 đã có nhưng chưa nghiệm thu: lock source/model/code/config/metric/weight/grid/env, confirmation receipt, read-byte benchmark fixed/adaptive monotone equality, paired group bootstrap2000, exact group binomial CI khi0FP, ROC/PR descriptive, prevalence scenarios, conditional metrics và error cases. Không đổi rule sau test, chưa có primary confirmation CI thực.
- Thêm docs/quality_v2_development_report.md ghi hypotheses/pilot trade-offs; write_quality_report.py chỉ xuất final report sau confirmation_commit. package_quality.py tạo ZIP v2 riêng, kiểm CRC/entry hashes/model provenance/loại key/raw bytes và old ZIP unchanged. Đây là gói development, chưa đồng nghĩa R09 cuối DONE.
- Lỗi triển khai đã sửa: validation wrapper thiếu results directory (smoke01), fit API chưa tự tạo results khi unit fixture gọi trực tiếp. Smoke02 là development revision đang sửa, không dùng để nghiệm thu; revision ổn định smoke03/fresh01 có replay/resume. Không sửa lock để ép tái dùng run khác revision.
- Bước tiếp: giám sát collector/supervisor; chỉ sau acquisition đủ và near-duplicate gate đạt mới dùng validation mới và khóa confirmation. Sau confirmation thực, rà soát paired recall/FPR uncertainty và trade-offs, report/package verification, cập nhật R03–R09 theo artifact; không đánh dấu hoàn tất chỉ vì tiến trình đã được khởi động.

### Tiếp tục 2026-12-01, từ08:41 (+07:00)

- Kiểm tra trạng thái: download220/220 đã hoàn tất ngày2026-11-30 lúc23:12; supervisor sau đó dừng ở prepare do source_import strict-format check. Run quality-v2-confirm-01 chỉ có prepare DOING, **chưa mở confirmation**, không có kết quả model mới. Mốc ước lượng đêm trước không đạt do lỗi import này.
- Chẩn đoán toàn220 nguồn mới bằng Pillow: commons_81993632 có actual_format=MPO, metadata source_type=jpeg. SHA256 fff8a998fe928a3b59a944565bb3a94d3108afae01f3b4f38d85cd9cf0a7c33b; acquisition bytes/hash vẫn đúng. Không retag/convert âm thầm hoặc thay tiêu chí bằng kết quả test.
- Sửa riêng quality_v2/data.py: preflight content-format/verify/signature trên nguồn mới, ghi exclusions gồm ID/type/format/hash trước partition. Importer/module v1/old ZIP giữ nguyên. Thêm regression test ảnh có format khác khai báo. Tests liên quan9 passed; full regression đang ghi results/tests-quality-v2-import-fix*.xml.
- Tạo run mới quality-v2-confirm-02, giữ nguyên run01 lỗi để audit; scripts/continue_quality_after_import.py chạy nền pipeline→resource→lock→confirm→replay/resume→report/package theo gates. Logs mới: quality-v2-acquisition-01/supervisor-20261201.log và .err.log. Không có collector tải lại hoặc sửa corpus gốc.
- R03 DOING→DONE sau prepare thực: source_partition_audit.json xác minh train75 nhóm v1/unused75, new validation109 và confirmation110 nhóm;1 content-format exclusion, không giao source/group/hash các partitions. Tổng219 nhóm mới vượt mốc>=200; nguồn thứ hai ngoài Commons vẫn chưa có.
- Chưa mở confirmation tại phiên kiểm tra nguồn này. R04/R05 đang được chạy lại trên validation mới; chỉ lock khi stages/code/config/inputs khớp. Không đánh dấu R06–R09 DONE khi mới khởi động pipeline.

### Kết quả chạy tiếp ngày2026-12-01, kiểm tra lúc09:40 (+07:00)

- Development thực trên109 validation groups hoàn tất08:54:09, 36 E2 models/75 train groups. Lock08:54:27, confirmation mở08:54:39, hoàn tất confirmation/benchmark09:23:09, report/package tự động khoảng09:25. Không chỉnh model/rule/partition sau mở confirmation.
- R04–R08→DONE bằng artifact thực, không dùng fixture thay confirmation. E0 đủ4 models, E1 và E2 target5/10, A/B/C và sensitivity trên cùng partition. 1962 candidate rows, 16 locked rules;49280 file predictions,24640 benchmark jobs. Validation replay thực585984 score rows/96 selected decisions khớp1e-12; confirmation resume chỉ kiểm receipt, không chấm test lại.
- Kết quả primary: E1 low-ratio recall0.08333, E2 0.05152; delta -0.03182, paired group CI95%[-0.05530;-0.01061],2000 replicates/110groups. Không đạt tiêu chí cải thiện, không đạt mốc thực tiễn+5pp. E1 FPR original3/110/GZIP7/110, E2 2/110 và5/110. E1 observed GZIP FPR6.36% không đạt target5; E2 observed4.55% nhưng upper uncertainty còn rộng (~10.29% group-any-alert). Không tuyên bố population FPR<=5% hay mixed training tốt hơn.
- Tests sau sửa import:102 passed trong .venv (79.82s) và .venv-repro (94.45s), results/tests-quality-v2-import-fix*.xml. Core source/model code giữ nguyên sau lock; audit/bàn giao bổ sung dưới scripts/audit_v2.py và finish_v2_handoff.py chỉ đọc kết quả, không chọn lại threshold.
- R09 đang kiểm tra cuối: read-only lock/receipt/v1 source hashes, crypto toàn corpus và bank, weights/caps/labels, recompute metrics/CI/budgets/trace/benchmark, fresh smoke ở môi trường thứ hai và ZIP kiểm lại sau thêm handoff. Tình trạng verification.json/replay_verification.json cũ là development/validation-only; final audit riêng ghi trạng thái confirmation đã hoàn thành, không sửa artifacts cũ để khớp.

### Nghiệm thu cuối 2026-12-01, từ09:47 (+07:00)

- R09 DOING→DONE. scripts/audit_v2.py đọc-only xác minh lock/confirmation receipt, v1 all reference hashes,369 source hashes, isolation109 validation/110 confirmation,6132 whole-file round-trips,16800 training-segment round-trips, nonce unique theo key, labels/caps/weights đúng;49280 predictions/195552 traces/24640 benchmark jobs; metrics và paired CI recompute khớp, fixed/adaptive cùng decisions, budget/cohort/hash audit đạt. Artifact: quality-v2-confirm-02/results/final_audit/verification.json, audited_at09:47:45.
- Fresh smoke sau import fix bằng .venv-repro: quality-v2-smoke-import-fix-01 đủ6 stages; replay/resume dùng đúng code revision. Confirmation resume môi trường thứ hai chỉ kiểm hashes/receipt; không mở test lại và không chọn threshold mới. Tests102 passed ở cả hai venv đã có JUnit.
- scripts/finish_v2_handoff.py tạo docs/quality_v2_handoff.md và final_audit/REVIEWED_RESULTS.md, bảng toàn16 locked rules bao gồm secondary/sensitivity, paired recall/FPR CI, FPR upper uncertainty, prevalence scenarios, benchmark median/p95/byte thật và giới hạn. Bổ sung link từ báo cáo chính; không sửa locked results hoặc receipt để đổi kết luận.
- Kết luận: nghiên cứu và mã đã nghiệm thu với kết quả âm. E2 giảm recall5/10 soE1; FPR point estimates thấp hơn nhưng CI delta chứa0. E1 GZIP6.36% vượt observed target5; E2 GZIP4.55% đạt point target nhưng upper group-any-alert CI~10.29%, không chứng minh population FPR<=5%. Nguồn vẫn chỉ Commons; không có bằng chứng chuyển miền sang collection khác.
- ZIP v2 riêng được tạo/kiểm lại sau thêm audit/handoff; verification ở results/quality-v2-confirm-02_package_verification.json, archive DT083_quality_v2_quality-v2-confirm-02.zip. Old results/DT083_submission.zip giữ nguyên SHA256 đã nghiệm thu. Mọi future tuning sau confirmation phải dùng protocol và holdout mới; không còn công việc bắt buộc chưa làm trong phạm vi R01–R09 đã khai báo.
