import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def report(root, config):
    metrics = pd.read_csv(root/'results/test/file_metrics.csv')
    inventory = pd.read_csv(root/'data/manifests/source_inventory.csv')
    kind = config['source_kind']
    scope = ('Procedural synthetic sources; no real-world generalization claim.' if kind == 'synthetic'
             else 'Imported public files; ground truth concerns simulated encryption only. Natural encryption status may be unknown.')
    lines = [f'# Partial encryption: {config.get("evaluation_kind", "exploratory synthetic")} results', '',
             'File-level simulated-encryption alerts. Inconclusive positives count as misses.',
             scope, f'Sources: {len(inventory)}; conservative source groups: {inventory.source_group_id.nunique()}.', '',
             '| seed | KiB | model | sampler | budget | recall | FPR | mean bytes |',
             '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for r in metrics.to_dict('records'):
        lines.append(f"| {r['split_seed']} | {r['segment_kib']} | {r['model_id']} | {r['sampler']} | {r['budget_bytes']} | {r['recall']:.4f} | {r['fpr']:.4f} | {r['mean_bytes_read']:.0f} |")
    lines += ['', 'Uniform and adaptive share offsets at each budget and use the same validation-selected rule.',
              'Uniform offsets depend on budget; random offsets have prefix consistency.',
              'Legacy samplers are a separate historical comparison (4096-byte interior margin, maximum two segments).',
              'Classifier scores are uncalibrated; B0 score is entropy.',
              'See subgroup_metrics.csv, confidence_intervals.csv, error_cases.csv and benchmark_protocol.json.',
              'Timing includes real reads and on-demand features; warm OS cache is possible.']
    (root/'results/RESULTS.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    summary = metrics.groupby(['segment_kib','model_id','sampler','budget_bytes'])[
        ['recall','precision','f1','fpr','mean_bytes_read','median_elapsed_ms','inconclusive_rate']].agg(['mean','std'])
    summary.columns = ['_'.join(c) for c in summary.columns]
    summary.to_csv(root/'results/test/metrics_summary.csv')
    figures = root/'results/test/figures'
    figures.mkdir(parents=True, exist_ok=True)
    models = sorted(metrics.model_id.unique())
    samplers = sorted(metrics.sampler.unique())
    colors = dict(zip(samplers, plt.get_cmap('tab10').colors))
    fig, axes = plt.subplots(1, len(models), figsize=(4*len(models), 4), squeeze=False, sharey=True)
    for ax, model in zip(axes[0], models):
        for sampler, part in metrics.loc[metrics.model_id == model].groupby('sampler'):
            ax.scatter(part.mean_bytes_read/1024, part.recall, label=sampler, color=colors[sampler], alpha=.8)
        ax.set(title=model, xlabel='Mean actual KiB read per file', ylim=(-.02, 1.02))
        ax.grid(alpha=.2)
    axes[0,0].set_ylabel('File alert recall')
    handles, labels = axes[0,0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='upper center', ncol=3, fontsize=8)
    fig.tight_layout(rect=(0,0,1,.84))
    fig.savefig(figures/'quality_cost.png', dpi=150)
    plt.close(fig)
