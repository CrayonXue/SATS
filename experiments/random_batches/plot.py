"""Plot random-batch summary data using the paper's fonts, colors and markers.

Panels, batch-size ticks and axis limits are inferred from summary.csv.
Blank sample_sd values (one sample) are plotted without error bars.
Only PDF is saved, to doc/figures/random_batches_reduction_vs_group_size.pdf.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, NullLocator, PercentFormatter

STYLE = {
    'font.family': 'serif', 'font.size': 10,
    'pgf.texsystem': 'pdflatex', 'pgf.rcfonts': False,
    'pgf.preamble': r'\usepackage[T1]{fontenc}\usepackage{lmodern}',
    'axes.labelsize': 9, 'axes.titlesize': 9,
    'xtick.labelsize': 8, 'ytick.labelsize': 8, 'legend.fontsize': 8,
    'axes.linewidth': .7, 'pdf.fonttype': 42, 'ps.fonttype': 42,
    'savefig.dpi': 450,
}
METHODS = {
    'sats_merge': ('SATS(Merge)', '#D55E00', '-', 's'),
    'sats_abc': ('SATS(ABC)', '#CC79A7', '-', 'D'),
    'abc': ('ABC', '#0072B2', '-', 'o'),
    'epoe': ('EPOE', '#009E73', '-', '^'),
}


def draw(rows):
    """Create a figure from summary rows; the caller saves and closes it."""
    points = [dict(n=int(r['n']), g=int(r['g']), method=r['method'], mean=float(r['mean']),
                   sd=float(r['sample_sd']) if r['sample_sd'] not in ('', None) else None)
              for r in rows]
    if not points:
        raise ValueError('Empty summary')
    widths = sorted({p['n'] for p in points})
    methods = [method for method in METHODS if any(p['method'] == method for p in points)]
    if any(p['method'] not in METHODS for p in points):
        raise ValueError('Unknown method in summary')
    columns = min(3, len(widths))
    row_count = math.ceil(len(widths) / columns)
    figure_width = max(3.6, 2.4 * columns)
    figure_height = 3.2 if row_count == 1 else 2.6 * row_count
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(row_count, columns, figsize=(figure_width, figure_height),
                                 sharey='row', squeeze=False)
        legend = {}
        for index, (ax, n) in enumerate(zip(axes.flat, widths)):
            panel = [p for p in points if p['n'] == n]
            for method in methods:
                line = sorted((p for p in panel if p['method'] == method), key=lambda p: p['g'])
                if not line:
                    continue
                label, color, linestyle, marker = METHODS[method]
                errors = ([p['sd'] if p['sd'] is not None else float('nan') for p in line]
                          if any(p['sd'] is not None for p in line) else None)
                handle = ax.errorbar([p['g'] for p in line], [p['mean'] for p in line],
                                    yerr=errors, label=label, color=color, linestyle=linestyle,
                                    marker=marker, markerfacecolor='white' if method == 'sats_abc' else color,
                                    markeredgecolor=color, linewidth=1.4, markersize=4,
                                    capsize=2.5, elinewidth=.8, capthick=.8)
                legend.setdefault(method, handle)
            groups = sorted({p['g'] for p in panel})
            log_scale = len(groups) > 1 and all(b == 2 * a for a, b in zip(groups, groups[1:]))
            if log_scale:
                ax.set_xscale('log', base=2)
                ax.xaxis.set_minor_locator(NullLocator())
                ax.set_xlim(groups[0] / 1.25, groups[-1] * 1.25)
            else:
                padding = (groups[-1] - groups[0]) / 16 if len(groups) > 1 else max(1, groups[0] * .1)
                ax.set_xlim(groups[0] - padding, groups[-1] + padding)
            ax.set_xticks(groups, [str(g) for g in groups])
            ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
            ax.yaxis.set_major_formatter(PercentFormatter(1))
            ax.spines[['top', 'right']].set_visible(False)
            ax.grid(axis='y', color='#DADADA', linewidth=.55)
            ax.set_axisbelow(True)
            ax.tick_params(direction='out', length=3, width=.7)
            letter = chr(97 + index) if index < 26 else str(index + 1)
            ax.set_title(f'({letter}) $n={n}$', loc='left', pad=7)
        for index in range(len(widths), axes.size):
            fig.delaxes(axes.flat[index])
        for row in range(row_count):
            row_widths = widths[row * columns:(row + 1) * columns]
            row_points = [p for p in points if p['n'] in row_widths]
            lower = min(0, min(p['mean'] - (p['sd'] or 0) for p in row_points))
            upper = max(0, max(p['mean'] + (p['sd'] or 0) for p in row_points))
            padding = max((upper - lower) * .04, .01)
            axes[row, 0].set_ylim(lower - padding, upper + padding)
            axes[row, 0].set_ylabel(r'$\bar{\eta}$')
            axes[row, len(row_widths) // 2].set_xlabel(r'Batch size $g$')
        fig.legend([legend[m] for m in methods], [METHODS[m][0] for m in methods],
                   loc='upper center', bbox_to_anchor=(.53, .997), ncol=min(len(methods), 2 * columns),
                   frameon=False, handlelength=2.25, columnspacing=1.1)
        fig.subplots_adjust(left=max(.105, .75 / figure_width), right=.98,
                            bottom=.18 if row_count == 1 else .12,
                            top=.87 if row_count > 1 else .76, hspace=.55, wspace=.22)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('analysis', type=Path)
    args = parser.parse_args()
    report = json.loads((args.analysis / 'verification.json').read_bytes())
    if not report['complete']:
        raise ValueError('Incomplete analysis')
    with (args.analysis / 'summary.csv').open(encoding='utf-8', newline='') as source:
        rows = list(csv.DictReader(source))
    fig = draw(rows)
    try:
        figure_dir = Path(__file__).resolve().parents[2] / 'doc' / 'figures'
        figure_dir.mkdir(parents=True, exist_ok=True)
        with plt.rc_context(STYLE):
            fig.savefig(figure_dir / 'random_batches_reduction_vs_group_size.pdf', facecolor='white', backend='pgf')
    finally:
        plt.close(fig)


if __name__ == '__main__':
    main()
