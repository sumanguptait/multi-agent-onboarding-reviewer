import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, PlayCircle } from 'lucide-react';
import { extractErrorMessage, onboardingCaseService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import { ErrorBanner, LoadingSkeleton } from '../components/Feedback';

function DetailCard({ title, rows }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">{title}</h2>
      <dl className="mt-4 space-y-2.5 text-sm">
        {rows.map(([label, val]) => (
          <div key={label} className="flex justify-between gap-4 border-b border-slate-100 pb-2 last:border-0">
            <dt className="text-slate-500">{label}</dt>
            <dd className="font-medium text-slate-900 text-right">{val ?? '—'}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export default function CaseDetailsPage() {
  const { caseId } = useParams();
  const navigate = useNavigate();
  const [caseData, setCaseData] = useState(null);
  const [history, setHistory] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadCase = async () => {
    setLoading(true);
    setError('');
    try {
      const [data, hist] = await Promise.all([
        onboardingCaseService.getCase(caseId),
        onboardingCaseService.getCaseHistory(caseId),
      ]);
      setCaseData(data);
      setHistory(hist);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCase();
  }, [caseId]);

  if (loading) return <LoadingSkeleton rows={6} />;
  if (error) return <ErrorBanner message={error} onRetry={loadCase} />;
  if (!caseData) return null;

  const { customer_profile: cp, identity_details: id, address_details: addr, employment_details: emp } = caseData;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link
            to="/cases"
            className="rounded-lg border border-slate-300 bg-white p-2 text-slate-600 hover:bg-slate-50"
          >
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-bold text-slate-900">{caseData.case_reference}</h1>
              <StatusBadge value={caseData.status} />
            </div>
            <p className="text-sm text-slate-600">
              {caseData.account_type} · Autonomy: {caseData.autonomy_mode}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => navigate(`/reviews/execute?caseId=${caseData.id}`)}
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          <PlayCircle className="h-4 w-4" />
          Execute Multi-Agent Review
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <DetailCard
          title="Customer Profile"
          rows={[
            ['Full Name', cp?.full_name],
            ['Date of Birth', cp?.date_of_birth],
            ['Email', cp?.email],
            ['Phone', cp?.phone],
            ['Nationality', cp?.nationality],
            ['Tax Residency', cp?.tax_residency_country],
          ]}
        />
        <DetailCard
          title="Identity Details"
          rows={[
            ['Document Type', id?.document_type],
            ['Document Number', id?.document_number],
            ['Issuing Country', id?.issuing_country],
            ['Expiry Date', id?.expiry_date],
            ['Name on ID', id?.verified_name_on_id],
            ['DOB on ID', id?.verified_dob_on_id],
          ]}
        />
        <DetailCard
          title="Address Details"
          rows={[
            ['Street', addr?.street_line1],
            ['City', addr?.city],
            ['State / Province', addr?.state_province],
            ['Postal Code', addr?.postal_code],
            ['Country', addr?.country],
            ['Residency (months)', addr?.residency_months],
          ]}
        />
        <DetailCard
          title="Employment & Source of Funds"
          rows={[
            ['Status', emp?.employment_status],
            ['Employer', emp?.employer_name],
            ['Occupation', emp?.occupation],
            ['Annual Income (USD)', emp?.annual_income_usd ? `$${emp.annual_income_usd.toLocaleString()}` : '—'],
            ['Source of Funds', emp?.source_of_funds],
          ]}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Supporting Documents ({caseData.supporting_documents.length})
          </h2>
          <div className="mt-4 space-y-2.5">
            {caseData.supporting_documents.map((doc) => (
              <div
                key={doc.id}
                className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-sm"
              >
                <div>
                  <div className="font-medium text-slate-900">{doc.document_type}</div>
                  <div className="text-xs text-slate-500">{doc.file_name || 'No file attached'}</div>
                </div>
                <StatusBadge value={doc.document_status} />
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Risk Indicators ({caseData.risk_indicators.length})
          </h2>
          {caseData.risk_indicators.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">No pre-existing synthetic risk indicators.</p>
          ) : (
            <div className="mt-4 space-y-2.5">
              {caseData.risk_indicators.map((risk) => (
                <div
                  key={risk.id}
                  className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-sm"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">{risk.indicator_code}</span>
                    <StatusBadge value={risk.severity} />
                  </div>
                  <p className="mt-1 text-xs text-slate-600">{risk.description}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {history && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Case Review & Audit History ({history.audit_events.length} events)
          </h2>
          {history.audit_events.length === 0 ? (
            <p className="text-sm text-slate-500">No history events recorded.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {history.audit_events.map((ev) => (
                <div
                  key={ev.id}
                  className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-sm"
                >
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
          )}
        </div>
      )}
    </div>
  );
}
