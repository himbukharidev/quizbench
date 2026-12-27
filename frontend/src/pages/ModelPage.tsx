import { Fragment } from 'react';
import { AlertIcon, NetworkIcon } from '../components/Icons';
import { ErrorPanel, LineSkeleton } from '../components/Feedback';
import { useSystemStatus } from '../context/SystemStatusContext';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { classTone, formatPercent } from '../lib/format';
import type { AblationResult, ClassScore, ModelInfo } from '../lib/types';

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

const ABLATION_ORDER = ['all_features', 'without_avg_time_sec', 'score_pct_only'];

const ABLATION_LABELS: Record<string, string> = {
  all_features: 'All 7 features',
  without_avg_time_sec: 'Without avg time',
  score_pct_only: 'Score % only',
};

const BENCHMARK_TITLES: Record<string, string> = {
  uci_student_performance: 'UCI Student Performance',
  oulad: 'OULAD',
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

const PAGE_ROOT = 'model-report flex min-w-0 flex-col gap-5 max-[680px]:gap-4';

const PAGE_HEAD = 'page-head page-head--compact mb-0.5';

const SECTION_ASIDE = 'model-section__aside font-mono text-[10.5px] font-medium tracking-[0.02em] text-muted';

const STATS_GRID = 'model-stats grid grid-cols-3 gap-3.5 max-[680px]:grid-cols-1 max-[680px]:gap-2.5';

const STAT_BASE =
  'model-stat min-w-0 rounded-[18px] border-x border-b border-t-[3px] border-x-line border-b-line px-[22px] py-5 shadow-soft max-[1180px]:p-4 max-[680px]:grid max-[680px]:grid-cols-[minmax(0,1fr)_auto] max-[680px]:items-baseline max-[680px]:gap-x-3 max-[680px]:px-[18px] max-[680px]:py-4 max-[520px]:grid-cols-1';

const STAT_LABEL =
  'model-stat__label block font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-muted max-[680px]:col-span-full';

const STAT_VALUE =
  'model-stat__value mt-2 block font-display text-[clamp(1.25rem,2.4vw,2.25rem)] leading-[1.08] font-bold tracking-[-0.035em] whitespace-nowrap text-ink tabular-nums max-[1180px]:text-[clamp(1.2rem,2.2vw,1.65rem)] max-[680px]:mt-1.5 max-[680px]:text-[1.9rem]';

const STAT_NOTE =
  'model-stat__note mt-2 block text-[12.5px] leading-[1.45] text-muted max-[680px]:mt-0 max-[680px]:text-right max-[680px]:text-[12px] max-[520px]:mt-1.5 max-[520px]:text-left';

const STAT_TONES: Record<'blue' | 'green' | 'orange', string> = {
  blue: 'border-t-blue [background-image:linear-gradient(150deg,#ffffff_48%,#e9edff_145%)]',
  green: 'border-t-green [background-image:linear-gradient(150deg,#ffffff_48%,#def6ed_145%)]',
  orange: 'border-t-[#e8551e] [background-image:linear-gradient(150deg,#ffffff_48%,#ffede4_145%)]',
};

const CAVEAT =
  'model-caveat flex items-start gap-3 rounded-2xl border border-[#e7cf97] bg-amber-soft px-4 py-3.5 text-[13.5px] leading-[1.55] text-[#5b3a06] max-[520px]:px-3.5 max-[520px]:py-[13px]';

const GRID = 'grid grid-cols-1 items-stretch gap-5';
const GRID_ARCH = `${GRID} min-[1241px]:grid-cols-[minmax(0,0.96fr)_minmax(0,1.14fr)]`;
const GRID_EQUAL = `${GRID} min-[1241px]:grid-cols-2`;

const CARD_BASE =
  'model-card flex min-w-0 flex-col rounded-[22px] p-[clamp(20px,2.5vw,26px)] max-[520px]:rounded-[18px] max-[520px]:p-[18px]';
const CARD = `${CARD_BASE} border border-line bg-surface shadow-soft`;
const CARD_INK = `${CARD_BASE} model-card--ink relative overflow-hidden border border-x-white/10 border-b-white/10 border-t-4 border-t-blue bg-ink text-[#eaf0f7] shadow-[0_24px_44px_-30px_rgba(11,27,43,0.7)]`;

const CARD_HEAD = 'model-card__head mb-4 flex flex-wrap items-start justify-between gap-x-3 gap-y-2';
const CARD_HEAD_TEXT = 'min-w-0';

const EYEBROW_BASE =
  'model-card__eyebrow mb-1 inline-flex items-center gap-[7px] font-mono text-[10px] leading-[1.3] font-semibold uppercase tracking-[0.11em]';
const EYEBROW = `${EYEBROW_BASE} text-blue-strong`;
const EYEBROW_INK = `${EYEBROW_BASE} mb-2.5 text-[#93b4ff]`;

const CARD_TITLE =
  'font-display text-[clamp(1.28rem,2.2vw,1.55rem)] leading-[1.15] tracking-[-0.024em] text-ink';
const CARD_TITLE_INK =
  'mt-0.5 font-display text-[clamp(1.85rem,2.8vw,2.25rem)] leading-[1.15] tracking-[-0.035em] text-white';

const CARD_SUB = 'model-card__sub mt-[7px] max-w-[42ch] text-[14px] leading-[1.5] text-[#b7c6d7]';

const CARD_TAG =
  'model-tag max-w-full shrink-0 rounded-full border border-line bg-paper px-2.5 py-[5px] font-mono text-[10.5px] leading-[1.35] font-semibold tracking-[0.01em] text-ink-2';

const CARD_NOTE = 'model-card__note mt-3 text-[12.5px] leading-[1.55] text-muted';

const LAYER_FLOW = 'layer-flow mt-[22px] flex items-stretch gap-1';

const LAYER_NODE_BASE =
  'layer-node flex min-w-0 flex-1 basis-0 flex-col items-center justify-center gap-[5px] rounded-xl border px-[3px] py-2.5 text-center';
const LAYER_NODE_IN = `${LAYER_NODE_BASE} border-white/[0.14] bg-white/[0.07]`;
const LAYER_NODE_HIDDEN = `${LAYER_NODE_BASE} layer-node--hidden border-[rgba(122,146,255,0.42)] bg-[rgba(36,71,240,0.3)]`;
const LAYER_NODE_OUT = `${LAYER_NODE_BASE} layer-node--out border-[rgba(255,138,94,0.5)] bg-[rgba(255,107,53,0.22)]`;

const LAYER_NUM =
  'font-display text-[clamp(1rem,1.5vw,1.16rem)] leading-none font-bold tracking-[-0.02em] text-white tabular-nums';
const LAYER_TAG =
  'font-mono text-[8.5px] leading-none font-semibold uppercase tracking-[0.09em]';
const LAYER_TAG_MUTED = `${LAYER_TAG} text-[#a5b8cc]`;
const LAYER_TAG_OUT = `${LAYER_TAG} text-[#ffc3a8]`;
const LAYER_ARROW = 'layer-arrow flex-none self-center font-mono text-[11px] leading-none text-[#7189a2]';

const FACTS =
  'model-facts mt-5 grid grid-cols-2 gap-x-[18px] gap-y-3.5 border-t border-white/10 pt-[18px] max-[520px]:gap-x-3.5 max-[520px]:gap-y-3';
const FACT_LABEL =
  'font-mono text-[9.5px] font-medium uppercase tracking-[0.09em] text-[#8fa3b8]';
const FACT_VALUE =
  'mt-1 text-[13.5px] leading-[1.3] [font-weight:550] text-[#f1f5fa] [overflow-wrap:anywhere]';

const SAVED_MODEL =
  'model-card__file mt-[18px] border-t border-white/10 pt-3.5 text-xs leading-[1.5] text-[#8fa3b8]';
const SAVED_MODEL_CODE =
  'rounded-[5px] bg-white/[0.07] px-1.5 py-0.5 font-mono text-[11px] text-[#d6e2ef] [overflow-wrap:anywhere]';

const TABLE_SCROLL =
  'table-scroll w-full max-w-full overflow-x-auto rounded-xl border border-line-soft [-webkit-overflow-scrolling:touch]';
const TABLE_CLASS =
  'metric-table w-full border-collapse text-[13.5px] max-[520px]:text-[12.5px]';
const TABLE_LAST_ROW =
  '[&>tr:last-child>th]:border-b-0 [&>tr:last-child>td]:border-b-0';

const TH_BASE =
  'border-b border-line bg-[#f7f9fc] px-3 py-2.5 align-middle font-mono text-[9.5px] font-semibold uppercase tracking-[0.06em] text-muted tabular-nums max-[520px]:px-1.5 max-[520px]:py-[9px] max-[520px]:text-[9px] max-[520px]:tracking-[0.045em]';
const TH_FIRST = `${TH_BASE} whitespace-nowrap text-left`;
const TH_CELL = `${TH_BASE} whitespace-nowrap text-right`;

const CELL_BASE =
  'border-b border-line-soft px-3 py-2.5 align-middle tabular-nums max-[520px]:px-1.5 max-[520px]:py-[9px]';
const TD_CELL = `${CELL_BASE} whitespace-nowrap text-right`;
const ROW_HEAD = `${CELL_BASE} whitespace-nowrap text-left [font-weight:650] text-ink`;
const MODEL_HEAD = `${CELL_BASE} min-w-[150px] text-left [font-weight:650] text-ink`;

const FOOT_BASE =
  'border-t-[1.5px] border-line bg-[#f7f9fc] px-3 py-2.5 align-middle whitespace-nowrap tabular-nums text-[12.5px] max-[520px]:px-1.5 max-[520px]:py-[9px]';
const FOOT_HEAD = `${FOOT_BASE} text-left font-semibold text-ink-2`;
const FOOT_CELL = `${FOOT_BASE} text-right [font-weight:650] text-ink`;

const REPORT_TONES: Record<ReturnType<typeof classTone>, string> = {
  top: 'border-[#b9e6d3] bg-green-soft text-green-strong',
  average: 'border-[#ebd5a3] bg-amber-soft text-[#7a4800]',
  fail: 'border-[#f0c4c4] bg-red-soft text-red-strong',
  neutral: 'border-line bg-paper-2 text-ink-2',
};

const EMPTY = 'model-empty rounded-xl border border-dashed border-line-strong bg-paper px-4 py-6 text-center text-[13.5px] text-muted';

const CONFUSION_TABLE =
  'confusion-table w-full min-w-[300px] table-fixed border-separate [border-spacing:5px]';
const CONFUSION_HEAD =
  'px-0.5 py-[3px] text-center align-bottom font-mono text-[10px] font-semibold tracking-[0.04em] text-muted';
const CONFUSION_ROW_HEAD =
  'py-[3px] pl-1.5 pr-0.5 text-left font-body text-[12.5px] [font-weight:650] tracking-normal text-ink';
const CONFUSION_CORNER =
  'confusion-corner block text-left font-mono text-[9px] leading-[1.4] font-medium uppercase tracking-[0.05em] text-muted';
const CONFUSION_CELL =
  'confusion-cell flex min-h-[52px] flex-col items-center justify-center gap-[3px] rounded-[10px] px-1 py-[7px] text-center max-[520px]:min-h-[48px]';
const CONFUSION_VALUE =
  'font-display text-[1.1rem] leading-none font-bold tracking-[-0.015em] tabular-nums';
const CONFUSION_SHARE = 'font-mono text-[9.5px] leading-none tabular-nums';

const ABLATION_LIST = 'ablation-list flex flex-col gap-[18px]';
const ABLATION_HEAD =
  'ablation-row__head mb-[7px] flex flex-wrap items-baseline justify-between gap-x-2.5 gap-y-0.5';
const ABLATION_NAME = 'ablation-row__name text-[13.5px] leading-[1.3] [font-weight:650] text-ink';
const ABLATION_DELTA =
  'ablation-row__delta whitespace-nowrap font-mono text-[10.5px] leading-[1.4] font-semibold';
const ABLATION_BAR = 'ablation-bar h-2.5 overflow-hidden rounded-full bg-paper-2';
const ABLATION_FILL = 'block h-full min-w-1 rounded-full';
const ABLATION_META =
  'ablation-row__meta mt-1.5 flex flex-wrap justify-between gap-x-2.5 gap-y-0.5 text-[12px] leading-[1.4] text-muted';
const ABLATION_META_VALUE = '[font-weight:650] text-ink-2 tabular-nums';

const SCROLL_HINT =
  'model-scroll-hint mt-[-4px] mb-[9px] hidden font-mono text-[10.5px] leading-[1.4] text-muted max-[680px]:block';

const MODEL_NAME = 'model-name inline-flex flex-wrap items-center gap-[7px]';
const LIVE_BADGE =
  'live-badge inline-flex items-center rounded-full bg-blue px-[7px] py-0.5 font-mono text-[9px] leading-[1.4] font-bold uppercase tracking-[0.08em] text-white';
const MODEL_NOTE = 'mt-[3px] block text-[11.5px] leading-[1.35] font-medium text-muted';

const FEATURE_LIST = 'feature-list m-0 flex list-none flex-col p-0';
const FEATURE_ITEM =
  'grid grid-cols-[26px_minmax(0,1fr)] items-start gap-2.5 border-b border-line-soft py-2.5 first:pt-0 last:border-b-0 last:pb-0';
const FEATURE_NUM =
  'feature-list__num pt-[3px] font-mono text-[10px] leading-none font-semibold text-muted';
const FEATURE_BODY = 'feature-list__body flex min-w-0 flex-col gap-0.5';
const FEATURE_CODE =
  'font-mono text-[12px] leading-[1.4] font-semibold text-blue-strong [overflow-wrap:anywhere]';
const FEATURE_TEXT = 'text-[13px] leading-[1.45] text-ink-2';

const BENCHMARK_LIST = 'benchmark-list flex flex-col gap-3';
const BENCHMARK_BASE =
  'benchmark rounded-[14px] border-y border-r border-l-4 border-t-line border-b-line border-r-line bg-[#fbfcfe] px-4 py-3.5 max-[520px]:px-3.5 max-[520px]:py-[13px]';
const BENCHMARK_TOP = 'benchmark__top flex flex-wrap items-start justify-between gap-x-2.5 gap-y-1.5';
const BENCHMARK_TITLE =
  'font-display text-[1.05rem] leading-[1.25] [font-weight:650] tracking-[-0.015em] text-ink';
const BENCHMARK_MODEL =
  'benchmark__model shrink-0 whitespace-nowrap rounded-full bg-paper-2 px-2 py-[3px] font-mono text-[9.5px] leading-[1.4] font-semibold uppercase tracking-[0.04em] text-ink-2';
const BENCHMARK_META = 'benchmark__meta mt-1 text-[11.5px] leading-[1.45] text-muted';
const BENCHMARK_SCORES = 'benchmark__scores mt-3 flex gap-6';
const BENCHMARK_SCORE_ITEM = 'flex flex-col';
const BENCHMARK_SCORE_LABEL =
  'font-mono text-[9.5px] leading-[1.3] font-semibold uppercase tracking-[0.08em] text-muted';
const BENCHMARK_SCORE_VALUE =
  'mt-0.5 font-display text-[1.42rem] leading-[1.1] font-bold tracking-[-0.025em] text-ink tabular-nums';
const BENCHMARK_NOTE =
  'benchmark__note mt-2.5 border-t border-dashed border-line pt-[9px] text-[11.5px] leading-[1.5] text-muted';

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
  return typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString() : '—';
}

function isClassScore(value: unknown): value is ClassScore {
  return (
    typeof value === 'object' &&
    value !== null &&
    'precision' in value &&
    'recall' in value &&
    'f1-score' in value
  );
}

function modelLabel(key?: string | null): string {
  if (!key) return '—';
  if (MODEL_LABELS[key]) return MODEL_LABELS[key];
  return key.replace(/_/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function StatCard({
  label,
  value,
  note,
  tone,
}: {
  label: string;
  value: string;
  note: string;
  tone: 'blue' | 'green' | 'orange';
}) {
  return (
    <div className={`${STAT_BASE} model-stat--${tone} ${STAT_TONES[tone]}`}>
      <span className={STAT_LABEL}>{label}</span>
      <strong className={STAT_VALUE}>{value}</strong>
      <span className={STAT_NOTE}>{note}</span>
    </div>
  );
}

function ModelSkeleton() {
  return (
    <div className={PAGE_ROOT} aria-busy="true" aria-label="Loading model report">
      <div className={PAGE_HEAD}>
        <LineSkeleton width={120} height={14} />
        <div className="h-3" />
        <LineSkeleton width="52%" height={42} />
        <div className="h-3" />
        <LineSkeleton width="68%" height={14} />
      </div>
      <div className={STATS_GRID}>
        {[0, 1, 2].map((item) => (
          <div className={`${STAT_BASE} ${STAT_TONES.blue}`} key={item}>
            <LineSkeleton width="48%" height={12} />
            <div className="h-3" />
            <LineSkeleton width="64%" height={32} />
            <div className="h-2.5" />
            <LineSkeleton width="80%" height={12} />
          </div>
        ))}
      </div>
      <div className="h-5" />
      <LineSkeleton width="100%" height={280} />
      <div className="h-5" />
      <LineSkeleton width="100%" height={220} />
    </div>
  );
}

function MetricsMissing({ model }: { model: ModelInfo }) {
  const layers = model.hidden_layers?.join(', ');
  return (
    <div className={CAVEAT} role="note">
      <AlertIcon size={18} className="mt-0.5 text-[#9a5b00]" />
      <p className="min-w-0">
        <strong className="font-bold text-ink">Accuracy metrics are not loaded.</strong> The model is
        online
        {layers ? ` (layers ${layers})` : ''}, but{' '}
        <code className="rounded-[5px] bg-[rgba(11,27,43,0.08)] px-[5px] py-px font-mono text-[11.5px] [overflow-wrap:anywhere]">
          python-ai/data/classifier_metrics.json
        </code>{' '}
        was not found by the AI service. Restore that file and reload this page.
      </p>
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
    let message = 'The model report did not load. Try again in a moment.';
    if (status === 'backend_offline') {
      message = 'The backend is offline. Start Spring Boot on port 8080, then try again.';
    } else if (status === 'ai_offline') {
      message = 'The AI service is offline. Start the Python service on port 8000, then try again.';
    }
    return (
      <div className={PAGE_ROOT}>
        <header className={PAGE_HEAD}>
          <h1>Model report</h1>
          <p className="lede">How the neural network is built and how well it scores.</p>
        </header>
        <ErrorPanel title="Model report is not available" message={message} onRetry={refresh} />
      </div>
    );
  }

  const metrics = model.test_metrics;
  const results = metrics?.results ?? {};
  const selectedKey = metrics?.selected_model ?? model.model_name ?? 'neural_network';
  const selected = results[selectedKey] ?? results.neural_network;
  const report = selected?.report;
  const labels =
    selected?.labels && selected.labels.length > 0
      ? selected.labels
      : model.classes && model.classes.length > 0
        ? model.classes
        : ['Fail', 'Average', 'Top'];

  const classRows = labels.map((label) => {
    const score = report?.[label];
    return { label, score: isClassScore(score) ? score : null };
  });
  const macroAvgRaw = report?.['macro avg'];
  const macroAvg = isClassScore(macroAvgRaw) ? macroAvgRaw : null;
  const weightedAvgRaw = report?.['weighted avg'];
  const weightedAvg = isClassScore(weightedAvgRaw) ? weightedAvgRaw : null;

  const confusionMatrix =
    Array.isArray(selected?.confusion_matrix) &&
    selected.confusion_matrix.length === labels.length &&
    selected.confusion_matrix.every(
      (row) => Array.isArray(row) && row.length === labels.length,
    )
      ? selected.confusion_matrix
      : null;

  const cvResults = model.cross_validation?.results ?? {};
  const cvSelected = cvResults[selectedKey] ?? cvResults.neural_network;
  const training = model.training;
  const hiddenLayers = model.hidden_layers ?? model.architecture?.hidden_layers ?? [];
  const inputUnits = model.architecture?.input_units ?? model.features?.length ?? 7;
  const outputUnits = model.architecture?.output_units ?? model.classes?.length ?? labels.length;

  const availableModels = Object.keys(results);
  const modelKeys = [
    ...MODEL_ORDER.filter((key) => availableModels.includes(key)),
    ...availableModels.filter((key) => !MODEL_ORDER.includes(key)),
  ];

  const ablationData = model.ablation ?? {};
  const ablationKeys = [
    ...ABLATION_ORDER.filter((key) => key in ablationData),
    ...Object.keys(ablationData).filter((key) => !ABLATION_ORDER.includes(key)),
  ];
  const ablationRows = ablationKeys
    .map((key) => ({ key, ...(ablationData[key] as AblationResult) }))
    .filter((row) => typeof row.accuracy === 'number');
  const baselineAccuracy =
    typeof ablationData.all_features?.accuracy === 'number'
      ? ablationData.all_features.accuracy
      : ablationRows[0]?.accuracy;

  const featureKeys =
    model.features && model.features.length > 0 ? model.features : Object.keys(FEATURE_HELP);
  const realBenchmarks = Array.isArray(model.real_benchmarks) ? model.real_benchmarks : [];

  return (
    <div className={PAGE_ROOT}>
      <header className={PAGE_HEAD}>
        <p className="greeting">Model report</p>
        <h1>How the neural net scores you.</h1>
        <p className="lede">
          Architecture, held-out test scores, class-by-class accuracy, cross-validation, ablation, and
          real-student benchmarks in one place.
        </p>
      </header>

      {!selected && <MetricsMissing model={model} />}

      <section aria-labelledby="model-glance-title">
        <div className="section-head">
          <h2 id="model-glance-title">At a glance</h2>
          {typeof training?.test_size === 'number' && (
            <span className={SECTION_ASIDE}>
              Test set: {count(training.test_size)} held-out attempts
            </span>
          )}
        </div>
        <div className={STATS_GRID}>
          <StatCard
            label="Test accuracy"
            value={pct(selected?.accuracy)}
            note="Share of held-out attempts classified correctly."
            tone="blue"
          />
          <StatCard
            label="Macro F1"
            value={pct(selected?.macro_f1)}
            note="Unweighted mean F1 across Fail, Average, and Top."
            tone="green"
          />
          <StatCard
            label="5-fold CV accuracy"
            value={meanStd(cvSelected?.accuracy_mean, cvSelected?.accuracy_std)}
            note="Mean ± std across five stratified folds."
            tone="orange"
          />
        </div>
      </section>

      <div className={CAVEAT} role="note">
        <AlertIcon size={18} className="mt-0.5 text-[#9a5b00]" />
        <p className="min-w-0">
          <strong className="font-bold text-ink">Read the headline carefully.</strong> These test
          scores come from 6,000 simulated attempts, not real students. Real-data benchmarks at the
          bottom are lower (UCI 86.1%, OULAD 88.2%). The live app loads only the neural network.
        </p>
      </div>

      <div className={GRID_ARCH}>
        <section className={CARD_INK} aria-labelledby="arch-title">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 [background-image:linear-gradient(rgba(255,255,255,0.04)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,0.04)_1px,transparent_1px)] [background-size:26px_26px] [mask-image:linear-gradient(to_bottom,#000,transparent_86%)]"
          />
          <div className="relative flex min-w-0 flex-col">
            <div className={EYEBROW_INK}>
              <NetworkIcon size={15} />
              Live model
            </div>
            <h2 id="arch-title" className={CARD_TITLE_INK}>
              Neural network
            </h2>
            <p className={CARD_SUB}>
              A multilayer perceptron with four hidden layers and sigmoid hidden units.
            </p>

            <div
              className={LAYER_FLOW}
              role="group"
              aria-label={`Layer sizes: ${inputUnits} inputs, hidden layers ${hiddenLayers.join(
                ', ',
              )}, ${outputUnits} outputs`}
            >
              <div className={LAYER_NODE_IN}>
                <strong className={LAYER_NUM}>{inputUnits}</strong>
                <span className={LAYER_TAG_MUTED}>in</span>
              </div>
              {hiddenLayers.map((units, index) => (
                <Fragment key={`${units}-${index}`}>
                  <span className={LAYER_ARROW} aria-hidden="true">
                    →
                  </span>
                  <div className={LAYER_NODE_HIDDEN}>
                    <strong className={LAYER_NUM}>{units}</strong>
                    <span className={LAYER_TAG_MUTED}>h{index + 1}</span>
                  </div>
                </Fragment>
              ))}
              <span className={LAYER_ARROW} aria-hidden="true">
                →
              </span>
              <div className={LAYER_NODE_OUT}>
                <strong className={LAYER_NUM}>{outputUnits}</strong>
                <span className={LAYER_TAG_OUT}>out</span>
              </div>
            </div>

            <dl className={FACTS}>
              <div>
                <dt className={FACT_LABEL}>Hidden activation</dt>
                <dd className={FACT_VALUE}>{model.architecture?.hidden_activation ?? 'sigmoid'}</dd>
              </div>
              <div>
                <dt className={FACT_LABEL}>Output activation</dt>
                <dd className={FACT_VALUE}>{model.architecture?.output_activation ?? 'softmax'}</dd>
              </div>
              <div>
                <dt className={FACT_LABEL}>Optimizer</dt>
                <dd className={FACT_VALUE}>{model.architecture?.optimizer ?? 'adam'}</dd>
              </div>
              <div>
                <dt className={FACT_LABEL}>Parameters</dt>
                <dd className={FACT_VALUE}>{count(model.parameter_count)}</dd>
              </div>
              <div>
                <dt className={FACT_LABEL}>Training attempts</dt>
                <dd className={FACT_VALUE}>{count(training?.total_attempts)}</dd>
              </div>
              <div>
                <dt className={FACT_LABEL}>Train / test split</dt>
                <dd className={FACT_VALUE}>
                  {count(training?.train_size)} / {count(training?.test_size)}
                </dd>
              </div>
            </dl>
            {model.model_file && (
              <p className={SAVED_MODEL}>
                Saved model: <code className={SAVED_MODEL_CODE}>{model.model_file}</code>
              </p>
            )}
          </div>
        </section>

        <section className={CARD} aria-labelledby="class-title">
          <div className={CARD_HEAD}>
            <div className={CARD_HEAD_TEXT}>
              <p className={EYEBROW}>Test set</p>
              <h2 id="class-title" className={CARD_TITLE}>
                Class-wise performance
              </h2>
            </div>
            <span className={CARD_TAG}>{labels.length} classes</span>
          </div>

          <div className={TABLE_SCROLL} role="region" aria-label="Class-wise performance table" tabIndex={0}>
            <table className={TABLE_CLASS}>
              <thead>
                <tr>
                  <th scope="col" className={TH_FIRST}>
                    Class
                  </th>
                  <th scope="col" className={TH_CELL}>
                    Precision
                  </th>
                  <th scope="col" className={TH_CELL}>
                    Recall
                  </th>
                  <th scope="col" className={TH_CELL}>
                    F1
                  </th>
                  <th scope="col" className={TH_CELL}>
                    Support
                  </th>
                </tr>
              </thead>
              <tbody className={TABLE_LAST_ROW}>
                {classRows.map(({ label, score }) => (
                  <tr key={label}>
                    <th scope="row" className={ROW_HEAD}>
                      <span
                        className={`report-class inline-flex items-center rounded-full border px-[9px] py-[3px] text-[12px] leading-[1.3] font-bold ${REPORT_TONES[classTone(label)]}`}
                      >
                        {label}
                      </span>
                    </th>
                    <td className={`${TD_CELL} text-ink-2`}>{pct(score?.precision)}</td>
                    <td className={`${TD_CELL} text-ink-2`}>{pct(score?.recall)}</td>
                    <td className={`${TD_CELL} text-ink-2`}>{pct(score?.['f1-score'])}</td>
                    <td className={`${TD_CELL} text-ink-2`}>{count(score?.support)}</td>
                  </tr>
                ))}
              </tbody>
              {(macroAvg || weightedAvg) && (
                <tfoot>
                  {macroAvg && (
                    <tr>
                      <th scope="row" className={FOOT_HEAD}>
                        Macro avg
                      </th>
                      <td className={FOOT_CELL}>{pct(macroAvg.precision)}</td>
                      <td className={FOOT_CELL}>{pct(macroAvg.recall)}</td>
                      <td className={FOOT_CELL}>{pct(macroAvg['f1-score'])}</td>
                      <td className={FOOT_CELL}>{count(macroAvg.support)}</td>
                    </tr>
                  )}
                  {weightedAvg && (
                    <tr>
                      <th scope="row" className={FOOT_HEAD}>
                        Weighted avg
                      </th>
                      <td className={FOOT_CELL}>{pct(weightedAvg.precision)}</td>
                      <td className={FOOT_CELL}>{pct(weightedAvg.recall)}</td>
                      <td className={FOOT_CELL}>{pct(weightedAvg['f1-score'])}</td>
                      <td className={FOOT_CELL}>{count(weightedAvg.support)}</td>
                    </tr>
                  )}
                </tfoot>
              )}
            </table>
          </div>
          <p className={CARD_NOTE}>
            Precision: of attempts predicted as a class, how many were right. Recall: of true attempts
            in a class, how many were found. Support: test attempts in that class.
          </p>
        </section>
      </div>

      <div className={GRID_EQUAL}>
        <section className={CARD} aria-labelledby="confusion-title">
          <div className={CARD_HEAD}>
            <div className={CARD_HEAD_TEXT}>
              <p className={EYEBROW}>Error map</p>
              <h2 id="confusion-title" className={CARD_TITLE}>
                Confusion matrix
              </h2>
            </div>
            <span className={CARD_TAG}>{count(training?.test_size)} attempts</span>
          </div>

          {confusionMatrix ? (
            <div className={TABLE_SCROLL} role="region" aria-label="Confusion matrix table" tabIndex={0}>
              <table className={CONFUSION_TABLE}>
                <caption className="sr-only">
                  Confusion matrix on the test set: rows are true classes and columns are predicted
                  classes.
                </caption>
                <thead>
                  <tr>
                    <th scope="col" className={`${CONFUSION_HEAD} w-[68px]`}>
                      <span className={CONFUSION_CORNER}>
                        True ↓
                        <br />
                        Pred →
                      </span>
                    </th>
                    {labels.map((label) => (
                      <th scope="col" className={CONFUSION_HEAD} key={label}>
                        {label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {confusionMatrix.map((row, rowIndex) => {
                    const rowTotal = row.reduce((sum, value) => sum + value, 0);
                    return (
                      <tr key={labels[rowIndex]}>
                        <th scope="row" className={CONFUSION_ROW_HEAD}>
                          {labels[rowIndex]}
                        </th>
                        {row.map((cell, columnIndex) => {
                          const diagonal = rowIndex === columnIndex;
                          const isZero = cell === 0;
                          const ratio = rowTotal > 0 ? cell / rowTotal : 0;
                          const alpha = isZero ? 0 : (diagonal ? 0.1 : 0.06) + ratio * 0.4;
                          const background = isZero
                            ? undefined
                            : diagonal
                              ? `rgba(14, 159, 110, ${alpha.toFixed(3)})`
                              : `rgba(255, 107, 53, ${alpha.toFixed(3)})`;
                          const tone = isZero
                            ? 'is-zero bg-[#f7f9fc] text-[#8a99a9]'
                            : diagonal
                              ? 'is-correct text-[#063c2a]'
                              : 'text-[#4f1d07]';
                          const shareTone = isZero
                            ? 'text-muted'
                            : diagonal
                              ? 'text-green-strong'
                              : 'text-[#8f3a17]';
                          return (
                            <td key={labels[columnIndex]} className="p-0">
                              <div className={`${CONFUSION_CELL} ${tone}`} style={{ backgroundColor: background }}>
                                <strong className={CONFUSION_VALUE}>{count(cell)}</strong>
                                <small className={`${CONFUSION_SHARE} ${shareTone}`}>
                                  {(ratio * 100).toFixed(1)}%
                                </small>
                                <span className="sr-only">
                                  {diagonal ? 'correct predictions' : 'misclassified'}
                                </span>
                              </div>
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <p className={EMPTY}>No confusion matrix is saved in the metrics file.</p>
          )}
          <p className={CARD_NOTE}>
            Rows are true classes and columns are predicted classes. Green cells on the diagonal are
            correct; orange cells off the diagonal are mistakes. Percentages are shares of each true
            row.
          </p>
        </section>

        <section className={CARD} aria-labelledby="ablation-title">
          <div className={CARD_HEAD}>
            <div className={CARD_HEAD_TEXT}>
              <p className={EYEBROW}>Feature impact</p>
              <h2 id="ablation-title" className={CARD_TITLE}>
                What each feature adds
              </h2>
            </div>
          </div>

          {ablationRows.length > 0 ? (
            <div className={ABLATION_LIST}>
              {ablationRows.map((row, index) => {
                const accuracy = typeof row.accuracy === 'number' ? row.accuracy : null;
                const width =
                  accuracy === null ? 0 : Math.max(4, Math.min(100, ((accuracy - 0.9) / 0.1) * 100));
                const diff =
                  typeof baselineAccuracy === 'number' && accuracy !== null
                    ? (baselineAccuracy - accuracy) * 100
                    : null;
                let delta = '';
                if (row.key === 'all_features') delta = 'Full model';
                else if (diff !== null) {
                  if (diff > 0.005) delta = `${diff.toFixed(2)} pts lower`;
                  else if (diff < -0.005) delta = `${Math.abs(diff).toFixed(2)} pts higher`;
                  else delta = 'Same accuracy';
                }
                return (
                  <div className="ablation-row" key={row.key}>
                    <div className={ABLATION_HEAD}>
                      <span className={ABLATION_NAME}>
                        {ABLATION_LABELS[row.key] ?? modelLabel(row.key)}
                      </span>
                      {delta && (
                        <span
                          className={`${ABLATION_DELTA} ${index === 0 ? 'text-blue-strong' : 'text-muted'}`}
                        >
                          {delta}
                        </span>
                      )}
                    </div>
                    <div className={ABLATION_BAR} aria-hidden="true">
                      <span
                        className={`${ABLATION_FILL} ${index === 0 ? 'bg-green' : 'bg-blue'}`}
                        style={{ width: `${width}%` }}
                      />
                    </div>
                    <div className={ABLATION_META}>
                      <span>
                        <strong className={ABLATION_META_VALUE}>{pct(accuracy)}</strong> accuracy
                      </span>
                      <span>
                        Macro F1 <strong className={ABLATION_META_VALUE}>{pct(row.macro_f1)}</strong>
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className={EMPTY}>No ablation results are saved in the metrics file.</p>
          )}
          <p className={CARD_NOTE}>
            Bars are zoomed from 90% to 100% accuracy so small gaps are easy to see. Each row shows the
            same neural network trained with that feature set.
          </p>
        </section>
      </div>

      {modelKeys.length > 0 && (
        <section className={CARD} aria-labelledby="compare-title">
          <div className={CARD_HEAD}>
            <div className={CARD_HEAD_TEXT}>
              <p className={EYEBROW}>Same split, same features</p>
              <h2 id="compare-title" className={CARD_TITLE}>
                Model comparison
              </h2>
            </div>
            <span className={CARD_TAG}>Selected: {modelLabel(metrics?.selected_model)}</span>
          </div>

          <p className={SCROLL_HINT} id="model-compare-hint">
            Scroll the table sideways to see every column.
          </p>
          <div
            className={TABLE_SCROLL}
            role="region"
            aria-label="Model comparison table"
            aria-describedby="model-compare-hint"
            tabIndex={0}
          >
            <table className={`${TABLE_CLASS} metric-table--models min-w-[560px]`}>
              <thead>
                <tr>
                  <th scope="col" className={TH_FIRST}>
                    Model
                  </th>
                  <th scope="col" className={TH_CELL}>
                    Test accuracy
                  </th>
                  <th scope="col" className={TH_CELL}>
                    Test macro F1
                  </th>
                  <th scope="col" className={TH_CELL}>
                    CV accuracy
                  </th>
                  <th scope="col" className={TH_CELL}>
                    CV macro F1
                  </th>
                </tr>
              </thead>
              <tbody className={TABLE_LAST_ROW}>
                {modelKeys.map((key) => {
                  const rowResult = results[key];
                  const cv = cvResults[key];
                  const isSelected = key === selectedKey;
                  return (
                    <tr
                      key={key}
                      className={isSelected ? 'is-selected bg-[rgba(36,71,240,0.055)]' : undefined}
                    >
                      <th
                        scope="row"
                        className={`${MODEL_HEAD} ${
                          isSelected
                            ? 'border-b-transparent [box-shadow:inset_3px_0_0_#2447f0]'
                            : ''
                        }`}
                      >
                        <span className={MODEL_NAME}>
                          {modelLabel(key)}
                          {isSelected && <span className={LIVE_BADGE}>Live</span>}
                        </span>
                        <small className={MODEL_NOTE}>{MODEL_NOTES[key] ?? ''}</small>
                      </th>
                      <td
                        className={`${TD_CELL} ${
                          isSelected ? 'border-b-transparent text-ink' : 'text-ink-2'
                        }`}
                      >
                        {pct(rowResult?.accuracy)}
                      </td>
                      <td
                        className={`${TD_CELL} ${
                          isSelected ? 'border-b-transparent text-ink-2' : 'text-ink-2'
                        }`}
                      >
                        {pct(rowResult?.macro_f1)}
                      </td>
                      <td
                        className={`${TD_CELL} ${
                          isSelected ? 'border-b-transparent text-ink-2' : 'text-ink-2'
                        }`}
                      >
                        {meanStd(cv?.accuracy_mean, cv?.accuracy_std)}
                      </td>
                      <td
                        className={`${TD_CELL} ${
                          isSelected ? 'border-b-transparent text-ink-2' : 'text-ink-2'
                        }`}
                      >
                        {meanStd(cv?.macro_f1_mean, cv?.macro_f1_std)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className={CARD_NOTE}>
            Test scores use the same 1,200-attempt held-out split. CV means 5-fold stratified
            cross-validation across all 6,000 attempts (mean ± std). Baseline models are report
            comparisons only; the live app loads only the neural network.
          </p>
        </section>
      )}

      <div className={GRID_EQUAL}>
        <section className={CARD} aria-labelledby="features-title">
          <div className={CARD_HEAD}>
            <div className={CARD_HEAD_TEXT}>
              <p className={EYEBROW}>Inputs</p>
              <h2 id="features-title" className={CARD_TITLE}>
                What the model reads
              </h2>
            </div>
            <span className={CARD_TAG}>{featureKeys.length} features</span>
          </div>
          <ul className={FEATURE_LIST}>
            {featureKeys.map((key, index) => (
              <li key={key} className={FEATURE_ITEM}>
                <span className={FEATURE_NUM}>{String(index + 1).padStart(2, '0')}</span>
                <span className={FEATURE_BODY}>
                  <code className={FEATURE_CODE}>{key}</code>
                  <span className={FEATURE_TEXT}>
                    {FEATURE_HELP[key] ?? 'Attempt feature used by the model.'}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </section>

        <section className={CARD} aria-labelledby="real-title">
          <div className={CARD_HEAD}>
            <div className={CARD_HEAD_TEXT}>
              <p className={EYEBROW}>Real students</p>
              <h2 id="real-title" className={CARD_TITLE}>
                Real-world benchmarks
              </h2>
            </div>
          </div>

          {realBenchmarks.length > 0 ? (
            <div className={BENCHMARK_LIST}>
              {realBenchmarks.map((item, index) => (
                <article
                  className={`${BENCHMARK_BASE} ${
                    index === 1 ? 'border-l-blue' : 'border-l-orange'
                  }`}
                  key={item.key ?? item.dataset}
                >
                  <div className={BENCHMARK_TOP}>
                    <h3 className={BENCHMARK_TITLE}>
                      {BENCHMARK_TITLES[item.key ?? ''] ?? item.dataset ?? 'Real benchmark'}
                    </h3>
                    <span className={BENCHMARK_MODEL}>{modelLabel(item.selected_model)}</span>
                  </div>
                  <p className={BENCHMARK_META}>
                    {count(item.rows)} real rows · {count(item.train_size)} train /{' '}
                    {count(item.test_size)} test
                  </p>
                  <dl className={BENCHMARK_SCORES}>
                    <div className={BENCHMARK_SCORE_ITEM}>
                      <dt className={BENCHMARK_SCORE_LABEL}>Accuracy</dt>
                      <dd className={BENCHMARK_SCORE_VALUE}>{pct(item.accuracy)}</dd>
                    </div>
                    <div className={BENCHMARK_SCORE_ITEM}>
                      <dt className={BENCHMARK_SCORE_LABEL}>Macro F1</dt>
                      <dd className={BENCHMARK_SCORE_VALUE}>{pct(item.macro_f1)}</dd>
                    </div>
                  </dl>
                  <p className={BENCHMARK_NOTE}>
                    {item.note || 'Benchmark only; not loaded by the live predictor.'}
                  </p>
                </article>
              ))}
            </div>
          ) : (
            <p className={EMPTY}>No real-world benchmark files were found.</p>
          )}
          <p className={CARD_NOTE}>
            These checks use real student data and are not loaded by the live app. They are shown here
            for honesty: real data is harder than the simulated training set.
          </p>
        </section>
      </div>
    </div>
  );
}
