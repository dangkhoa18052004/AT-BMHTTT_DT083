# Báo cáo cuối: phát hiện mã hóa một phần và chiến lược lấy mẫu

Ngày nghiệm thu: 2026-11-30, Asia/Saigon. Run chính: `partial-real-full-01`. Phạm vi nghiệm thu: 64 KiB/đoạn, budget 256 KiB/tệp, ba seed 42/123/2026. Các size 128/256 KiB và budget bổ sung được hoãn trước test, theo ưu tiên kiểm soát quy mô; chưa có kết quả để kết luận cho các chiều đó.

## Câu hỏi và dữ liệu

RQ1: model phân loại đoạn suy giảm thế nào khi chỉ một phần tệp bị mã hóa? RQ2: sampler thay đổi recall/FPR thế nào với cùng giới hạn byte? RQ3: stopping thích ứng có giảm chi phí mà giữ quyết định không?

Đã tải/kiểm chứng 150 tệp Commons, 98,758,674 byte, gồm 30 JPEG/PNG/PDF/audio OGG/video WebM mỗi loại. Metadata có URL mô tả, tác giả, license và ngày truy cập; checksum máy chủ SHA1 và SHA256 cục bộ. Đây là convenience sample theo kết quả tìm kiếm, MIME, license và kích thước 300–1024 KiB, không phải mẫu ngẫu nhiên đại diện. Không phân phối byte bên thứ ba trong submission.

Pilot riêng 25 nguồn/25 nhóm; full 125 nguồn/125 nhóm, mỗi định dạng 25 nguồn. Group được xây trước split bằng declared group/work ID, SHA256, image dHash và chunk 64 KiB; heuristic không chứng minh độc lập ngữ nghĩa tuyệt đối. Pilot/full không giao source/group/work/hash. Mỗi seed full có 75 train/25 validation/25 test groups; hợp test của ba seed có 65 nguồn duy nhất, không được coi ba seed là ba dataset độc lập.

Original và GZIP tạo hai base. Ratios 0/5/10/25/50/100%; head/middle/scattered chỉ cho ratio trung gian, control 0 và full 100% không nhân layout. Full có 3.500 biến thể và 6.250 nonce khác nhau; AES-256-GCM thay đúng `floor(ratio*size)` byte, tag/nonce/AAD/khóa ngoài classifier. Round-trip toàn tệp và byte ngoài vùng khớp nguồn. Trạng thái mã hóa tự nhiên có thể unknown: nhãn chỉ nói có biến đổi mã hóa mô phỏng.

## Phương pháp và khóa trước test

Baseline mới được train trên compressed/encrypted segments của split mới, giữ nhiệm vụ huấn luyện cũ. B0 dùng entropy; B1 RF entropy; M1 năm thống kê; M2 thêm recompression. RF 100 cây, max depth 10, n_jobs=1. Segment threshold chọn validation; aggregation grid 1/2 positive chọn bằng uniform file validation F1 với tie rule đã khai báo. Cả 12 model/seed bundles chọn rule một positive, dùng chung cho mọi sampler. Không dùng test chọn model/rule/vị trí.

Head/uniform/random/adaptive cùng margin 0 và budget 256 KiB; head không đồng nhất với legacy start. Legacy start/interior tối đa hai đoạn và legacy interior margin 4096, chỉ đối chiếu hành vi lịch sử. Uniform và adaptive có cùng thứ tự offset tại budget này; adaptive đọc ít nhất hai đoạn rồi dừng nếu positive, không dừng sớm âm tính. Không feature cache/quét toàn tệp miễn phí. Mọi read phục vụ quyết định được tính. Model chỉ nhận feature allowlist, không ID/path/ratio/layout/overlap/nhãn.

Lock chứa hashes config/code/environment/corpus/splits/models/rules; audit 484.562 observed segment rows không có hash giao split. Toàn bộ 50.400 predictions dùng cùng cohort trong mỗi seed/size/budget; mỗi model/sampler/seed có 700 file, 650 positive và 50 negative. Prevalence thiết kế 92,86%, vì thế precision cao không tương đương triển khai thực. Không có inconclusive trong full; subset GZIP ở seed 2026 có 14 file chỉ đủ một đoạn, được báo riêng.

## Kết quả chính

Các số ± là sample SD qua ba seed, **không phải CI**. Fixed reference là uniform; adaptive có cùng recall/FPR/F1 do mọi prediction trùng nhau.

| model | recall | FPR | F1 | uniform_KiB | adaptive_KiB | byte_saved_pct |
| --- | --- | --- | --- | --- | --- | --- |
| B0 | 0.5887 ± 0.0387 | 0.2133 ± 0.0643 | 0.7330 ± 0.0288 | 254.72 | 188.10 | 26.15 |
| B1 | 0.5790 ± 0.0133 | 0.2333 ± 0.0416 | 0.7251 ± 0.0093 | 254.72 | 190.20 | 25.33 |
| M1 | 0.5021 ± 0.0341 | 0.1267 ± 0.0462 | 0.6637 ± 0.0284 | 254.72 | 198.86 | 21.93 |
| M2 | 0.5174 ± 0.0280 | 0.1467 ± 0.0416 | 0.6766 ± 0.0230 | 254.72 | 196.69 | 22.78 |

Precision trung bình uniform từ 0.9700 đến 0.9812 ở prevalence rất cao nói trên; xem `file_metrics.csv` để đọc TP/FP/FN/TN, n_positive/n_negative. Primary recall tính positive inconclusive là miss; eligible/decided cohorts được báo thêm, không thay mẫu số.

## RQ1: tỷ lệ mã hóa và lỗi

| model_id | 5% | 10% | 25% | 50% | 100% |
| --- | --- | --- | --- | --- | --- |
| B0 | 0.2667 | 0.4289 | 0.6289 | 0.8933 | 1.0000 |
| B1 | 0.2644 | 0.4244 | 0.6044 | 0.8822 | 1.0000 |
| M1 | 0.1667 | 0.3089 | 0.5178 | 0.8489 | 1.0000 |
| M2 | 0.1911 | 0.3178 | 0.5378 | 0.8622 | 1.0000 |

Recall full encryption đạt 1 trên cohort đã chọn nhưng giảm rõ ở tỷ lệ thấp. Lỗi âm tính gồm không chạm vùng mã hóa và classifier không nhận ra đoạn đã chạm. File được chạm chỉ vài byte mã hóa vẫn có thể không đủ bằng chứng; diagnostic `classifier_miss` không chứng minh lỗi riêng thuật toán học máy. Các trường hợp cụ thể có variant IDs trong `error_examples.csv`; `error_breakdown.csv` là observations qua seeds, không phải số nguồn độc lập. Recall theo layout/source type/base có đầy đủ ở `subgroup_metrics.csv`.

FPR đối chứng tách riêng, mean qua ba seed:

| model_id | cohort | mean | std |
| --- | --- | --- | --- |
| B0 | negative_gzip | 0.3067 | 0.0833 |
| B0 | negative_original | 0.1200 | 0.0800 |
| B1 | negative_gzip | 0.3467 | 0.0924 |
| B1 | negative_original | 0.1200 | 0.0693 |
| M1 | negative_gzip | 0.1733 | 0.0611 |
| M1 | negative_original | 0.0800 | 0.0400 |
| M2 | negative_gzip | 0.2000 | 0.0400 |
| M2 | negative_original | 0.0933 | 0.0462 |

GZIP làm khó hơn original. FPR tổng quan sát 12,67–23,33% và recall 50,21–58,87% cho uniform; đây chưa phải chất lượng phù hợp kết luận phát hiện ransomware thực. Không tuyên bố vượt bài báo vì corpus/feature/protocol khác.

## RQ2/RQ3: vị trí và stopping

Head/random/uniform cùng giới hạn byte, nhưng byte thực đọc có thể thấp hơn vì size và stopping. Head có mean recall nhỉnh hơn uniform trong cohort này; FPR cũng thay đổi. Báo toàn bộ sampler/seed trong `all_policy_means.csv` và `file_metrics.csv`, không chọn lại policy sau test. Legacy có giới hạn hai đoạn/miền khác nên không dùng chênh lệch đó làm bằng chứng nhân quả cho stopping.

Ablation tắt stopping chính là uniform đi hết cùng chuỗi vị trí. Cả 12 tổ hợp model/seed có **0 prediction disagreements**, recall delta=0. Adaptive giảm byte trung bình 21,93–26,15% tùy model. Đây là thích ứng số mẫu, không phải vị trí thông minh, không tăng khả năng phát hiện.

Group bootstrap paired 1000 replicates/seed, 25 groups mỗi test seed. Recall-delta CI [0,0] vì prediction giống nhau theo thiết kế; không chứng minh tương đương mọi phân bố ngoài mẫu. CI byte saved riêng từng seed nằm trong `paired_group_ci.csv`; không pool observations trùng nguồn qua seeds thành IID. Ví dụ M1 seed 42: 53.645,90 byte saved/tệp, CI95% [45.407,09; 63.853,13].

## Benchmark và tài nguyên

Đọc byte thật, feature theo yêu cầu, shuffle jobs có sampling seed qua hai repeat; 100.800 file inference benchmark. Hai warm-up files, 1 I/O thread, 1 feature thread, RF n_jobs=1; OS cache uncontrolled/thường warm. Model load/checksum nằm ngoài inference; open/stat/offsets/read/features/predict/stopping ở trong. Cột dưới là **mean của median/p95 từng seed**, không phải pooled quantile và không phải CI:

| model_id | sampler | end_to_end_median_ms | end_to_end_p95_ms | classifier_prediction_median_ms |
| --- | --- | --- | --- | --- |
| B0 | adaptive | 1.557 | 2.263 | 0.002 |
| B0 | uniform | 2.064 | 2.378 | 0.003 |
| B1 | adaptive | 9.701 | 13.921 | 7.960 |
| B1 | uniform | 13.409 | 14.219 | 11.035 |
| M1 | adaptive | 14.567 | 16.533 | 10.138 |
| M1 | uniform | 15.965 | 16.823 | 11.163 |
| M2 | adaptive | 18.731 | 21.912 | 10.151 |
| M2 | uniform | 20.742 | 22.164 | 11.146 |

Máy i7-13650HX/Windows 11/Python 3.12.7; CPU benchmark 1047,67s, RSS trước/sau 324.313.088/327.544.832 byte, không phải peak. Không kiểm soát/ghi lịch sử tải nền hoặc game, nên không biết ảnh hưởng mức tranh chấp tài nguyên theo thời gian. Median/p95 không phải cam kết latency triển khai.

Full span prepare→report 7205.99s (~120,10 phút), gồm copy workspace/hash/commit; stage select riêng 4659,77s. Dữ liệu derived 2,246,801,872 byte; steady run khoảng 2,81GB trước thêm review/snapshot. Dự báo pilot 5770,84s compute upper-bound-scaled đã không dự báo chính xác full span; công bố cả estimate và số đo, không thay estimate thành số thực.

## Nghiệm thu và tái lập

`final_review/verification.json` độc lập kiểm tra source/variant/model/protocol/output hashes, giải mã từng vùng, byte ngoài vùng, nonce, recompute metrics/CI, cohort/budget/trace counts, benchmark decision consistency. Bản snapshot source code ở `final_review/source_snapshot` và SHA manifest giữ revision chạy để replay sau khi repository thay đổi.

Tests cuối: 86 passed ở cả `.venv` và `.venv-repro`, JUnit `results/tests-final.xml`/`tests-final-fresh.xml`. Pilot replay bằng môi trường thứ hai: 3.360 predictions/10.721 reads trùng semantic outputs và scores tolerance 1e-12. Smoke mới từ môi trường thứ hai: `partial-handoff-fresh-20261130`; đọc progress/replay artifact của run đó. Resume full đã đạt; không overwrite test predictions.

Các lệnh tái lập và kiểm tra gói ở `docs/partial_handoff.md`. Submission giữ code/config/report/model nội bộ và metadata nguồn, bỏ khóa/private/recovery và byte bên thứ ba. Replay đúng corpus cần giữ dữ liệu cục bộ hoặc tải lại đúng URL/hash; corpus rebuild dùng AES key/nonce mới sẽ có checksum/score khác, chỉ split/vùng/cấu hình tái lập theo seed. Nếu nguồn ngoài không còn byte đúng hash thì không được gọi rebuild đó là replay.

## Hạn chế và kết luận trong phạm vi đã đo

Mẫu tiện lợi một nguồn Commons, giới hạn size/license và chỉ 125 work IDs cho full; định nhóm gần trùng là heuristic. Các phép mã hóa mô phỏng không đại diện hành vi ransomware, không có process/watcher/driver. Prevalence nhân tạo, threshold tối ưu F1 thay vì mục tiêu deployment FPR; chưa calibration RF. Chỉ 64 KiB và một budget; không có kết luận so sánh size hoặc budget curve. Chưa có early negative stop/vị trí thích ứng thông minh. Các chiều mở rộng này là công việc sau phạm vi 64 KiB đã chốt trước test, không dùng test hiện tại để tuning rồi tuyên bố holdout độc lập.

Kết luận RQ1: các model segment mất nhiều recall khi chỉ một tỷ lệ nhỏ byte bị mã hóa. RQ2: sampler tạo trade-off recall/FPR trên cohort, chưa có policy vượt trội toàn diện. RQ3: stopping đơn giản tiết kiệm byte và giảm thời gian trong benchmark này, giữ nguyên quyết định so với fixed uniform; không cải thiện chất lượng phân loại. Bằng chứng phù hợp cho nghiên cứu lấy mẫu và kiểm chứng pipeline, không đủ để tuyên bố hệ thống bảo vệ ransomware thực tế.
