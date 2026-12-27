import { useSystemStatus } from '../context/SystemStatusContext';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { formatPercent } from '../lib/format';
import type { ClassScore, CrossValidationFold, ModelInfo, ModelMetrics } from '../lib/types';
import { ErrorPanel } from '../components/Feedback';

const MODEL_ORDER = ['logistic_regression', 'random_forest', 'neural_network'];

const MODEL_LABELS: Record<string, string> = {
  logistic_regression: 'Logistic regression',
  random_forest: 'Random forest',
  neural_network: 'Neural network',
};

const MODEL_NOTES: Record<string, string> = {
  logistic_regression: 'Linear baseline',
  random_forest: 'Tree ensemble baseline',
  neural_network: 'Live predictor, 4 hidden layers',
};

const FEATURE_HELP: Record<string, string> = {
  score_pct: 'Overall quiz score, from 0 to 100%.',
  weighted_score: 'Score with easy = 1, medium = 2, hard = 3.',
  easy_accuracy: 'Share of easy questions answered correctly.',
  medium_accuracy: 'Share of medium questions answered correctly.',
  hard_accuracy: 'Share of hard questions answered correctly.',
  missed_easy: 'How many easy questions were missed.',
  avg_time_sec: 'Average seconds per question, timed on the server.',
};

const CHART_IMAGES = [
  {
    src: '/model-charts/01_class_distribution.png',
    title: 'Class distribution',
    caption: '01_class_distribution.png — Attempts per class in the main dataset.',
  },
  {
    src: '/model-charts/02_model_comparison.png',
    title: 'Model comparison',
    caption: '02_model_comparison.png — Test accuracy and macro F1 for each model.',
  },
  {
    src: '/model-charts/03_cross_validation.png',
    title: 'Cross-validation',
    caption: '03_cross_validation.png — Five-fold mean ± standard deviation for accuracy and macro F1.',
  },
  {
    src: '/model-charts/04_confusion_matrices.png',
    title: 'Confusion matrices',
    caption: '04_confusion_matrices.png — Rows are true classes and columns are predicted classes.',
  },
  {
    src: '/model-charts/05_neural_network_per_class.png',
    title: 'Neural network per class',
    caption: '05_neural_network_per_class.png — Precision, recall, and F1 for each class.',
  },
  {
    src: '/model-charts/06_ablation.png',
    title: 'Ablation',
    caption: '06_ablation.png — Neural network accuracy with different feature sets.',
  },
];

function pct(value?: number | null, digits = 2): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—';
  return formatPercent(value * 100, digits);
}

function meanStd(mean?: number | null, std?: number | null): string {
  if (typeof mean !== 'number' || !Number.isFinite(mean)) return '—';
  const base = pct(mean);
  if (typeof std !== 'number' || !Number.isFinite(std)) return base;
  return `${base} ± ${(std * 100).toFixed(2)}%`;
}

function count(value?: number | null): string {
  return typeof value === 'number' && Number.isFinite(value)
    ? value.toLocaleString()
    : '—';
}

function isClassScore(value: unknown): value is ClassScore {
  return (
    typeof value === 'object' &&
    value !== null &&
    'precision' in value &&
    'recall' in value &&
    'f1-score' in value &&
    'support' in value
  );
}

function modelLabel(key?: string | null): string {
  if (!key) return '—';
  if (MODEL_LABELS[key]) return MODEL_LABELS[key];
  return key.replace(/_/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function Stat({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note: string;
}) {
  return (
    <div className="model-stat rounded-[18px] border border-line bg-white px-[22px] py-5 shadow-soft">
      <span className="model-stat__label block font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">
        {label}
      </span>
      <strong className="model-stat__value mt-2 block font-display text-[clamp(1.25rem,2.4vw,2.25rem)] font-bold tracking-[-0.035em] text-ink tabular-nums">
        {value}
      </strong>
      <span className="model-stat__note mt-2 block text-[12.5px] leading-[1.45] text-muted">
        {note}
      </span>
    </div>
  );
}

function Section({
  title,
  aside,
  children,
  id,
}: {
  title: string;
  aside?: string;
  children: React.ReactNode;
  id: string;
}) {
  return (
    <section aria-labelledby={id}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
        <h2 id={id} className="text-[clamp(1.28rem,2.2vw,1.55rem)] font-display font-bold tracking-[-0.024em] text-ink">
          {title}
        </h2>
        {aside ? (
          <span className="model-section__aside font-mono text-[10.5px] font-medium tracking-[0.02em] text-muted">
            {aside}
          </span>
        ) : null}
      </div>
      {children}
    </section>
  );
}

function ModelSummaryStats({
  accuracy,
  macroF1,
  cv,
}: {
  accuracy?: number | null;
  macroF1?: number | null;
  cv?: CrossValidationFold | null;
}) {
  return (
    <div className="grid gap-3.5 md:grid-cols-2">
      <Stat label="Test accuracy" value={pct(accuracy)} note="Share of held-out attempts classified correctly." />
      <Stat label="Test macro F1" value={pct(macroF1)} note="Unweighted mean F1 across the three classes." />
      <Stat
        label="5-fold CV accuracy"
        value={meanStd(cv?.accuracy_mean, cv?.accuracy_std)}
        note="Mean ± standard deviation over five stratified folds."
      />
      <Stat
        label="5-fold CV macro F1"
        value={meanStd(cv?.macro_f1_mean, cv?.macro_f1_std)}
        note="Mean ± standard deviation over five stratified folds."
      />
    </div>
  );
}

function ClassReportTable({ report }: { report?: Record<string, unknown> }) {
  const labels =
    report && typeof report === 'object'
      ? Object.keys(report).filter(
          (key) => key !== 'macro avg' && key !== 'weighted avg',
        )
      : [];
  if (labels.length === 0) return <p className="text-[13.5px] text-muted">No class report saved.</p>;

  return (
    <div className="overflow-x-auto rounded-xl border border-line-soft">
      <table className="metric-table w-full border-collapse text-[13.5px]">
        <thead>
          <tr>
            <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-left font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
              Class
            </th>
            <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-right font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
              Precision
            </th>
            <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-right font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
              Recall
            </th>
            <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-right font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
              F1
            </th>
            <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-right font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
              Support
            </th>
          </tr>
        </thead>
        <tbody>
          {labels.map((label) => {
            const score = isClassScore(report?.[label]) ? report?.[label] : null;
            if (!score) return null;
            return (
              <tr key={label}>
                <td className="border-b border-line-soft px-3 py-2.5 text-left font-semibold text-ink">{label}</td>
                <td className="border-b border-line-soft px-3 py-2.5 text-right tabular-nums text-ink-2">{pct(score.precision)}</td>
                <td className="border-b border-line-soft px-3 py-2.5 text-right tabular-nums text-ink-2">{pct(score.recall)}</td>
                <td className="border-b border-line-soft px-3 py-2.5 text-right tabular-nums text-ink-2">{pct(score['f1-score'])}</td>
                <td className="border-b border-line-soft px-3 py-2.5 text-right tabular-nums text-ink-2">{count(score.support)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ConfusionMatrixTable({ matrix, labels }: { matrix?: number[][]; labels: string[] }) {
  if (!matrix || matrix.length !== labels.length || matrix.some((row) => row.length !== labels.length)) {
    return <p className="text-[13.5px] text-muted">No confusion matrix saved.</p>;
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-line-soft">
      <table className="metric-table w-full border-collapse text-[13.5px]">
        <caption className="sr-only">Confusion matrix. Rows are true classes, columns are predicted classes.</caption>
        <thead>
          <tr>
            <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-left font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
              True ↓
            </th>
            {labels.map((label) => (
              <th key={label} scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-center font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, rowIndex) => (
            <tr key={labels[rowIndex]}>
              <th scope="row" className="border-b border-line-soft px-3 py-2.5 text-left font-semibold text-ink">{labels[rowIndex]}</th>
              {row.map((cell, columnIndex) => {
                const total = row.reduce((sum, value) => sum + value, 0);
                const ratio = total > 0 ? cell / total : 0;
                return (
                  <td key={columnIndex} className="border-b border-line-soft px-3 py-2.5 text-center tabular-nums text-ink-2">
                    {count(cell)}
                    <br />
                    <small className="text-muted">{(ratio * 100).toFixed(1)}%</small>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface ModelSectionProps {
  modelKey: string;
  metrics?: ModelMetrics;
  cv?: CrossValidationFold;
  labels: string[];
  isLive?: boolean;
  model?: ModelInfo;
}

function ModelSection({ modelKey, metrics, cv, labels, isLive, model }: ModelSectionProps) {
  const result = metrics ?? {};
  const report = result.report;
  const matrix = result.confusion_matrix;
  const showArchitecture = modelKey === 'neural_network' && model?.architecture;

  return (
    <Section
      id={`model-${modelKey}`}
      title={MODEL_LABELS[modelKey] ?? modelLabel(modelKey)}
      aside={MODEL_NOTES[modelKey] ?? ''}
    >
      <div className="model-section flex flex-col gap-4 rounded-[22px] border border-line bg-surface p-[clamp(20px,2.5vw,26px)] shadow-soft">
        <div className="flex flex-wrap items-center gap-2">
          {isLive ? (
            <span className="live-badge inline-flex items-center rounded-full bg-blue px-[7px] py-0.5 font-mono text-[9px] font-bold uppercase tracking-[0.08em] text-white">Live</span>
          ) : null}
          <span className="model-tag max-w-full shrink-0 rounded-full border border-line bg-paper px-2.5 py-[5px] font-mono text-[10.5px] font-semibold tracking-[0.01em] text-ink-2">
            {modelKey.replace(/_/g, ' ')}
          </span>
        </div>

        <ModelSummaryStats
          accuracy={result.accuracy}
          macroF1={result.macro_f1}
          cv={cv}
        />

        <div>
          <h3 className="mb-2 text-[13.5px] font-semibold text-ink">Class-wise performance</h3>
          <ClassReportTable report={report} />
        </div>

        <div>
          <h3 className="mb-2 text-[13.5px] font-semibold text-ink">Confusion matrix</h3>
          <ConfusionMatrixTable matrix={matrix} labels={labels} />
        </div>

        {showArchitecture ? (
          <div>
            <h3 className="mb-2 text-[13.5px] font-semibold text-ink">Neural network architecture</h3>
            <dl className="model-facts grid grid-cols-2 gap-x-[18px] gap-y-3.5">
              <div>
                <dt className="text-[9.5px] font-medium uppercase tracking-[0.09em] text-muted">Input neurons</dt>
                <dd className="mt-1 text-[13.5px] font-semibold text-ink">{showArchitecture.input_units ?? model?.features?.length ?? 7}</dd>
              </div>
              <div>
                <dt className="text-[9.5px] font-medium uppercase tracking-[0.09em] text-muted">Hidden layers</dt>
                <dd className="mt-1 text-[13.5px] font-semibold text-ink">
                  {(showArchitecture.hidden_layers ?? model?.hidden_layers ?? []).join(' → ')}
                </dd>
              </div>
              <div>
                <dt className="text-[9.5px] font-medium uppercase tracking-[0.09em] text-muted">Output neurons</dt>
                <dd className="mt-1 text-[13.5px] font-semibold text-ink">{showArchitecture.output_units ?? model?.classes?.length ?? 3}</dd>
              </div>
              <div>
                <dt className="text-[9.5px] font-medium uppercase tracking-[0.09em] text-muted">Hidden activation</dt>
                <dd className="mt-1 text-[13.5px] font-semibold text-ink">{showArchitecture.hidden_activation ?? 'sigmoid'}</dd>
              </div>
              <div>
                <dt className="text-[9.5px] font-medium uppercase tracking-[0.09em] text-muted">Output activation</dt>
                <dd className="mt-1 text-[13.5px] font-semibold text-ink">{showArchitecture.output_activation ?? 'softmax'}</dd>
              </div>
              <div>
                <dt className="text-[9.5px] font-medium uppercase tracking-[0.09em] text-muted">Optimizer</dt>
                <dd className="mt-1 text-[13.5px] font-semibold text-ink">{showArchitecture.optimizer ?? 'adam'}</dd>
              </div>
            </dl>
          </div>
        ) : null}
      </div>
    </Section>
  );
}

function ModelComparison({ modelKeys, results, cvResults }: { modelKeys: string[]; results: Record<string, ModelMetrics>; cvResults: Record<string, CrossValidationFold> }) {
  if (modelKeys.length === 0) return null;

  return (
    <Section
      id="model-comparison"
      title="Model comparison"
      aside="Same split, same features"
    >
      <div className="overflow-x-auto rounded-xl border border-line-soft">
        <table className="metric-table w-full border-collapse text-[13.5px] min-w-[560px]">
          <thead>
            <tr>
              <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-left font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
                Model
              </th>
              <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-right font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
                Test accuracy
              </th>
              <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-right font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
                Test macro F1
              </th>
              <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-right font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
                CV accuracy
              </th>
              <th scope="col" className="border-b border-line bg-[#f7f9fc] px-3 py-2.5 text-right font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted">
                CV macro F1
              </th>
            </tr>
          </thead>
          <tbody>
            {modelKeys.map((key) => {
              const result = results[key];
              const cv = cvResults[key];
              return (
                <tr key={key}>
                  <td className="border-b border-line-soft px-3 py-2.5 text-left font-semibold text-ink">
                    {modelLabel(key)}
                  </td>
                  <td className="border-b border-line-soft px-3 py-2.5 text-right tabular-nums text-ink-2">{pct(result?.accuracy)}</td>
                  <td className="border-b border-line-soft px-3 py-2.5 text-right tabular-nums text-ink-2">{pct(result?.macro_f1)}</td>
                  <td className="border-b border-line-soft px-3 py-2.5 text-right tabular-nums text-ink-2">{meanStd(cv?.accuracy_mean, cv?.accuracy_std)}</td>
                  <td className="border-b border-line-soft px-3 py-2.5 text-right tabular-nums text-ink-2">{meanStd(cv?.macro_f1_mean, cv?.macro_f1_std)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Section>
  );
}

function ModelCharts() {
  return (
    <Section id="model-charts" title="Model charts">
      <p className="mb-4 text-[13.5px] text-muted">Charts generated by Python from the saved metrics.</p>
      <div className="grid gap-4 md:grid-cols-2">
        {CHART_IMAGES.map((image) => (
          <figure key={image.src} className="min-w-0 overflow-hidden rounded-xl border border-line-soft bg-white p-3 shadow-soft">
            <img src={image.src} alt={image.title} className="w-full rounded-lg" />
            <figcaption className="mt-2 text-[13px] text-muted">{image.caption}</figcaption>
          </figure>
        ))}
      </div>
    </Section>
  );
}

function ModelSkeleton() {
  return (
    <div className="model-report flex min-w-0 flex-col gap-5 max-[680px]:gap-4">
      <div className="page-head mb-0.5">
        <span className="greeting">Model report</span>
        <h1>How the models score you.</h1>
        <p className="lede">Architecture, held-out test scores, class-by-class accuracy, cross-validation, ablation, and charts in one place.</p>
      </div>
      <div className="h-5" />
      <div className="grid gap-3.5 md:grid-cols-3">
        {[0, 1, 2].map((item) => (
          <div key={item} className="h-32 rounded-[18px] border border-line bg-white p-5 shadow-soft" />
        ))}
      </div>
      <div className="h-5" />
      <div className="grid gap-5 md:grid-cols-2">
        {[0, 1].map((item) => (
          <div key={item} className="h-96 rounded-[22px] border border-line bg-white p-5 shadow-soft" />
        ))}
      </div>
    </div>
  );
}

export default function ModelPage() {
  useDocumentTitle('Model report — Quizbench');
  const { status, model, refresh } = useSystemStatus();

  if (!model && status === 'checking') {
    return <ModelSkeleton />;
  }

  if (!model) {
    return (
      <div className="model-report flex min-w-0 flex-col gap-5 max-[680px]:gap-4">
        <header className="page-head page-head--compact mb-0.5">
          <h1>Model report</h1>
          <p className="lede">The model report is not available right now.</p>
        </header>
        <ErrorPanel
          title="Model report is not available"
          message="Try again in a moment."
          onRetry={refresh}
        />
      </div>
    );
  }

  const metrics = model.test_metrics;
  const results = metrics?.results ?? {};
  const selectedKey = metrics?.selected_model ?? model.model_name ?? 'neural_network';
  const selected = results[selectedKey] ?? results.neural_network;
  const labels =
    selected?.labels && selected.labels.length > 0
      ? selected.labels
      : model.classes && model.classes.length > 0
        ? model.classes
        : ['Fail', 'Average', 'Top'];

  const modelKeys = [
    ...MODEL_ORDER.filter((key) => Object.prototype.hasOwnProperty.call(results, key)),
    ...Object.keys(results).filter((key) => !MODEL_ORDER.includes(key)),
  ];

  const cvResults = model.cross_validation?.results ?? {};

  return (
    <div className="model-report flex min-w-0 flex-col gap-5 max-[680px]:gap-4">
      <header className="page-head page-head--compact mb-0.5">
        <p className="greeting">Model report</p>
        <h1>How the models score you.</h1>
        <p className="lede">
          Architecture, held-out test scores, class-by-class accuracy, cross-validation, ablation, and
          charts in one place.
        </p>
      </header>

      <section aria-labelledby="model-glance-title">
        <div className="mb-4 flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
          <h2 id="model-glance-title" className="text-[clamp(1.28rem,2.2vw,1.55rem)] font-display font-bold tracking-[-0.024em] text-ink">
            At a glance
          </h2>
          {model.training?.test_size ? (
            <span className="model-section__aside font-mono text-[10.5px] font-medium tracking-[0.02em] text-muted">
              Test set: {count(model.training.test_size)} held-out attempts
            </span>
          ) : null}
        </div>
        <div className="grid gap-3.5 md:grid-cols-3">
          <Stat
            label="Live model test accuracy"
            value={pct(selected?.accuracy)}
            note="Share of held-out attempts classified correctly."
          />
          <Stat
            label="Live model macro F1"
            value={pct(selected?.macro_f1)}
            note="Unweighted mean F1 across the three classes."
          />
          <Stat
            label="Live model 5-fold CV accuracy"
            value={meanStd(cvResults[selectedKey]?.accuracy_mean, cvResults[selectedKey]?.accuracy_std)}
            note="Mean ± standard deviation over five stratified folds."
          />
        </div>
      </section>

      {modelKeys.map((key) => (
        <ModelSection
          key={key}
          modelKey={key}
          metrics={results[key]}
          cv={cvResults[key]}
          labels={labels}
          isLive={key === 'neural_network'}
          model={model}
        />
      ))}

      <ModelCharts />

      <Section id="features-title" title="What the model reads">
        <ul className="feature-list m-0 flex list-none flex-col p-0">
          {(model.features && model.features.length > 0 ? model.features : Object.keys(FEATURE_HELP)).map((key, index) => (
            <li key={key} className="grid grid-cols-[26px_minmax(0,1fr)] items-start gap-2.5 border-b border-line-soft py-2.5 first:pt-0 last:border-b-0 last:pb-0">
              <span className="feature-list__num pt-[3px] font-mono text-[10px] font-semibold text-muted">{String(index + 1).padStart(2, '0')}</span>
              <span className="feature-list__body flex min-w-0 flex-col gap-0.5">
                <code className="font-mono text-[12px] font-semibold text-blue-strong">{key}</code>
                <span className="text-[13px] leading-[1.45] text-ink-2">{FEATURE_HELP[key] ?? 'Attempt feature used by the model.'}</span>
              </span>
            </li>
          ))}
        </ul>
      </Section>

      {modelKeys.length > 0 ? (
        <ModelComparison modelKeys={modelKeys} results={results} cvResults={cvResults} />
      ) : null}
    </div>
  );
}
