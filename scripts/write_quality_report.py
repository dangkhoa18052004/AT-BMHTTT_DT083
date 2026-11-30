"""Describe locked confirmation results without tuning on them."""
import argparse
import json
import sys
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined,dump_json,sha256,now
ROOT=Path(__file__).resolve().parents[1]


def markdown(frame):
    columns=list(frame.columns);lines=['| '+' | '.join(columns)+' |','| '+' | '.join('---' for _ in columns)+' |']
    for row in frame.itertuples(index=False,name=None):
        lines.append('| '+' | '.join(f'{v:.4f}' if isinstance(v,float) else str(v) for v in row)+' |')
    return '\n'.join(lines)


def write(run):
    root=confined(ROOT/'runs',run)
    if not (root/'results/confirmation_commit.json').exists():raise ValueError('No completed locked confirmation')
    metrics=pd.read_csv(root/'results/confirmation_metrics.csv')
    uncertainty=pd.read_csv(root/'results/fpr_uncertainty.csv')
    ci_path=root/'results/paired_group_ci.csv'
    ci=pd.read_csv(ci_path) if ci_path.exists() else pd.DataFrame()
    selected=json.loads((root/'results/selected_candidates.json').read_text())
    partition=json.loads((root/'results/source_partition_audit.json').read_text())
    counts=pd.read_csv(root/'results/training_label_counts.csv')
    main=metrics.loc[metrics.role.isin(['primary','baseline','ablation'])][['rule_id','primary_recall','fpr_original','fpr_gzip','fpr_joint','groups','prevalence','inconclusive_rate']]
    figures=root/'results/figures';figures.mkdir(exist_ok=True)
    fig,ax=plt.subplots(figsize=(9,4.5));main.plot.bar(x='rule_id',y=['primary_recall','fpr_original','fpr_gzip'],ax=ax)
    ax.set(ylabel='Observed weighted rate',xlabel='Locked rule');ax.tick_params(axis='x',labelrotation=35);fig.tight_layout();fig.savefig(figures/'primary_tradeoffs.png',dpi=160);plt.close(fig)
    primary_ci='Không có primary contrast khả thi; không tự điền kết quả.'
    conclusion='Không có kết luận cải thiện được xác nhận.'
    if not ci.empty:
        primary_ci=markdown(ci)
        row=ci.loc[ci.metric=='primary_recall'].iloc[0]
        e2=metrics.loc[metrics.rule_id=='E2_primary_target0.05'].iloc[0]
        met=e2.fpr_original<=.05 and e2.fpr_gzip<=.05
        if row.lower_95>0 and met:
            conclusion='Đạt tiêu chí cải thiện quan sát đã đăng ký: CI primary paired recall >0 và observed FPR từng control <=5%. Khả năng kiểm soát FPR quần thể vẫn phải đọc cùng uncertainty và giả định độc lập nhóm; không tuyên bố bảo đảm triển khai.'
        else:conclusion='Không xác nhận cải thiện theo tiêu chí đã đăng ký. Giữ nguyên kết quả âm/trade-off; không chỉnh ngưỡng hoặc thay holdout sau khi xem confirmation.'
    report=f'''# Báo cáo nghiên cứu quality-v2

Ngày: {now()}. Run: `{run}`. Chỉ báo cáo sau confirmation lock; không dùng để chọn lại threshold/model.

## Thiết kế

Mục tiêu Q1 giảm FPR bằng threshold/k; Q2 đánh giá thêm mixed training với feature/RF cố định và ablation A/B/C; Q3 xác nhận trên nguồn chưa dùng phát triển. Primary target5%, secondary10%, primary seed42; seeds123/2026 là sensitivity trên cùng partition, không phải holdout mới. Toàn bộ 150 nguồn v1 đã xem chỉ được dùng development/nguồn train; confirmation không giao source/group/work/hash/near-duplicate theo audit.

Partition thực: `{json.dumps(partition['partition_counts'],ensure_ascii=False)}`. Nguồn mới vẫn Commons; chưa có bằng chứng chuyển miền sang bộ thu thập khác. Near-duplicate heuristic có thể bỏ sót/gộp quá mức. 64 KiB/đoạn, 256 KiB budget, uniform margin0; ratios0/5/10/25/50/100, original/GZIP và layouts v1. Nhãn là biến đổi mã hóa mô phỏng, trạng thái mã hóa tự nhiên có thể unknown.

E0 giữ bundle v1 seed42, E1 chỉ đổi threshold/k, không mutate model. E2 dùng cùng nhóm train chính seed42 khi đủ điều kiện; cap16 segments/group, class-balanced weights bên trong group, group sum1. A full-encryption original+compressed negatives (ZIP/GZIP/BZIP2); B thêm original negatives; C thêm mixed positives. A/B/C cùng group/sample budget; thiếu complete bank được ghi exclusions chung. Candidate cutoff>=25% chính hoặc>=50% phụ, positive overlap dưới cutoff loại fitting, không gán âm. Các view train có thể chồng lấn, không nhân nguồn độc lập.

Primary E2–E1 so toàn bộ intervention (task/weighting/train budget/validation choice), không quy riêng toàn bộ delta cho mixed learning. A/B/C cùng feature/cap/weight/target giúp tách tác động negative enrichment và mixed positives. Mọi candidates kể cả no-alert/không khả thi có validation table; no-alert recall0 không gọi là thành công. E1 frozen baseline không đổi theo sensitivity seed; seed chỉ đổi E2 RF RNG.

## Kết quả đã khóa

{markdown(main)}

Primary recall trung bình đều ratio5/10, group→source→base→layout ngang nhau. Original/GZIP FPR kiểm riêng; joint trung bình đều hai control. Positive inconclusive tính miss; không lọc khỏi mẫu số. Precision/F1 nếu dùng phải đọc prevalence thiết kế cùng số groups, không suy từ variants rằng có nhiều nguồn độc lập.

## Paired uncertainty và kết luận

{primary_ci}

{conclusion}

2000 paired group bootstrap replicates/seed20261130, giữ toàn bộ variants của group. `fpr_uncertainty.csv` báo file-FPR bootstrap và group-any-false-alert exact binomial CI riêng; zero-event bootstrap [0,0] không chứng minh FPR quần thể bằng0. Group binomial interval không được gọi là file-FPR interval. Mốc thực tiễn +5 percentage points là thước đo hiệu quả, không lựa dữ liệu.

`prevalence_scenarios.csv` dùng Bayes với prevalence giả định1/5/10% và primary low-ratio TPR, không phải precision đo deployment. `secondary_curve_points.csv` là ROC/PR unweighted file observations sau lock để mô tả, không chọn lại threshold. Subgroups theo ratio/layout/source/base/collection là exploratory.

## Chi phí, giới hạn, tái lập

Validation score cache chỉ phục vụ selection, không báo detection latency. `resource_summary.json`, `fit_timings.csv` và development cost JSON ghi fit/score/search/corpus bytes từ chạy thật. `benchmark_raw.csv` đọc byte thật cho E1/E2 primary, fixed/adaptive cùng offsets/k, warmup/shuffle/repeats và CPU/RSS trong protocol. Equality fixed/adaptive là invariant, không cải thiện recall. OS cache/tải nền không kiểm soát; RSS không peak.

Feature semantics v1 và gói ZIP cũ giữ nguyên. `locked_protocol.json` + lock receipt khóa code/config/models/source/partition/weights/grid/metric/environment trước confirmation. `confirmation_commit.json` và replay checks bảo vệ predictions. Mọi sửa sau test cần protocol và holdout mới.

Lệnh: `scripts/run_quality.py`, `scripts/replay_quality.py`, `scripts/package_quality.py --run {run}`. Gói v2 tên riêng và loại private/key/raw/third-party corpus bytes. Đọc kế hoạch R01–R09 để phân biệt code, development exploratory và confirmation đã chạy; không lấy số tests thay bằng chứng khoa học.
'''
    (root/'results/QUALITY_V2_FINAL_REPORT.md').write_text(report,encoding='utf-8')
    (ROOT/'docs/quality_v2_final_report.md').write_text(report,encoding='utf-8')
    dump_json(root/'results/report_sources.json',dict(created_at=now(),confirmation_rules_unchanged=True,
        hashes={p.name:sha256(p.read_bytes()) for p in [root/'results/confirmation_metrics.csv',root/'results/fpr_uncertainty.csv',root/'results/selected_candidates.json']}))
    print('V2 final descriptive report written; no model/threshold changes')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);write(p.parse_args().run)
