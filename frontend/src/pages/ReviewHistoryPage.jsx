import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { History } from 'lucide-react';
import { extractErrorMessage, reviewService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import { EmptyState, ErrorBanner, LoadingSkeleton } from '../components/Feedback';

export default function ReviewHistoryPage() {
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadReviews = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await reviewService.listReviews();
      setReviews(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReviews();
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Review History</h1>
        <p className="mt-1 text-sm text-slate-600">
          Complete history of multi-agent review runs, AI recommendations, and separate human decisions.
        </p>
      </div>

      <ErrorBanner message={error} onRetry={loadReviews} />

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : reviews.length === 0 ? (
        <EmptyState
          icon={History}
          title="No review history yet"
          description="Run a review workflow on any synthetic case to record its history."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-6 py-3">Case</th>
                  <th className="px-6 py-3">Autonomy Mode</th>
                  <th className="px-6 py-3">Workflow</th>
                  <th className="px-6 py-3">AI Recommendation</th>
                  <th className="px-6 py-3">Human Decision</th>
                  <th className="px-6 py-3">Reviewer</th>
                  <th className="px-6 py-3 text-right">Trace</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {reviews.map((rev) => (
                  <tr key={rev.review_id} className="hover:bg-slate-50">
                    <td className="px-6 py-3.5 font-medium text-slate-900">
                      <div>{rev.case_reference}</div>
                      <div className="text-xs text-slate-500">{rev.customer_name || '—'}</div>
                    </td>
                    <td className="px-6 py-3.5 text-xs text-slate-600">{rev.autonomy_mode}</td>
                    <td className="px-6 py-3.5">
                      <StatusBadge value={rev.workflow_status} />
                    </td>
                    <td className="px-6 py-3.5">
                      <StatusBadge value={rev.recommendation} />
                    </td>
                    <td className="px-6 py-3.5">
                      <StatusBadge value={rev.human_decision || rev.approval_status} />
                    </td>
                    <td className="px-6 py-3.5 text-xs text-slate-600">
                      {rev.human_reviewer || '—'}
                    </td>
                    <td className="px-6 py-3.5 text-right">
                      <Link
                        to={`/findings?reviewId=${rev.review_id}`}
                        className="text-xs font-medium text-blue-600 hover:text-blue-700"
                      >
                        Inspect Trace
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
