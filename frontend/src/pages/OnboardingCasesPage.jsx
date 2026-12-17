import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { FilePlus2, FolderKanban, PlayCircle, Search, Upload } from 'lucide-react';
import { extractErrorMessage, onboardingCaseService } from '../services/api';
import { useToast } from '../components/ToastProvider';
import StatusBadge from '../components/StatusBadge';
import { EmptyState, ErrorBanner, LoadingSkeleton } from '../components/Feedback';

export default function OnboardingCasesPage() {
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const fileInputRef = useRef(null);
  const navigate = useNavigate();
  const { addToast } = useToast();

  const loadCases = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await onboardingCaseService.listCases();
      setCases(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCases();
  }, []);

  const filteredCases = useMemo(() => {
    const query = search.trim().toLowerCase();
    return cases.filter((c) => {
      const matchesStatus = statusFilter === 'ALL' || c.status === statusFilter;
      const matchesQuery =
        !query ||
        c.case_reference.toLowerCase().includes(query) ||
        (c.customer_name || '').toLowerCase().includes(query) ||
        c.account_type.toLowerCase().includes(query);
      return matchesStatus && matchesQuery;
    });
  }, [cases, search, statusFilter]);

  const handleFileUpload = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const created = await onboardingCaseService.uploadCaseJson(file);
      addToast(`Uploaded synthetic case ${created.case_reference}`, 'success');
      await loadCases();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setUploading(false);
      event.target.value = '';
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Onboarding Cases</h1>
          <p className="mt-1 text-sm text-slate-600">
            Browse, search, upload synthetic JSON cases, or select a case for multi-agent review.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <input
            ref={fileInputRef}
            type="file"
            accept=".json,application/json"
            onChange={handleFileUpload}
            className="hidden"
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <Upload className="h-4 w-4" />
            {uploading ? 'Uploading...' : 'Upload Synthetic JSON'}
          </button>
          <Link
            to="/cases/new"
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            <FilePlus2 className="h-4 w-4" />
            Create Case
          </Link>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by case reference, customer name, or account type..."
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-blue-500 focus:outline-none"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
        >
          <option value="ALL">All Statuses</option>
          <option value="READY_FOR_REVIEW">Ready for Review</option>
          <option value="UNDER_REVIEW">Under Review</option>
          <option value="APPROVED">Approved</option>
          <option value="REJECTED">Rejected</option>
          <option value="ESCALATED">Escalated</option>
        </select>
      </div>

      <ErrorBanner message={error} onRetry={loadCases} />

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : filteredCases.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title="No matching onboarding cases"
          description="Create a new synthetic case or upload a synthetic JSON file to get started."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-6 py-3">Case Reference</th>
                  <th className="px-6 py-3">Customer</th>
                  <th className="px-6 py-3">Account Type</th>
                  <th className="px-6 py-3">Autonomy Mode</th>
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3">Docs / Risks</th>
                  <th className="px-6 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredCases.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50">
                    <td className="px-6 py-3.5 font-semibold text-blue-600">
                      <Link to={`/cases/${c.id}`}>{c.case_reference}</Link>
                    </td>
                    <td className="px-6 py-3.5 text-slate-800">{c.customer_name || '—'}</td>
                    <td className="px-6 py-3.5 text-slate-600">{c.account_type}</td>
                    <td className="px-6 py-3.5 text-xs text-slate-600">{c.autonomy_mode}</td>
                    <td className="px-6 py-3.5">
                      <StatusBadge value={c.status} />
                    </td>
                    <td className="px-6 py-3.5 text-xs text-slate-600">
                      {c.document_count} docs · {c.risk_indicator_count} risks
                    </td>
                    <td className="px-6 py-3.5 text-right space-x-2 whitespace-nowrap">
                      <Link
                        to={`/cases/${c.id}`}
                        className="rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        Details
                      </Link>
                      <button
                        type="button"
                        onClick={() => navigate(`/reviews/execute?caseId=${c.id}`)}
                        className="inline-flex items-center gap-1 rounded-md bg-blue-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-blue-700"
                      >
                        <PlayCircle className="h-3.5 w-3.5" />
                        Review
                      </button>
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
