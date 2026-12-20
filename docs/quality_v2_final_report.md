# Báo cáo nghiên cứu quality-v2

> Rà soát cuối: [nghiệm thu, toàn bộ rules và hướng dẫn tái lập](quality_v2_handoff.md).

Ngày: 2026-12-01T09:25:18.409880+07:00. Run: `quality-v2-confirm-02`. Chỉ báo cáo sau confirmation lock; không dùng để chọn lại threshold/model.

## Thiết kế

Mục tiêu Q1 giảm FPR bằng threshold/k; Q2 đánh giá thêm mixed training với feature/RF cố định và ablation A/B/C; Q3 xác nhận trên nguồn chưa dùng phát triển. Primary target5%, secondary10%, primary seed42; seeds123/2026 là sensitivity trên cùng partition, không phải holdout mới. Toàn bộ 150 nguồn v1 đã xem chỉ được dùng development/nguồn train; confirmation không giao source/group/work/hash/near-duplicate theo audit.

Partition thực: `{"confirmation_test": {"sources": 110, "groups": 110}, "train": {"sources": 75, "groups": 75}, "unused_v1": {"sources": 75, "groups": 75}, "validation": {"sources": 109, "groups": 109}}`. Nguồn mới vẫn Commons; chưa có bằng chứng chuyển miền sang bộ thu thập khác. Near-duplicate heuristic có thể bỏ sót/gộp quá mức. 64 KiB/đoạn, 256 KiB budget, uniform margin0; ratios0/5/10/25/50/100, original/GZIP và layouts v1. Nhãn là biến đổi mã hóa mô phỏng, trạng thái mã hóa tự nhiên có thể unknown.

E0 giữ bundle v1 seed42, E1 chỉ đổi threshold/k, không mutate model. E2 dùng cùng nhóm train chính seed42 khi đủ điều kiện; cap16 segments/group, class-balanced weights bên trong group, group sum1. A full-encryption original+compressed negatives (ZIP/GZIP/BZIP2); B thêm original negatives; C thêm mixed positives. A/B/C cùng group/sample budget; thiếu complete bank được ghi exclusions chung. Candidate cutoff>=25% chính hoặc>=50% phụ, positive overlap dưới cutoff loại fitting, không gán âm. Các view train có thể chồng lấn, không nhân nguồn độc lập.

Primary E2–E1 so toàn bộ intervention (task/weighting/train budget/validation choice), không quy riêng toàn bộ delta cho mixed learning. A/B/C cùng feature/cap/weight/target giúp tách tác động negative enrichment và mixed positives. Mọi candidates kể cả no-alert/không khả thi có validation table; no-alert recall0 không gọi là thành công. E1 frozen baseline không đổi theo sensitivity seed; seed chỉ đổi E2 RF RNG.

## Kết quả đã khóa

| rule_id | primary_recall | fpr_original | fpr_gzip | fpr_joint | groups | prevalence | inconclusive_rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E0_B0_seed42 | 0.3818 | 0.1182 | 0.3727 | 0.2455 | 110 | 0.9286 | 0.0045 |
| E0_B1_seed42 | 0.3402 | 0.0909 | 0.3455 | 0.2182 | 110 | 0.9286 | 0.0045 |
| E0_M1_seed42 | 0.2235 | 0.0636 | 0.1818 | 0.1227 | 110 | 0.9286 | 0.0045 |
| E0_M2_seed42 | 0.2712 | 0.0909 | 0.2273 | 0.1591 | 110 | 0.9286 | 0.0045 |
| E1_primary_target0.05 | 0.0833 | 0.0273 | 0.0636 | 0.0455 | 110 | 0.9286 | 0.0045 |
| E2_primary_target0.05 | 0.0515 | 0.0182 | 0.0455 | 0.0318 | 110 | 0.9286 | 0.0045 |
| E2_A_target0.05 | 0.0439 | 0.0182 | 0.0455 | 0.0318 | 110 | 0.9286 | 0.0045 |
| E2_B_target0.05 | 0.0159 | 0.0091 | 0.0182 | 0.0136 | 110 | 0.9286 | 0.0045 |
| E2_A_target0.1 | 0.0386 | 0.0091 | 0.0545 | 0.0318 | 110 | 0.9286 | 0.0045 |
| E2_B_target0.1 | 0.1061 | 0.0182 | 0.0727 | 0.0455 | 110 | 0.9286 | 0.0045 |

Primary recall trung bình đều ratio5/10, group→source→base→layout ngang nhau. Original/GZIP FPR kiểm riêng; joint trung bình đều hai control. Positive inconclusive tính miss; không lọc khỏi mẫu số. Precision/F1 nếu dùng phải đọc prevalence thiết kế cùng số groups, không suy từ variants rằng có nhiều nguồn độc lập.

## Paired uncertainty và kết luận

| metric | estimate | lower_95 | upper_95 | groups | replicates | valid_replicates |
| --- | --- | --- | --- | --- | --- | --- |
| primary_recall | -0.0318 | -0.0553 | -0.0106 | 110 | 2000 | 2000 |
| fpr_original | -0.0091 | -0.0366 | 0.0182 | 110 | 2000 | 2000 |
| fpr_gzip | -0.0182 | -0.0636 | 0.0273 | 110 | 2000 | 2000 |
| fpr_joint | -0.0136 | -0.0455 | 0.0136 | 110 | 2000 | 2000 |

Không xác nhận cải thiện theo tiêu chí đã đăng ký. Giữ nguyên kết quả âm/trade-off; không chỉnh ngưỡng hoặc thay holdout sau khi xem confirmation.

2000 paired group bootstrap replicates/seed20261130, giữ toàn bộ variants của group. `fpr_uncertainty.csv` báo file-FPR bootstrap và group-any-false-alert exact binomial CI riêng; zero-event bootstrap [0,0] không chứng minh FPR quần thể bằng0. Group binomial interval không được gọi là file-FPR interval. Mốc thực tiễn +5 percentage points là thước đo hiệu quả, không lựa dữ liệu.

`prevalence_scenarios.csv` dùng Bayes với prevalence giả định1/5/10% và primary low-ratio TPR, không phải precision đo deployment. `secondary_curve_points.csv` là ROC/PR unweighted file observations sau lock để mô tả, không chọn lại threshold. Subgroups theo ratio/layout/source/base/collection là exploratory.

## Chi phí, giới hạn, tái lập

Validation score cache chỉ phục vụ selection, không báo detection latency. `resource_summary.json`, `fit_timings.csv` và development cost JSON ghi fit/score/search/corpus bytes từ chạy thật. `benchmark_raw.csv` đọc byte thật cho E1/E2 primary, fixed/adaptive cùng offsets/k, warmup/shuffle/repeats và CPU/RSS trong protocol. Equality fixed/adaptive là invariant, không cải thiện recall. OS cache/tải nền không kiểm soát; RSS không peak.

Feature semantics v1 và gói ZIP cũ giữ nguyên. `locked_protocol.json` + lock receipt khóa code/config/models/source/partition/weights/grid/metric/environment trước confirmation. `confirmation_commit.json` và replay checks bảo vệ predictions. Mọi sửa sau test cần protocol và holdout mới.

Lệnh: `scripts/run_quality.py`, `scripts/replay_quality.py`, `scripts/package_quality.py --run quality-v2-confirm-02`. Gói v2 tên riêng và loại private/key/raw/third-party corpus bytes. Đọc kế hoạch R01–R09 để phân biệt code, development exploratory và confirmation đã chạy; không lấy số tests thay bằng chứng khoa học.
