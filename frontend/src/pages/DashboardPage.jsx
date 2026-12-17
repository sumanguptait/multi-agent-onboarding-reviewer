import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FolderKanban,
  PlayCircle,
  XCircle,
} from 'lucide-react';
import { extractErrorMessage, onboardingCaseService, reviewService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import { EmptyState, ErrorBanner, LoadingSkeleton } from '../components/Feedback';

export default function DashboardPage() {
  const [cases, setCases] = useState([]);
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [caseList, reviewList] = await Promise.all([
        onboardingCaseService.listCases(),
        reviewService.listReviews(),
      ]);
      setCases(caseList);
      setReviews(reviewList);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const pendingReviews = reviews.filter(
    (r) => r.workflow_status === 'AWAITING_APPROVAL' || r.workflow_status === 'PENDING' || r.workflow_status === 'RUNNING'
  ).length;
  const approvedRecs = reviews.filter((r) => r.recommendation === 'APPROVE').length;
  const rejectedRecs = reviews.filter((r) => r.recommendation === 'REJECT').length;
  const manualReviewCases = reviews.filter(
    (r) => r.workflow_status === 'REQUIRES_MANUAL_REVIEW'
  ).length;

  const stats = [
    {
      label: 'Total Onboarding Cases',
      value: cases.length,
      icon: FolderKanban,
      tone: 'text-blue-600 bg-blue-50',
    },
    {
      label: 'Pending Reviews',
      value: pendingReviews,
      icon: Clock,
      tone: 'text-amber-600 bg-amber-50',
    },
    {
      label: 'Approved Recommendations',
      value: approvedRecs,
      icon: CheckCircle2,
      tone: 'text-emerald-600 bg-emerald-50',
    },
    {
      label: 'Rejected Recommendations',
      value: rejectedRecs,
      icon: XCircle,
      tone: 'text-rose-600 bg-rose-50',
    },
    {
      label: 'Manual Review Cases',
      value: manualReviewCases,
      icon: AlertTriangle,
      tone: 'text-orange-600 bg-orange-50',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Onboarding Review Dashboard</h1>
          <p className="mt-1 text-sm text-slate-600">
            Overview of synthetic banking onboarding cases, multi-agent recommendations, and human approvals.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to="/cases/new"
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            New Synthetic Case
          </Link>
          <Link
            to="/reviews/execute"
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            <PlayCircle className="h-4 w-4" />
            Run Review
          </Link>
        </div>
      </div>

      <ErrorBanner message={error} onRetry={loadData} />

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
            {stats.map(({ label, value, icon: Icon, tone }) => (
              <div
                key={label}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
                    {label}
                  </span>
                  <div className={`rounded-lg p-2 ${tone}`}>
                    <Icon className="h-4 w-4" />
                  </div>
                </div>
                <div className="mt-3 text-3xl font-bold text-slate-900">{value}</div>
              </div>
            ))}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white shadow-xs">
            <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
              <h2 className="text-base font-semibold text-slate-900">Recent Review Activity</h2>
              <Link
                to="/reviews/history"
                className="text-sm font-medium text-blue-600 hover:text-blue-700"
              >
                View all history
              </Link>
            </div>

            {reviews.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={PlayCircle}
                  title="No review runs yet"
                  description="Select or create a synthetic onboarding case and execute the multi-agent supervisor workflow."
                  action={
                    <Link
                      to="/reviews/execute"
                      className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
                    >
                      Start First Review
                    </Link>
                  }
                />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <tr>
                      <th className="px-6 py-3">Case Ref</th>
                      <th className="px-6 py-3">Customer</th>
                      <th className="px-6 py-3">Autonomy Mode</th>
                      <th className="px-6 py-3">Workflow Status</th>
                      <th className="px-6 py-3">AI Recommendation</th>
                      <th className="px-6 py-3">Approval Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {reviews.slice(0, 8).map((rev) => (
                      <tr key={rev.review_id} className="hover:bg-slate-50">
                        <td className="px-6 py-3.5 font-medium text-blue-600">
                          <Link to={`/findings?reviewId=${rev.review_id}`}>
                            {rev.case_reference}
                          </Link>
                        </td>
                        <td className="px-6 py-3.5 text-slate-700">{rev.customer_name || '—'}</td>
                        <td className="px-6 py-3.5 text-xs text-slate-600">{rev.autonomy_mode}</td>
                        <td className="px-6 py-3.5">
                          <StatusBadge value={rev.workflow_status} />
                        </td>
                        <td className="px-6 py-3.5">
                          <StatusBadge value={rev.recommendation} />
                        </td>
                        <td className="px-6 py-3.5">
                          <StatusBadge value={rev.approval_status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
