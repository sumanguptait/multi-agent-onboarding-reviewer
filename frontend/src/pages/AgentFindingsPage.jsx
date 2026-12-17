import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Bot } from 'lucide-react';
import { extractErrorMessage, reviewService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import { EmptyState, ErrorBanner, LoadingSkeleton } from '../components/Feedback';

export default function AgentFindingsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialReviewId = searchParams.get('reviewId') || '';

  const [reviews, setReviews] = useState([]);
  const [selectedReviewId, setSelectedReviewId] = useState(initialReviewId);
  const [detail, setDetail] = useState(null);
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
    reviewService
      .getReviewDetail(selectedReviewId)
      .then(setDetail)
      .catch((err) => setError(extractErrorMessage(err)));
  }, [selectedReviewId]);

  if (loading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorBanner message={error} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Agent Findings & Trace</h1>
          <p className="mt-1 text-sm text-slate-600">
            Inspect structured outputs and execution telemetry for each specialised agent.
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

      {!detail ? (
        <EmptyState
          icon={Bot}
          title="No review runs available"
          description="Execute a multi-agent review first to inspect individual agent findings."
        />
      ) : (
        <div className="space-y-4">
          {detail.execution_trace.map((step) => (
            <div
              key={`${step.sequence_order}-${step.agent_name}`}
              className="rounded-xl border border-slate-200 bg-white p-5 space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                    Step {step.sequence_order}
                  </span>
                  <h2 className="text-base font-semibold text-slate-900">{step.agent_name}</h2>
                </div>
                <div className="flex items-center gap-3 text-xs text-slate-500">
                  <span>Attempts: {step.attempt_count}</span>
                  <span>{step.duration_ms} ms</span>
                  <StatusBadge value={step.status} />
                </div>
              </div>

              {step.error_message && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {step.error_message}
                </div>
              )}

              {step.output_payload && (
                <pre className="overflow-x-auto rounded-lg bg-slate-900 p-4 text-xs text-slate-100">
                  {JSON.stringify(step.output_payload, null, 2)}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
