"""Post-lock descriptive handoff. Does not change candidates, models or receipts."""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined,dump_json,sha256,now
ROOT=Path(__file__).resolve().parents[1]


def table(frame):
    lines=['| '+' | '.join(frame.columns)+' |','| '+' | '.join('---' for _ in frame.columns)+' |']
    for row in frame.itertuples(index=False,name=None):
        lines.append('| '+' | '.join('—' if pd.isna(v) else f'{v:.4f}' if isinstance(v,float) else str(v) for v in row)+' |')
    return '\n'.join(lines)


def finish(run):
    root=confined(ROOT/'runs',run);out=root/'results/final_audit'
    audit=json.loads((out/'verification.json').read_text())
    metrics=pd.read_csv(root/'results/confirmation_metrics.csv')
    ci=pd.read_csv(root/'results/paired_group_ci.csv')
    uncertainty=pd.read_csv(root/'results/fpr_uncertainty.csv')
    scenarios=pd.read_csv(root/'results/prevalence_scenarios.csv')
    benchmark=pd.read_csv(root/'results/benchmark_raw.csv')
    timing=benchmark.groupby(['rule_id','adaptive']).agg(median_ms=('elapsed_ms','median'),
        p95_ms=('elapsed_ms',lambda s:s.quantile(.95)),classifier_median_ms=('classifier_prediction_ms','median'),
        mean_bytes=('actual_bytes_read','mean'),jobs=('elapsed_ms','size')).reset_index()
    timing.to_csv(out/'benchmark_summary.csv',index=False)
    all_rules=metrics[['rule_id','role','primary_recall','fpr_original','fpr_gzip','fpr_joint','tp','fp','tn','fn','inconclusive_rate']]
    all_rules.to_csv(out/'all_locked_rule_results.csv',index=False)
    primary_ids=['E1_primary_target0.05','E2_primary_target0.05']
    bounds=uncertainty.loc[uncertainty.rule_id.isin(primary_ids),['rule_id','control','observed_file_fpr',
        'bootstrap_file_upper_95','group_binomial_upper_95','groups_with_false_alert','groups']]
    prevalence=scenarios.loc[scenarios.rule_id.isin(primary_ids),['rule_id','assumed_prevalence','expected_precision']]
    tests=[]
    for name in ['tests-quality-v2-import-fix.xml','tests-quality-v2-import-fix-fresh.xml']:
        p=ROOT/'results'/name
        for suite in ET.parse(p).getroot().iter('testsuite'):
            assert suite.get('failures')=='0' and suite.get('errors')=='0'
            tests.append(dict(artifact=name,tests=int(suite.get('tests')),seconds=float(suite.get('time'))))
    text=f'''# Nghiệm thu và bàn giao quality-v2

Ngày rà soát: {now()}. Run cuối `{run}`. Pipeline confirmation/benchmark hoàn tất lúc09:23:09 ngày2026-12-01; report/package tự động khoảng09:25. Tài liệu này là rà soát sau chạy, không tuning từ confirmation.

## Kết luận nghiên cứu

**Không xác nhận cải thiện chất lượng của E2 so với E1.** Primary recall là mean đều của hai tỷ lệ mã hóa5/10%, có weighting group/source/base/layout đã đăng ký. E1=8,33%, E2=5,15%; delta=-3,18 percentage points, paired group CI95%[-5,53;-1,06]pp. Đây là kết quả âm của contrast đã định trước trên holdout110 groups, không phải mục tiêu code thất bại.

Q1: threshold/rule giảm báo nhầm nhưng mất nhiều recall. Với M1 cùng bundle, E0 threshold0.60 có primary recall22,35%, FPR original6,36%/GZIP18,18%; E1 threshold0.95 có recall8,33%, FPR2,73%/6,36%. E1 validation target5% **không giữ được observed GZIP FPR<=5%** ở confirmation. Không nới target sau test.

Q2: E2 C/M2/cutoff25%/score0.95/k1 có recall5,15% và FPR1,82%/4,55%. Hai FPR point estimates đều dưới5%, nhưng CI delta FPR chứa0 và upper uncertainty còn cao. Không thể gọi population FPR đã được bảo đảm ở5%. C so B có recall cao hơn nhưng cũng có FPR cao hơn; B dùng k2 trong khi C dùng k1 do selection validation, nên không quy toàn bộ chênh lệch riêng cho mixed features/training. C so A cải thiện point recall nhỏ, vẫn thua E1 ở primary contrast. Không chọn ablation/seed phụ thuận lợi để thay primary.

Q3: xác nhận trên nguồn mới có isolation audit, nhưng mọi nguồn vẫn từ Commons. Chưa chứng minh chuyển miền sang bộ nguồn khác. Source grouping là heuristic, không chứng minh độc lập ngữ nghĩa tuyệt đối. Không có ransomware thực hoặc hành vi process được đo.

## Tất cả rules đã khóa

{table(all_rules)}

Target10 và sensitivity là secondary/exploratory, không thay primary target5/seed42. E1 frozen42 giữ nguyên giữa sensitivity labels; chỉ E2 thay RF RNG. Mỗi rule có3080 variants (2860 positive/220 negative),110 nguồn/nhóm; prevalence thiết kế92,86%. Có14 inconclusive/rule (0,4545%), vẫn tính positive inconclusive là miss. ROC/PR phụ là unweighted file-observation; không dùng để chọn threshold sau test.

## Uncertainty và prevalence

{table(ci)}

2000 paired group replicates, seed20261130, giữ mọi variants cùng group. CI riêng từng metric và primary contrast; không bootstrap segments IID. Các khoảng của file-FPR và group-any-false-alert là hai đại lượng khác nhau:

{table(bounds)}

Group binomial CI là khoảng Clopper–Pearson cho ít nhất một false alert mỗi group, không gọi là file-FPR CI. Trong corpus này mỗi group có một source/control nên point estimate trùng, nhưng không mặc nhiên đúng khi có nhiều source mỗi group. Zero-event bootstrap không chứng minh population FPR0 (được kiểm bằng tests).

Bayes scenarios dưới đây giả định mixture low-encryption5/10% giống primary TPR và original/GZIP controls ngang nhau. Đây không phải precision đo ở môi trường thực:

{table(prevalence)}

## Dữ liệu, train và phạm vi

150 nguồn v1 được đối chiếu hoàn toàn;75 train nguồn v1 seed42/75 unused. Đã tải220 nguồn mới; một MPO có metadata JPEG bị exclude trước split, có ID/hash/type trong source_content_exclusions.jsonl. Còn219 new groups:109 validation/110 confirmation, không giao source/group/work/hash theo audit work/exact/image-dHash/chunk. Không đổi ciphertext/seed/layout trên nguồn cũ để giả là confirmation mới.

Size64 KiB/budget256 KiB/uniform margin0, original/GZIP controls, AES-GCM partial ratios0/5/10/25/50/100, layouts head/middle/scattered. Không nhân controls/full theo layout. Nhãn chỉ về biến đổi mô phỏng; natural encryption có thể unknown. 36 E2 bundles, mỗi fit1200 segments/75 groups (600 mỗi lớp), cap16/group, total weight1/group,0.5/class/group. Bank16800 views có thể chồng lấn; không gọi đó là16800 nguồn độc lập. Cutoff25/50% loại2400/7200 low-overlap views trong toàn bank; A/B còn bỏ mixed theo ablation, không được hiểu các count đó là số final fitting samples.

## Benchmark thật và chi phí

{table(timing)}

24.640 jobs,2 repeats,2 warm-up, seeded shuffle,1 I/O/feature/RF thread. Fixed/adaptive cùng rule/offsets cho predictions giống nhau; không phải tăng recall. Median/p95 ở bảng này là quantile trên jobs benchmark của đúng rule, không trộn score-cache validation hoặc model fit. OS cache và tải nền không kiểm soát, RSS before/after không peak. Protocol ghi CPU benchmark511,25s và RSS522.346.496→547.958.784 byte.

Development full từ08:43:14 tới08:54:09; confirmation/benchmark08:54:39–09:23:09. Không dùng chi phí toàn study làm inference latency. Resource forecast pilot không phải completion-time promise. Không có size128/256 KiB, calibration hoặc vị trí adaptive thông minh trong scope bắt buộc v2.

## Nghiệm thu kỹ thuật

{table(pd.DataFrame(tests))}

Full audit artifact `results/final_audit/verification.json` kiểm lock và receipt, hash v1, source isolation/hashes, crypto whole-file và bank round-trips, nonce theo key, labels/caps/weights, recompute metrics/paired CI, cohort/budget/trace consistency, benchmark replay và fixed/adaptive equality. Audit không train lại hoặc thay rule, không chạy lựa chọn trên confirmation. Core `results/verification.json` và `replay_verification.json` có scope development/validation-only từ lúc sinh; không đọc flag false trong đó như trạng thái toàn run. Confirmation thực được chứng minh bằng confirmation_opened/commit, progress confirmation DONE và audit cuối.

## Lệnh và gói bàn giao

```powershell
.\\.venv\\Scripts\\python.exe -X utf8 scripts/run_quality.py confirm --config configs/quality_v2_confirm.json --run {run} --resume
.\\.venv\\Scripts\\python.exe -X utf8 scripts/audit_v2.py --run {run}
.\\.venv-repro\\Scripts\\python.exe -X utf8 scripts/replay_quality.py --run {run}
.\\.venv\\Scripts\\python.exe -X utf8 scripts/package_quality.py --run {run}
```

Không chạy lại confirmation với config mới. Receipt resume kiểm output hashes, không mở/chấm test lại. Nếu đổi phương pháp sau khi xem confirmation, cần nghiên cứu/holdout mới. Replay script đọc byte validation/feature/model; không tuyên bố đã replay toàn bộ confirmation inference khi chỉ chạy script này. Fresh smoke và replay ở `.venv-repro` có run riêng sau sửa import.

Gói `results/DT083_quality_v2_{run}.zip`; verification JSON tên `{run}_package_verification.json` chứa SHA256/CRC/entry checks/model provenance. Gói v1 `results/DT083_submission.zip` giữ nguyên. Source snapshot đi cùng package; raw/third-party corpus/private/AES keys không phân phối. Để replay đúng byte, giữ local corpus/models/private phục vụ crypto audit hoặc tải lại URL/hash đã lưu; rebuild AES material mới không cho ciphertext/model checksum y hệt.

R01–R09 nghiệm thu nghiên cứu có thể hoàn tất với kết quả âm này. Không đặt lại success criterion để biến nó thành cải thiện. Các hướng tăng chất lượng tiếp theo cần protocol và holdout độc lập mới.
'''
    (out/'REVIEWED_RESULTS.md').write_text(text,encoding='utf-8')
    (ROOT/'docs/quality_v2_handoff.md').write_text(text,encoding='utf-8')
    report=ROOT/'docs/quality_v2_final_report.md'
    old=report.read_text(encoding='utf-8')
    marker='> Rà soát cuối: [nghiệm thu, toàn bộ rules và hướng dẫn tái lập](quality_v2_handoff.md).'
    if marker not in old:report.write_text(old.replace('\n','\n\n'+marker+'\n',1),encoding='utf-8')
    dump_json(out/'report_sources.json',dict(created_at=now(),run=run,post_confirmation_tuning=False,
        hashes={p.name:sha256(p.read_bytes()) for p in [root/'results/confirmation_metrics.csv',root/'results/paired_group_ci.csv',root/'results/fpr_uncertainty.csv',root/'results/benchmark_raw.csv']}))
    print('Reviewed v2 report and handoff written; locked scientific artifacts unchanged')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',default='quality-v2-confirm-02');finish(p.parse_args().run)
