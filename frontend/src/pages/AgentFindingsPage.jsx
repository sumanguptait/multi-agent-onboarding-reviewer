import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Bot, CheckCircle2, Clock, AlertCircle } from 'lucide-react';
import { extractErrorMessage, reviewService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import { EmptyState, ErrorBanner, LoadingSkeleton } from '../components/Feedback';

export default function AgentFindingsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialReviewId = searchParams.get('reviewId') || '';

  const [reviews, setReviews] = useState([]);
  const [selectedReviewId, setSelectedReviewId] = useState(initialReviewId);
  const [traceData, setTraceData] = useState(null);
  const [auditEvents, setAuditEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const list = await reviewService.listReviews();
        setReviews(list);
        if (!selectedReviewId && list.length > 0) {
          setSelectedReviewId(list[0].review_id);
        }
      } catch (err) {
        setError(extractErrorMessage(err));
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  useEffect(() => {
    if (!selectedReviewId) return;
    setSearchParams({ reviewId: selectedReviewId });
    Promise.all([
      reviewService.getReviewTrace(selectedReviewId),
      reviewService.getReviewAudit(selectedReviewId),
    ])
      .then(([trace, audits]) => {
        setTraceData(trace);
        setAuditEvents(audits);
      })
      .catch((err) => setError(extractErrorMessage(err)));
  }, [selectedReviewId]);

  if (loading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorBanner message={error} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Execution Trace & Agent Findings</h1>
          <p className="mt-1 text-sm text-slate-600">
            Workflow timeline, agent input/output summaries, retry telemetry, recommendation reasoning, and human decisions.
          </p>
        </div>

        {reviews.length > 0 && (
          <select
            value={selectedReviewId}
            onChange={(e) => setSelectedReviewId(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {reviews.map((r) => (
              <option key={r.review_id} value={r.review_id}>
                {r.case_reference} — {r.workflow_status}
              </option>
            ))}
          </select>
        )}
      </div>

      {!traceData ? (
        <EmptyState
          icon={Bot}
          title="No review runs available"
          description="Execute a multi-agent review first to inspect workflow timeline and execution trace."
        />
      ) : (
        <div className="space-y-6">
          {/* Workflow Timeline */}
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <h2 className="text-base font-semibold text-slate-900">Workflow Timeline</h2>
              <div className="flex items-center gap-2">
                <StatusBadge value={traceData.workflow_status} />
                <StatusBadge value={traceData.approval_status} />
              </div>
            </div>
            <ol className="relative border-l border-slate-200 ml-3 space-y-4">
              {traceData.timeline.map((step, idx) => {
                const Icon =
                  step.status === 'FAILED'
                    ? AlertCircle
                    : step.status === 'PENDING'
                    ? Clock
                    : CheckCircle2;
                const iconCls =
                  step.status === 'FAILED'
                    ? 'text-rose-600 bg-rose-50'
                    : step.status === 'PENDING'
                    ? 'text-amber-600 bg-amber-50'
                    : 'text-emerald-600 bg-emerald-50';

                return (
                  <li key={idx} className="ml-6">
                    <span
                      className={`absolute -left-3 flex h-6 w-6 items-center justify-center rounded-full ring-4 ring-white ${iconCls}`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                    </span>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-slate-900">{step.label}</span>
                      {step.timestamp && (
                        <span className="text-xs text-slate-500">
                          {new Date(step.timestamp).toLocaleTimeString()}
                        </span>
                      )}
                    </div>
                    {step.details && <p className="text-xs text-slate-600 mt-0.5">{step.details}</p>}
                  </li>
                );
              })}
            </ol>
          </div>

          {/* Recommendation & Human Decision Summary */}
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                  Recommendation Reasoning
                </h2>
                <StatusBadge value={traceData.recommendation} />
              </div>
              <p className="text-sm text-slate-800">
                {traceData.recommendation_explanation || 'No recommendation generated.'}
              </p>
              {traceData.confidence_score != null && (
                <p className="text-xs text-slate-500">
                  Confidence: {(traceData.confidence_score * 100).toFixed(1)}%
                </p>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                  Human Decision History
                </h2>
                <StatusBadge value={traceData.human_decision || traceData.approval_status} />
              </div>
              {traceData.human_decision ? (
                <div className="text-sm text-slate-700 space-y-1">
                  <div>
                    Reviewer: <strong>{traceData.human_reviewer}</strong>
                  </div>
                  {traceData.human_notes && <div>Notes: {traceData.human_notes}</div>}
                  {traceData.override_reason && (
                    <div className="text-amber-800">Override: {traceData.override_reason}</div>
                  )}
                  {traceData.decision_timestamp && (
                    <div className="text-xs text-slate-500">
                      {new Date(traceData.decision_timestamp).toLocaleString()}
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-sm text-slate-500">No human decision recorded yet.</p>
              )}
            </div>
          </div>

          {/* Agent Executions */}
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-slate-900">Agent Executions</h2>
            {traceData.executions.map((exec) => (
              <div
                key={exec.execution_id}
                className="rounded-xl border border-slate-200 bg-white p-5 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                        Step {exec.sequence_order}
                      </span>
                      <h3 className="text-base font-semibold text-slate-900">{exec.agent_name}</h3>
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      Execution ID: {exec.execution_id} · Model: {exec.model_name || 'N/A'}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
                    <span>Retries: {exec.retry_count}</span>
                    <span>{exec.duration_ms} ms</span>
                    {exec.token_usage && (
                      <span>Tokens: {exec.token_usage.total_tokens ?? 'N/A'}</span>
                    )}
                    <StatusBadge value={exec.status} />
                  </div>
                </div>

                {exec.error_message && (
                  <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                    {exec.error_message}
                  </div>
                )}

                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <div>
                    <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">
                      Input Summary
                    </div>
                    <pre className="overflow-x-auto rounded-lg bg-slate-100 p-3 text-xs text-slate-800 max-h-56">
                      {JSON.stringify(exec.input_reference, null, 2)}
                    </pre>
                  </div>
                  <div>
                    <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">
                      Structured Output
                    </div>
                    <pre className="overflow-x-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100 max-h-56">
                      {exec.output_payload
                        ? JSON.stringify(exec.output_payload, null, 2)
                        : 'No structured output'}
                    </pre>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Review Audit Trail */}
          {auditEvents.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <h2 className="text-base font-semibold text-slate-900">Review Audit Events</h2>
              <div className="divide-y divide-slate-100">
                {auditEvents.map((ev) => (
                  <div key={ev.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-sm">
                    <div className="flex items-center gap-2">
                      <StatusBadge value={ev.event_type} />
                      <span className="text-slate-800">{ev.summary}</span>
                    </div>
                    <span className="text-xs text-slate-500">
                      {new Date(ev.created_at).toLocaleString()}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
