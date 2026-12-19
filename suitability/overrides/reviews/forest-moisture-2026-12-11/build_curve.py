"""Plot pending review choices, reading all analytical anchors from CSV/config."""
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'workflows'))
from t4_synthesis import profiles


def build():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    candidate = json.loads((HERE.parent.parent / 'candidates/forest_restoration__native_forest_woodland__climate_fallback_v1.json').read_text())
    profiles.validate_candidate(candidate)
    choices = list(csv.DictReader((HERE / 'review-choices.csv').open()))
    reference = candidate['profile']['score']['children'][0]
    recommended = next(r for r in choices if r['id'] == 'recommended')
    assert float(recommended['x20']) == reference['x20'] and float(recommended['x80']) == reference['x80']
    xs = [i / 400 for i in range(281)]  # Display grid, not a scientific bound.
    points = []
    colors = ['#116b55', '#527aa5', '#b96532', '#727982']
    with plt.rc_context({'svg.hashsalt': candidate['id'], 'svg.fonttype': 'none', 'font.size': 10}):
        fig, ax = plt.subplots(figsize=(9, 5.8))
        for choice, color in zip(choices, colors):
            lo, hi = float(choice['x20']), float(choice['x80'])
            ys = [profiles.smooth('log_logistic', lo, hi, x) for x in xs]
            points.extend(dict(choice=choice['id'], ai=x, moisture_support=y) for x, y in zip(xs, ys))
            ax.plot(xs, ys, label=choice['label'], color=color,
                    linewidth=2.8 if choice['id']=='recommended' else 1.5,
                    linestyle='-' if choice['id']=='recommended' else '--')
        for x, y in [(reference['x20'], .2), (reference['x80'], .8)]:
            ax.scatter(x, y, color=colors[0], zorder=5)
            ax.annotate(f'Authored anchor ({x:.2f}, {y:.2f})', (x, y),
                        xytext=(12, -22), textcoords='offset points', fontsize=9)
        ax.set(xlim=(0, .7), ylim=(0, 1.02), xlabel='Annual AI = precipitation / reference evapotranspiration',
               ylabel='Moisture support (not success probability)',
               title='Native forest and woodland restoration: pending moisture convention')
        ax.grid(alpha=.18)
        ax.legend(loc='lower right', frameon=False, fontsize=9)
        fig.text(.08, .035, 'Climate-band anchors inform an analyst convention; curves are not fitted restoration responses.\n'
                 'Sensitivity lines are not confidence intervals. Ecosystem safeguards remain independent.', fontsize=9)
        fig.tight_layout(rect=(0, .09, 1, 1))
        fig.savefig(HERE / 'moisture-curve.svg', metadata={'Date': None})
        svg = HERE / 'moisture-curve.svg'
        svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines()) + '\n')
        fig.savefig(HERE / 'moisture-curve.png', dpi=150)
        plt.close(fig)
    with (HERE / 'curve-values.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['choice', 'ai', 'moisture_support'], lineterminator='\n')
        writer.writeheader()
        writer.writerows(points)
    print(f'{len(points)} plotted values; candidate remains pending/inactive')


if __name__ == '__main__':
    build()
