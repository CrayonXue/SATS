"""Plot streaming statistics with the paper's layout, fonts and colors.

Batch sizes, gate controls and per-component bins come from the analysis outputs.
Gate distributions use grouped bars. Blank sample_sd values omit error bars.
Only PDF is saved, to doc/figures/stream_equal_budget_reduction_vs_group_size.pdf.
"""
import argparse
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Patch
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
COLORS = ['#e4c3c3', '#d2a3b0', '#c086a0', '#ac7298',
          '#945f8c', '#784d7b', '#5d3e66', '#42304f']
COMPONENTS = {'transform_mcx': 'Transformation', 'cover_mcx': 'Cover'}


def decorate(ax):
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.spines[['top', 'right']].set_visible(False)
    ax.grid(axis='y', color='#DADADA', linewidth=.55)
    ax.set_axisbelow(True)
    ax.tick_params(direction='out', length=3, width=.7)


def draw(rows, frequencies, distribution):
    """Create a figure from analysis data; the caller saves and closes it."""
    if not rows or not frequencies:
        raise ValueError('Empty streaming analysis')
    rows = sorted(rows, key=lambda r: int(r['g']))
    groups = [int(r['g']) for r in rows]
    means = [float(r['mean']) for r in rows]
    deviations = [float(r['sample_sd']) if r['sample_sd'] not in ('', None) else None for r in rows]
    errors = [v if v is not None else float('nan') for v in deviations] if any(v is not None for v in deviations) else None
    components = [c for c in COMPONENTS if any(r['component'] == c for r in frequencies)]
    if any(r['component'] not in COMPONENTS for r in frequencies):
        raise ValueError('Unknown gate component')
    if {int(r['g']) for r in frequencies} != {distribution['group_size']}:
        raise ValueError('Mixed gate-distribution batch sizes')
    with plt.rc_context(STYLE):
        fig = plt.figure(figsize=(7.2, 3.05))
        axes = [fig.add_axes((.095, .22, .245, .65))]
        for index in range(len(components)):
            position = (.445, .22, .25 if len(components) == 2 else .545, .65) if index == 0 else (.72, .22, .27, .65)
            axes.append(fig.add_axes(position, sharey=axes[1] if index else None))
        ax = axes[0]
        curve = ax.errorbar(groups, means, yerr=errors, label='SATS(Merge)',
                            color='#D55E00', linestyle='-', marker='s', linewidth=1.4,
                            markersize=4, capsize=2.5, elinewidth=.8, capthick=.8)
        if len(groups) > 1:
            ax.set_xscale('log', base=2)
            ax.xaxis.set_minor_locator(NullLocator())
            padding = (groups[-1] / groups[0]) ** .055
            ax.set_xlim(groups[0] / padding, groups[-1] * padding)
        else:
            ax.set_xlim(groups[0] * .85, groups[0] * 1.15)
        ax.set_xticks(groups, [str(g) for g in groups])
        # Separate labels for nearby batch sizes on the logarithmic axis.
        labels = ax.get_xticklabels()
        for index, (left, right) in enumerate(zip(groups, groups[1:])):
            if right / left < 1.5:
                labels[index].set_horizontalalignment('right')
                labels[index + 1].set_horizontalalignment('left')
        lower = min(mean - (sd or 0) for mean, sd in zip(means, deviations))
        upper = max(mean + (sd or 0) for mean, sd in zip(means, deviations))
        padding = max(.01, (upper - lower) * .04)
        ticks = MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10]).tick_values(lower - padding, upper + padding)
        ax.set_ylim(ticks[0], ticks[-1])
        ax.set_yticks(ticks)
        decorate(ax)
        ax.set_xlabel(r'Batch size $g$')
        ax.set_ylabel(r'$\bar{\eta}$')
        ax.set_title('(a) Reduction', loc='left', pad=7)
        ax.legend(handles=[curve], loc='lower left', frameon=False,
                  handlelength=1.6, borderaxespad=.3)
        for index, component in enumerate(components, 1):
            ax = axes[index]
            arities = sorted({int(r['controls']) for r in frequencies if r['component'] == component})
            edges = distribution['bins'][component] + [float('inf')]
            bin_labels = [rf'$\geq${lo:,}' if hi == float('inf') else f'{lo:,}' if hi == lo + 1 else f'{lo:,}-{hi-1:,}'
                          for lo, hi in zip(edges, edges[1:])]
            count = len(bin_labels)
            palette = (COLORS if count == len(COLORS) else
                       [LinearSegmentedColormap.from_list('gate_counts', COLORS)(j / max(1, count - 1))
                        for j in range(count)])
            width = .78 / count
            for j, (lo, hi, color) in enumerate(zip(edges, edges[1:], palette)):
                proportions = []
                for k in arities:
                    selected = [r for r in frequencies if r['component'] == component and int(r['controls']) == k]
                    total = sum(int(r['groups']) for r in selected)
                    if total <= 0:
                        raise ValueError('Empty gate distribution')
                    proportions.append(sum(int(r['groups']) for r in selected if lo <= int(r['gates']) < hi) / total)
                xs = [position - .39 + (j + .5) * width for position in range(len(arities))]
                ax.bar(xs, proportions, width=.95 * width, color=color, linewidth=0, zorder=3)
            ax.set_xlim(-.5, len(arities) - .5)
            ax.set_ylim(0, 1)
            ax.set_yticks([j / 5 for j in range(6)])
            decorate(ax)
            ax.set_xticks(range(len(arities)), [rf'$\mathrm{{C}}^{{{k}}}X$' for k in arities])
            ax.set_xticks([j + .5 for j in range(len(arities) - 1)], minor=True)
            ax.grid(axis='x', which='minor', linestyle='--', color='#999999', linewidth=.55, alpha=.65)
            ax.tick_params(axis='x', which='minor', length=0)
            ax.set_xlabel('Gate type')
            if index == 1:
                ax.set_ylabel('Percentage of batches')
            else:
                ax.tick_params(axis='y', labelleft=False)
            ax.set_title(f'({chr(97+index)}) {COMPONENTS[component]}', loc='left', pad=7)
            handles = [Patch(facecolor=color, edgecolor='none', label=label)
                       for color, label in zip(palette, bin_labels)]
            ax.legend(handles=handles, title='Gates/batch', loc='upper center',
                      bbox_to_anchor=(.5, .985), ncol=2, columnspacing=.6,
                      borderaxespad=0, title_fontsize=8, labelspacing=.15,
                      handlelength=.85, handletextpad=.35, borderpad=.3,
                      frameon=True, facecolor='white', edgecolor='#DDDDDD', framealpha=.97)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('analysis', type=Path)
    args = parser.parse_args()
    report = json.loads((args.analysis / 'verification.json').read_bytes())
    if not report['complete']:
        raise ValueError('Incomplete analysis')
    with (args.analysis / 'summary.csv').open(encoding='utf-8', newline='') as file:
        rows = list(csv.DictReader(file))
    with (args.analysis / 'gate_frequencies.csv').open(encoding='utf-8', newline='') as file:
        frequencies = list(csv.DictReader(file))
    fig = draw(rows, frequencies, report['gate_distribution'])
    try:
        figure_dir = Path(__file__).resolve().parents[2] / 'doc' / 'figures'
        figure_dir.mkdir(parents=True, exist_ok=True)
        with plt.rc_context(STYLE):
            fig.savefig(figure_dir / 'stream_equal_budget_reduction_vs_group_size.pdf', facecolor='white', backend='pgf')
    finally:
        plt.close(fig)


if __name__ == '__main__':
    main()
