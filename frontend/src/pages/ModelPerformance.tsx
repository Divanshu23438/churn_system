import React, { useState, useEffect } from 'react';
import { api, type ModelPerformanceData } from '../services/api';
import { CardSkeleton, LoadingSkeleton, ErrorBanner } from '../components/Feedback';

export const ModelPerformance: React.FC = () => {
  const [performanceData, setPerformanceData] = useState<ModelPerformanceData | null>(null);
  const [selectedThreshold, setSelectedThreshold] = useState<number>(0.60);
  const [activeCurveTab, setActiveCurveTab] = useState<'roc' | 'pr'>('roc');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getModelPerformance();
      setPerformanceData(res);
      if (res.selected_threshold_metrics?.threshold) {
        setSelectedThreshold(res.selected_threshold_metrics.threshold);
      }
    } catch (err: any) {
      setError(err.message || 'Failed to fetch model evaluation metrics from backend.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col gap-6 w-full">
        <div className="w-64 h-8 bg-surface-container-high rounded animate-pulse" />
        <CardSkeleton count={4} />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-7 bg-surface-container-lowest border border-surface-variant rounded-xl p-5">
            <LoadingSkeleton rows={6} height="h-8" />
          </div>
          <div className="lg:col-span-5 bg-surface-container-lowest border border-surface-variant rounded-xl p-5">
            <LoadingSkeleton rows={4} height="h-10" />
          </div>
        </div>
      </div>
    );
  }

  if (error || !performanceData) {
    return (
      <div className="flex flex-col gap-6 w-full">
        <ErrorBanner
          title="Model Evaluation Metrics Unavailable"
          message={error || 'Unable to load evaluation report from /api/v1/dashboard/model-performance.'}
          onRetry={loadData}
        />
      </div>
    );
  }

  const metrics = performanceData.selected_threshold_metrics;
  const cm = metrics.confusion_matrix;
  const totalTestEvaluated = performanceData.dataset_split.test_samples;

  // Closest sweep item to selected threshold
  const sweepList = performanceData.validation_threshold_sweep || [];
  const currentSweep = sweepList.reduce((prev, curr) => {
    return Math.abs(curr.threshold - selectedThreshold) < Math.abs(prev.threshold - selectedThreshold)
      ? curr
      : prev;
  }, sweepList[0] || {
    threshold: 0.60,
    precision: metrics.precision,
    recall: metrics.recall,
    f1_score: metrics.f1_score,
    false_positives: cm.false_positive,
    missed_churners: cm.false_negative,
    identified_churners: cm.true_positive,
  });

  return (
    <div className="flex flex-col gap-6 w-full">
      {/* Title Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-headline-lg text-headline-lg font-bold text-on-surface tracking-tight">
            Machine Learning Model Performance &amp; Evaluation
          </h1>
          <p className="font-body-md text-secondary mt-0.5">
            Model: <strong className="text-on-surface">{performanceData.model}</strong> • Evaluated on held-out test set ({totalTestEvaluated.toLocaleString('en-IN')} samples).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="font-label-sm px-2.5 py-1 rounded bg-surface-container font-mono text-[12px] text-on-surface">
            Pipeline: scikit-learn + XGBClassifier
          </span>
        </div>
      </div>

      {/* Top KPI Cards (4 Cards) */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">
        {/* Card 1: ROC-AUC */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-xl p-5 flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div className="flex flex-col">
              <span className="font-label-sm text-label-sm text-secondary uppercase tracking-wider font-semibold">
                ROC-AUC SCORE
              </span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className="font-metric-xl text-metric-xl text-on-surface font-bold tabular-nums">
                  {metrics.roc_auc.toFixed(4)}
                </span>
                <span className="text-emerald-700 font-label-sm text-[12px] font-semibold">
                  PR-AUC: {metrics.pr_auc.toFixed(4)}
                </span>
              </div>
            </div>
            <div className="w-9 h-9 rounded-lg bg-primary/10 flex items-center justify-center">
              <span className="material-symbols-outlined text-primary text-[20px]">analytics</span>
            </div>
          </div>
          <div className="mt-4 pt-3 border-t border-surface-variant flex items-center justify-between text-body-sm font-body-sm text-secondary">
            <span>Operating Threshold: <strong className="text-on-surface font-medium">{metrics.threshold}</strong></span>
            <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 font-semibold font-label-sm text-[11px]">
              High Discriminative Power
            </span>
          </div>
        </div>

        {/* Card 2: F1-Score */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-xl p-5 flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div className="flex flex-col">
              <span className="font-label-sm text-label-sm text-secondary uppercase tracking-wider font-semibold">
                F1-SCORE (BALANCED)
              </span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className="font-metric-xl text-metric-xl text-on-surface font-bold tabular-nums">
                  {(metrics.f1_score * 100).toFixed(1)}%
                </span>
              </div>
            </div>
            <div className="w-9 h-9 rounded-lg bg-surface-container flex items-center justify-center">
              <span className="material-symbols-outlined text-on-surface text-[20px]">balance</span>
            </div>
          </div>
          <div className="mt-4 pt-3 border-t border-surface-variant flex items-center justify-between text-body-sm font-body-sm text-secondary">
            <span>Precision: <strong className="text-on-surface font-semibold">{(metrics.precision * 100).toFixed(1)}%</strong></span>
            <span>Recall: <strong className="text-on-surface font-semibold">{(metrics.recall * 100).toFixed(1)}%</strong></span>
          </div>
        </div>

        {/* Card 3: Test Set Accuracy */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-xl p-5 flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div className="flex flex-col">
              <span className="font-label-sm text-label-sm text-secondary uppercase tracking-wider font-semibold">
                TEST SET ACCURACY
              </span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className="font-metric-xl text-metric-xl text-on-surface font-bold tabular-nums">
                  {(metrics.accuracy * 100).toFixed(2)}%
                </span>
                <span className="text-secondary font-label-sm text-[12px]">
                  ({totalTestEvaluated} Rows)
                </span>
              </div>
            </div>
            <div className="w-9 h-9 rounded-lg bg-surface-container flex items-center justify-center">
              <span className="material-symbols-outlined text-on-surface text-[20px]">verified</span>
            </div>
          </div>
          <div className="mt-4 pt-3 border-t border-surface-variant flex items-center justify-between text-body-sm font-body-sm text-secondary">
            <span>Dataset Split:</span>
            <span className="text-emerald-700 font-semibold text-[11px]">80/20 Stratified</span>
          </div>
        </div>

        {/* Card 4: Operating Threshold */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-xl p-5 flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div className="flex flex-col">
              <span className="font-label-sm text-label-sm text-secondary uppercase tracking-wider font-semibold">
                CALIBRATED CUTOFF
              </span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className="font-metric-xl text-metric-xl text-primary font-bold tabular-nums">
                  {metrics.threshold}
                </span>
                <span className="text-secondary font-label-sm text-[12px]">
                  (Cost-Optimized)
                </span>
              </div>
            </div>
            <div className="w-9 h-9 rounded-lg bg-surface-container flex items-center justify-center">
              <span className="material-symbols-outlined text-on-surface text-[20px]">tune</span>
            </div>
          </div>
          <div className="mt-4 pt-3 border-t border-surface-variant flex items-center justify-between text-body-sm font-body-sm text-secondary">
            <span>Class Imbalance:</span>
            <span className="text-on-surface font-semibold text-[11px]">scale_pos_weight: {performanceData.dataset_split.class_distribution.scale_pos_weight.toFixed(2)}</span>
          </div>
        </div>
      </div>

      {/* Middle Grid: Curves (7 cols) & Confusion Matrix (5 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left: Discrimination Curve */}
        <div className="lg:col-span-7 bg-surface-container-lowest border border-surface-variant rounded-xl flex flex-col">
          <div className="px-5 py-3.5 border-b border-surface-variant flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="material-symbols-outlined text-primary text-[20px]">insights</span>
              <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
                Discrimination Curves
              </h2>
            </div>
            <div className="flex items-center bg-surface-container-low p-0.5 rounded-lg border border-surface-variant">
              <button
                onClick={() => setActiveCurveTab('roc')}
                className={`px-2.5 py-1 rounded text-label-sm font-semibold transition-colors ${
                  activeCurveTab === 'roc'
                    ? 'bg-surface-container-lowest text-primary shadow-xs'
                    : 'text-secondary hover:text-on-surface'
                }`}
              >
                ROC Curve ({metrics.roc_auc.toFixed(3)})
              </button>
              <button
                onClick={() => setActiveCurveTab('pr')}
                className={`px-2.5 py-1 rounded text-label-sm font-semibold transition-colors ${
                  activeCurveTab === 'pr'
                    ? 'bg-surface-container-lowest text-primary shadow-xs'
                    : 'text-secondary hover:text-on-surface'
                }`}
              >
                PR Curve (PR-AUC)
              </button>
            </div>
          </div>

          <div className="p-5 flex flex-col flex-1 justify-between">
            <div className="flex items-center justify-between text-body-sm text-secondary pb-3">
              <div className="flex items-center gap-4 text-[12px]">
                <div className="flex items-center gap-1.5">
                  <span className="w-3 h-0.5 bg-primary" />
                  <span className="font-medium text-on-surface">XGBoost (AUC {metrics.roc_auc.toFixed(3)})</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-3 h-0.5 bg-slate-400 stroke-dasharray" />
                  <span>Random Guess (0.500)</span>
                </div>
              </div>
              <span className="font-mono text-[11px] bg-surface-container px-2 py-0.5 rounded text-on-surface">
                Test Set: {totalTestEvaluated} Rows
              </span>
            </div>

            <div className="w-full relative h-64 bg-surface-container-low rounded-lg p-3 overflow-hidden">
              <svg className="w-full h-full" preserveAspectRatio="xMidYMid meet" viewBox="0 0 540 220">
                {/* Guidelines */}
                <line stroke="currentColor" className="text-surface-variant" strokeDasharray="2,2" strokeWidth="1" x1="40" x2="520" y1="20" y2="20" />
                <line stroke="currentColor" className="text-surface-variant" strokeDasharray="2,2" strokeWidth="1" x1="40" x2="520" y1="65" y2="65" />
                <line stroke="currentColor" className="text-surface-variant" strokeDasharray="2,2" strokeWidth="1" x1="40" x2="520" y1="110" y2="110" />
                <line stroke="currentColor" className="text-surface-variant" strokeDasharray="2,2" strokeWidth="1" x1="40" x2="520" y1="155" y2="155" />
                <line stroke="currentColor" className="text-surface-variant" strokeWidth="1" x1="40" x2="520" y1="200" y2="200" />

                {/* Diagonal random baseline */}
                <line stroke="#94a3b8" strokeDasharray="4 4" strokeWidth="1.5" x1="40" x2="520" y1="200" y2="20" />

                {/* XGBoost Curve */}
                <path
                  d={
                    activeCurveTab === 'roc'
                      ? 'M 40 200 C 55 110, 85 40, 140 28 C 220 22, 380 20, 520 20'
                      : 'M 40 25 C 160 28, 300 38, 400 85 C 460 130, 490 170, 520 200'
                  }
                  fill="none"
                  stroke="#bb0013"
                  strokeWidth="2.5"
                />

                {/* Operating Point */}
                <circle cx="140" cy="28" fill="#B31B1B" r="5" stroke="#FAF5EE" strokeWidth="2" />

                {/* Connector line from operating point to callout badge below curve */}
                <line stroke="#B31B1B" strokeDasharray="2,2" strokeWidth="1" x1="140" x2="140" y1="34" y2="52" />

                {/* Callout Badge below curve */}
                <g transform="translate(140, 52)">
                  <rect
                    x="0"
                    y="0"
                    width="280"
                    height="22"
                    rx="4"
                    fill="#FAF5EE"
                    stroke="#B31B1B"
                    strokeWidth="1"
                    className="dark:fill-[#2d1b1e]"
                  />
                  <text
                    className="font-label-sm text-[10px] font-bold fill-primary"
                    x="8"
                    y="15"
                  >
                    Threshold = {metrics.threshold} (Precision {(metrics.precision * 100).toFixed(0)}%, Recall {(metrics.recall * 100).toFixed(0)}%)
                  </text>
                </g>

                {/* Axis Labels */}
                <text className="font-label-sm text-[10px] fill-secondary" x="10" y="24">1.0</text>
                <text className="font-label-sm text-[10px] fill-secondary" x="10" y="114">0.5</text>
                <text className="font-label-sm text-[10px] fill-secondary" x="10" y="204">0.0</text>

                <text className="font-label-sm text-[10px] fill-secondary" x="40" y="216">0.0 FPR</text>
                <text className="font-label-sm text-[10px] fill-secondary" x="270" y="216">0.5</text>
                <text className="font-label-sm text-[10px] fill-secondary" x="500" y="216">1.0 FPR</text>
              </svg>
            </div>
          </div>
        </div>

        {/* Right: Confusion Matrix (100% Live from Backend) */}
        <div className="lg:col-span-5 bg-surface-container-lowest border border-surface-variant rounded-xl flex flex-col justify-between">
          <div className="px-5 py-3.5 border-b border-surface-variant flex items-center justify-between">
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
              Live Test Confusion Matrix
            </h2>
            <span className="text-[12px] text-secondary font-mono">N = {totalTestEvaluated}</span>
          </div>

          <div className="p-5 flex flex-col gap-4 flex-1 justify-center">
            <div className="grid grid-cols-2 gap-3 text-center">
              {/* True Negative */}
              <div className="p-4 rounded-lg bg-emerald-50 dark:bg-emerald-950/20 border border-emerald-200 flex flex-col items-center justify-center">
                <span className="text-[11px] font-bold uppercase text-emerald-800 dark:text-emerald-400">
                  True Negatives (TN)
                </span>
                <span className="text-2xl font-bold text-emerald-900 dark:text-emerald-200 mt-1 tabular-nums">
                  {cm.true_negative}
                </span>
                <span className="text-[10px] text-secondary mt-0.5">Correctly Retained</span>
              </div>

              {/* False Positive */}
              <div className="p-4 rounded-lg bg-amber-50 dark:bg-amber-950/20 border border-amber-200 flex flex-col items-center justify-center">
                <span className="text-[11px] font-bold uppercase text-amber-800 dark:text-amber-400">
                  False Positives (FP)
                </span>
                <span className="text-2xl font-bold text-amber-900 dark:text-amber-200 mt-1 tabular-nums">
                  {cm.false_positive}
                </span>
                <span className="text-[10px] text-secondary mt-0.5">False Churn Alarm</span>
              </div>

              {/* False Negative */}
              <div className="p-4 rounded-lg bg-red-50 dark:bg-red-950/20 border border-red-200 flex flex-col items-center justify-center">
                <span className="text-[11px] font-bold uppercase text-primary">
                  False Negatives (FN)
                </span>
                <span className="text-2xl font-bold text-primary mt-1 tabular-nums">
                  {cm.false_negative}
                </span>
                <span className="text-[10px] text-secondary mt-0.5">Missed Churners</span>
              </div>

              {/* True Positive */}
              <div className="p-4 rounded-lg bg-emerald-50 dark:bg-emerald-950/20 border border-emerald-200 flex flex-col items-center justify-center">
                <span className="text-[11px] font-bold uppercase text-emerald-800 dark:text-emerald-400">
                  True Positives (TP)
                </span>
                <span className="text-2xl font-bold text-emerald-900 dark:text-emerald-200 mt-1 tabular-nums">
                  {cm.true_positive}
                </span>
                <span className="text-[10px] text-secondary mt-0.5">Correctly Flagged</span>
              </div>
            </div>
          </div>

          <div className="px-5 py-2.5 bg-surface-container-low border-t border-surface-variant text-[11px] text-secondary flex items-center justify-between">
            <span>Accuracy: <strong>{(metrics.accuracy * 100).toFixed(1)}%</strong></span>
            <span>Precision: <strong>{(metrics.precision * 100).toFixed(1)}%</strong></span>
            <span>Recall: <strong>{(metrics.recall * 100).toFixed(1)}%</strong></span>
          </div>
        </div>
      </div>

      {/* Row 3: Interactive Threshold Sweep Simulator & Feature Importances */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left: Dynamic Threshold Sweep Simulator */}
        <div className="lg:col-span-6 bg-surface-container-lowest border border-surface-variant rounded-xl p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-2">
              <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
                Decision Threshold Sensitivity Sweep
              </h2>
              <span className="font-mono text-primary font-bold text-lg">
                p ≥ {currentSweep.threshold.toFixed(2)}
              </span>
            </div>
            <p className="text-[12px] text-secondary mb-4">
              Drag slider across validation thresholds (0.20 to 0.80) to inspect real trade-offs calculated by the backend.
            </p>

            <input
              type="range"
              min="0.20"
              max="0.80"
              step="0.05"
              value={selectedThreshold}
              onChange={(e) => setSelectedThreshold(parseFloat(e.target.value))}
              className="w-full accent-primary cursor-pointer mb-6"
            />

            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="p-3 rounded bg-surface-container-low">
                <span className="text-[11px] text-secondary block font-semibold">Precision</span>
                <span className="text-lg font-bold text-on-surface tabular-nums">
                  {(currentSweep.precision * 100).toFixed(1)}%
                </span>
              </div>
              <div className="p-3 rounded bg-surface-container-low">
                <span className="text-[11px] text-secondary block font-semibold">Recall</span>
                <span className="text-lg font-bold text-on-surface tabular-nums">
                  {(currentSweep.recall * 100).toFixed(1)}%
                </span>
              </div>
              <div className="p-3 rounded bg-surface-container-low">
                <span className="text-[11px] text-secondary block font-semibold">F1 Score</span>
                <span className="text-lg font-bold text-on-surface tabular-nums">
                  {(currentSweep.f1_score * 100).toFixed(1)}%
                </span>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2 text-center mt-2 text-[11px]">
              <div className="p-2 rounded bg-surface-container-low">
                <span className="text-secondary block">Identified:</span>
                <span className="font-bold text-emerald-700">{currentSweep.identified_churners}</span>
              </div>
              <div className="p-2 rounded bg-surface-container-low">
                <span className="text-secondary block">False Alarms:</span>
                <span className="font-bold text-amber-700">{currentSweep.false_positives}</span>
              </div>
              <div className="p-2 rounded bg-surface-container-low">
                <span className="text-secondary block">Missed:</span>
                <span className="font-bold text-primary">{currentSweep.missed_churners}</span>
              </div>
            </div>
          </div>

          <div className="mt-4 pt-3 border-t border-surface-variant text-[11px] text-secondary">
            Live validation sweep data from backend <code>evaluation_report.json</code>.
          </div>
        </div>

        {/* Right: Top Feature Importances */}
        <div className="lg:col-span-6 bg-surface-container-lowest border border-surface-variant rounded-xl p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-2">
              <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
                XGBoost Feature Importance Weights
              </h2>
              <span className="text-[11px] text-secondary uppercase font-semibold">Gain Weight</span>
            </div>
            <p className="text-[12px] text-secondary mb-4">
              Tree split contributions extracted from serialized pipeline.
            </p>

            <div className="flex flex-col gap-2.5">
              {performanceData.top_feature_importances.slice(0, 6).map((feat, idx) => (
                <div key={feat.feature} className="flex flex-col gap-1">
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="font-medium text-on-surface">{idx + 1}. {feat.feature}</span>
                    <span className="font-bold text-on-surface tabular-nums">
                      {(feat.importance * 100).toFixed(2)}%
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-surface-container overflow-hidden">
                    <div
                      className={`h-full rounded-full ${idx < 2 ? 'bg-primary' : 'bg-secondary'}`}
                      style={{ width: `${Math.min(100, feat.importance * 100 * 3.5)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-4 pt-3 border-t border-surface-variant text-[11px] text-secondary flex items-center justify-between">
            <span>Model Artifact: <strong>churn_pipeline.joblib</strong></span>
            <span className="text-emerald-700 font-semibold">Loaded</span>
          </div>
        </div>
      </div>
    </div>
  );
};
