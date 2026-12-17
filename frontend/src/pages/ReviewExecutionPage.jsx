import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Bot, CheckCircle2, PlayCircle, ShieldAlert, XCircle } from 'lucide-react';
import { extractErrorMessage, onboardingCaseService, reviewService } from '../services/api';
import { useToast } from '../components/ToastProvider';
import StatusBadge from '../components/StatusBadge';
import { ErrorBanner, LoadingSkeleton } from '../components/Feedback';

const AGENT_LABELS = [
  { key: 'DocumentCompletenessAgent', title: '1. Document Completeness Agent' },
  { key: 'IdentityConsistencyAgent', title: '2. Identity Consistency Agent' },
  { key: 'RiskIndicatorAgent', title: '3. Risk Indicator Agent' },
  { key: 'RecommendationAgent', title: '4. Recommendation Agent' },
];

export default function ReviewExecutionPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialCaseId = searchParams.get('caseId') || '';

  const [cases, setCases] = useState([]);
  const [selectedCaseId, setSelectedCaseId] = useState(initialCaseId);
  const [selectedCase, setSelectedCase] = useState(null);
  const [autonomyMode, setAutonomyMode] = useState('HUMAN_APPROVAL_REQUIRED');

  const [loadingCases, setLoadingCases] = useState(true);
  const [running, setRunning] = useState(false);
  const [reviewResult, setReviewResult] = useState(null);
  const [error, setError] = useState('');

  // Human decision form state
  const [reviewerName, setReviewerName] = useState('compliance.analyst');
  const [decisionNotes, setDecisionNotes] = useState('');
  const [overrideReason, setOverrideReason] = useState('');
  const [deciding, setDeciding] = useState(false);
  const [humanDecisionResult, setHumanDecisionResult] = useState(null);

  const { addToast } = useToast();

  useEffect(() => {
    (async () => {
      setLoadingCases(true);
      try {
        const list = await onboardingCaseService.listCases();
        setCases(list);
        if (!selectedCaseId && list.length > 0) {
          setSelectedCaseId(list[0].id);
        }
      } catch (err) {
        setError(extractErrorMessage(err));
      } finally {
        setLoadingCases(false);
      }
    })();
  }, []);

  useEffect(() => {
    if (!selectedCaseId) {
      setSelectedCase(null);
      return;
    }
    setSearchParams({ caseId: selectedCaseId });
    onboardingCaseService
      .getCase(selectedCaseId)
      .then((data) => {
        setSelectedCase(data);
        setAutonomyMode(data.autonomy_mode);
      })
      .catch((err) => setError(extractErrorMessage(err)));
  }, [selectedCaseId]);

  const handleStartReview = async () => {
    if (!selectedCaseId) return;
    setRunning(true);
    setError('');
    setReviewResult(null);
    setHumanDecisionResult(null);
    try {
      const result = await reviewService.triggerReview(selectedCaseId, autonomyMode);
      setReviewResult(result);
      addToast(`Review finished with status: ${result.workflow_status}`, 'success');
    } catch (err) {
      const msg = extractErrorMessage(err);
      setError(msg);
      addToast(msg, 'error');
    } finally {
      setRunning(false);
    }
  };

  const handleHumanDecision = async (action) => {
    if (!reviewResult?.review_id) return;
    setDeciding(true);
    try {
      const payload = {
        reviewer: reviewerName.trim() || 'compliance.analyst',
        notes: decisionNotes || null,
        override_reason: overrideReason || null,
      };
      let resp;
      if (action === 'approve') {
        resp = await reviewService.approveReview(reviewResult.review_id, payload);
      } else if (action === 'reject') {
        resp = await reviewService.rejectReview(reviewResult.review_id, payload);
      } else {
        resp = await reviewService.requestManualReview(reviewResult.review_id, payload);
      }
      setHumanDecisionResult(resp);
      setReviewResult((prev) =>
        prev
          ? {
              ...prev,
              workflow_status: resp.workflow_status,
              approval_status: resp.approval_status,
              requires_human_approval: resp.workflow_status === 'REQUIRES_MANUAL_REVIEW',
            }
          : prev
      );
      addToast(`Recorded human decision: ${resp.human_decision}`, 'success');
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setDeciding(false);
    }
  };

  const traceByAgent = {};
  if (reviewResult?.execution_trace) {
    for (const item of reviewResult.execution_trace) {
      traceByAgent[item.agent_name] = item;
    }
  }

  const needsApproval =
    reviewResult &&
    (reviewResult.workflow_status === 'AWAITING_APPROVAL' ||
      reviewResult.workflow_status === 'REQUIRES_MANUAL_REVIEW') &&
    !['APPROVED', 'REJECTED'].includes(humanDecisionResult?.approval_status || '');

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Review Execution</h1>
        <p className="mt-1 text-sm text-slate-600">
          Select a synthetic case, choose an autonomy mode, execute the supervisor workflow, and record human approval.
        </p>
      </div>

      <ErrorBanner message={error} />

      {loadingCases ? (
        <LoadingSkeleton rows={4} />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Left: Case Selector & Controls */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
            <h2 className="text-base font-semibold text-slate-900">Workflow Controls</h2>

            <div>
              <label className="block text-xs font-medium text-slate-700">Select Onboarding Case</label>
              <select
                value={selectedCaseId}
                onChange={(e) => setSelectedCaseId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {cases.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.case_reference} — {c.customer_name || 'Unnamed'}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Autonomy Mode</label>
              <select
                value={autonomyMode}
                onChange={(e) => setAutonomyMode(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="HUMAN_APPROVAL_REQUIRED">HUMAN_APPROVAL_REQUIRED</option>
                <option value="HUMAN_REVIEW_ON_EXCEPTION">HUMAN_REVIEW_ON_EXCEPTION</option>
              </select>
            </div>

            {selectedCase && (
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3.5 text-xs space-y-1.5">
                <div className="font-semibold text-slate-800">
                  {selectedCase.customer_profile?.full_name}
                </div>
                <div className="text-slate-600">
                  Account: {selectedCase.account_type} · Docs: {selectedCase.supporting_documents.length} · Risks:{' '}
                  {selectedCase.risk_indicators.length}
                </div>
                <div className="text-slate-500">
                  ID: {selectedCase.identity_details?.document_type} ({selectedCase.identity_details?.document_number})
                </div>
              </div>
            )}

            <button
              type="button"
              disabled={!selectedCaseId || running}
              onClick={handleStartReview}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              <PlayCircle className="h-4 w-4" />
              {running ? 'Running Supervisor Workflow...' : 'Start Multi-Agent Review'}
            </button>
          </div>

          {/* Right: Agent Execution Status & Recommendation */}
          <div className="lg:col-span-2 space-y-6">
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">Agent Execution Status</h2>
                {running ? (
                  <StatusBadge value="RUNNING" />
                ) : reviewResult ? (
                  <StatusBadge value={reviewResult.workflow_status} />
                ) : (
                  <StatusBadge value="PENDING" />
                )}
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {AGENT_LABELS.map(({ key, title }) => {
                  const trace = traceByAgent[key];
                  const statusValue = running ? 'RUNNING' : trace ? trace.status : 'PENDING';
                  return (
                    <div
                      key={key}
                      className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-sm"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-slate-900 flex items-center gap-1.5">
                          <Bot className="h-4 w-4 text-blue-600" />
                          {title}
                        </span>
                        <StatusBadge value={statusValue} />
                      </div>
                      {trace && (
                        <div className="mt-2 text-xs text-slate-500">
                          Attempts: {trace.attempt_count} · Duration: {trace.duration_ms} ms
                          {trace.error_message && (
                            <p className="mt-1 text-rose-600">{trace.error_message}</p>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            {reviewResult && (
              <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="text-base font-semibold text-slate-900">AI Recommendation</h2>
                  <div className="flex items-center gap-2">
                    <StatusBadge
                      value={
                        reviewResult.final_recommendation?.recommendation ||
                        'REFER_FOR_MANUAL_REVIEW'
                      }
                    />
                    <StatusBadge value={reviewResult.approval_status} />
                  </div>
                </div>

                {reviewResult.final_recommendation ? (
                  <div className="space-y-3 text-sm">
                    <p className="text-slate-700">{reviewResult.final_recommendation.explanation}</p>
                    <div className="text-xs text-slate-500">
                      Confidence:{' '}
                      <span className="font-semibold text-slate-800">
                        {(reviewResult.final_recommendation.confidence * 100).toFixed(1)}%
                      </span>
                    </div>
                    {reviewResult.final_recommendation.supporting_findings?.length > 0 && (
                      <div>
                        <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                          Supporting Findings
                        </div>
                        <ul className="mt-1.5 list-disc pl-5 space-y-1 text-slate-700">
                          {reviewResult.final_recommendation.supporting_findings.map((f, idx) => (
                            <li key={idx}>{f}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-sm text-orange-700">{reviewResult.escalation_reason}</p>
                )}

                {needsApproval && (
                  <div className="mt-4 border-t border-slate-200 pt-4 space-y-3">
                    <h3 className="text-sm font-semibold text-slate-900">
                      Human Approval Required
                    </h3>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <input
                        value={reviewerName}
                        onChange={(e) => setReviewerName(e.target.value)}
                        placeholder="Reviewer ID / Name"
                        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                      />
                      <input
                        value={overrideReason}
                        onChange={(e) => setOverrideReason(e.target.value)}
                        placeholder="Override Reason (optional)"
                        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                      />
                    </div>
                    <textarea
                      rows={2}
                      value={decisionNotes}
                      onChange={(e) => setDecisionNotes(e.target.value)}
                      placeholder="Reviewer notes..."
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={deciding}
                        onClick={() => handleHumanDecision('approve')}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                      >
                        <CheckCircle2 className="h-4 w-4" />
                        Approve
                      </button>
                      <button
                        type="button"
                        disabled={deciding}
                        onClick={() => handleHumanDecision('reject')}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-700 disabled:opacity-50"
                      >
                        <XCircle className="h-4 w-4" />
                        Reject
                      </button>
                      <button
                        type="button"
                        disabled={deciding}
                        onClick={() => handleHumanDecision('manual')}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-orange-300 bg-orange-50 px-4 py-2 text-sm font-medium text-orange-800 hover:bg-orange-100 disabled:opacity-50"
                      >
                        <ShieldAlert className="h-4 w-4" />
                        Refer for Manual Review
                      </button>
                    </div>
                  </div>
                )}

                {humanDecisionResult && (
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-900">
                    Recorded <strong>{humanDecisionResult.human_decision}</strong> by{' '}
                    <strong>{humanDecisionResult.human_reviewer}</strong> at{' '}
                    {new Date(humanDecisionResult.decision_timestamp).toLocaleString()}.
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
