# Quality-v2: báo cáo development, chưa phải confirmation

Ngày: 2026-11-30, Asia/Saigon. Tài liệu này ghi bằng chứng R01/R02 và pilot R04/R05 trên nguồn vòng một đã xem. **Chưa mở confirmation độc lập; không kết luận cải thiện được xác nhận.**

Cập nhật2026-12-01: phần development này giữ lịch sử trước confirmation. Nghiên cứu độc lập đã chạy xong và có kết quả âm; đọc [báo cáo cuối](quality_v2_final_report.md) và [nghiệm thu](quality_v2_handoff.md), không dùng bảng pilot dưới đây thay kết quả confirmation.

## Bảo toàn và phân tích lỗi

`runs/quality-v2-development-audit-01/results/baseline_reference.json` lưu hash đọc-only toàn artifact `partial-real-full-01` và ZIP v1. R02 đọc lại 3443 unique segments, hash khớp; 8400 uniform file observations qua model/seed được phân tích hậu nghiệm. Đây không phải 8400 nguồn độc lập.

| Model | FP observations | Miss có chạm vùng mã hóa | Miss không chạm vùng mã hóa |
| --- | --- | --- | --- |
| B0 | 32 | 630 | 172 |
| B1 | 35 | 650 | 171 |
| M1 | 19 | 776 | 195 |
| M2 | 22 | 752 | 189 |

Các nguyên nhân là diagnostic theo trace, không phải chứng minh nhân quả: chạm vài byte mã hóa vẫn có thể chưa đủ bằng chứng. Phân bố feature giữa TP/FP/TN/FN và original/GZIP/source type ở `development_feature_distributions.csv`, bins overlap ở `development_overlap_counts.csv`, ví dụ có group/variant/offset/score/hash/overlap ở `development_error_examples.csv`. `development_error_analysis.csv` có k1/k2 và cohort một đoạn; không lọc file nhỏ khỏi primary denominator.

## Smoke và kiểm thử

Schema/code v2 nằm riêng dưới `dt083.quality_v2`, giữ nguyên module/feature/hash v1. Development smoke revision ổn định `quality-v2-smoke-03` đủ 6 stages: source prepare → derive validation → E0/E1 baseline select → E2 fit → selection → report. E1 chạy trước fitting E2. Replay bằng `.venv-repro` đọc byte thật/feature/model có 8960 score rows và 32 selected-decision checks khớp tolerance1e-12; mọi v1 reference hashes không đổi. Resume v1/full cũ và smoke v2 đạt.

Kiểm thử mới bao phủ threshold/k selection/feasibility/missing cohorts/B0 entropy domain, weighting group/class/source, labels tại biên25/50, ablation matched caps/groups, confirmation loader rejection, lock/input/rule tampering, zero-event CI và confirmation fixture end-to-end. Fixture confirmation tổng hợp chỉ kiểm phần mềm, không đưa vào kết quả nghiên cứu.

Các run `quality-v2-smoke-01` (lỗi results directory wrapper) và `quality-v2-smoke-02` (code triển khai chưa ổn định) giữ nguyên để audit; không dùng làm nghiệm thu revision cuối hoặc confirmation. Tests phải đọc JUnit phiên mới ở `results/tests-quality-v2-development*.xml`, không chép số test lịch sử v1 làm số v2.

## Pilot exploratory đã đo

`quality-v2-pilot-01`: nguồn cũ, 30 train groups và 15 validation groups, 105 nguồn v1 không dùng trong pilot. Mỗi source/group thật đếm một lần dù sinh variants. Mô hình v1 có thể đã thấy các nguồn validation này trước đó; kết quả chỉ dùng kiểm tra pipeline/chi phí, không xác nhận chất lượng hoặc chọn ứng viên cuối cho confirmation.

RF100 trees, 12 E2 bundles (3 ablations ×2 model ×2 cutoffs ×1 seed), 6720 bank segments nhưng mỗi fit chỉ cap16/group. Tổng fit time đo 2.45s; tạo bank36.74s, E0/E1 score cache6.78s, E1 search12.32s; E2 score cache0.14s, all-candidate search22.50s. Stage wall time còn gồm audit/hash/serialization; không cộng các component để gọi whole elapsed time và không gọi selection cache time là inference latency. Resource summary/pilot steady bytes khoảng928MB tại thời điểm đo. Các số có artifact `resource_summary.json`, `fit_timings.csv`, `development_e1_cost.json`, `development_e2_cost.json`.

| Target | E1 primary recall5/10 | E1 original/GZIP FPR | E2 primary recall5/10 | E2 original/GZIP FPR | Preferred output trên pilot |
| --- | --- | --- | --- | --- | --- |
| 5% | 0.02778 | 0/15, 0/15 | 0.05556 | 0/15, 0/15 | E2 |
| 10% | 0.23889 | 1/15, 1/15 | 0.13333 | 1/15, 1/15 | E1 |

Target5 chọn E1 B0 entropy~7.99716/k2 và E2 C/M2 cutoff50%/score0.90/k2. Delta quan sát +2.78 percentage points, chưa đạt mốc thực tiễn+5pp và chưa có confirmation CI. Target10 chọn E1 M2/score0.50/k1 và E2 C/M1 cutoff25%/score0.95/k1, E2 kém hơn. Không đổi target hoặc bỏ bảng bất lợi.

0 false alerts trên 15 nhóm không chứng minh population FPR0: group-any-alert exact binomial CI95% có upper khoảng21.8%. CI này là chỉ số nhóm, không phải CI file FPR. Primary metrics weighting group/source/base/layout đã đăng ký; 30 control files original+GZIP vẫn chỉ có15 source groups độc lập theo heuristic.

## Dữ liệu mới và việc còn thiếu

Collector đã chốt metadata220 files mới, loại ID/work/server hash của toàn150 v1 trước tải. Số byte/file đã tải ở `runs/quality-v2-acquisition-01/status.json`; HTTP429 có thể làm chờ600 giây. Collector và supervisor chạy nền, không mở confirmation khi đang thiếu dữ liệu. Sau fetch vẫn phải audit byte/near-duplicate toàn bộ v1 + new, >=200 new groups và >=100 validation/confirmation mỗi partition. Không coi planned220 files là220 independent groups.

Train confirmatory dự kiến dùng cùng75 source IDs train v1 seed42 (trước eligibility exclusions); E1 frozen42, seeds123/2026 chỉ thay E2 RF RNG. Các A/B/C cùng eligible groups/cap16/weighting/feature/hyperparameters; E2–E1 là toàn intervention, không quy riêng toàn delta cho mixed training.

Resource forecast component theo pilot và metadata plan ở `quality-v2-pilot-01/results/confirmatory_resource_estimate.json`: giả định110/110 groups sau audit, linear scale sources/seeds; không dự báo tổng elapsed time hoặc latency, không cam kết giờ hoàn thành. Space allowance bảo thủ đã được kiểm trước expansion. Confirmation cost thật chỉ có sau R07.

R03 chưa nghiệm thu vì source isolation/counts mới chưa hoàn tất; R04/R05 cần chọn lại trên validation mới. R06–R09 có guard/code đường chạy nhưng chưa DONE bằng fixture hoặc smoke. Nguồn thứ hai ngoài Commons chưa có, phải giới hạn kết luận chuyển miền. Báo cáo cuối v2 chỉ được tạo từ confirmation thực sau lock; dùng holdout mới nếu tiếp tục thay phương pháp sau khi đã xem test.
