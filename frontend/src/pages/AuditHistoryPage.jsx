import { useEffect, useState } from 'react';
import { ClipboardCheck } from 'lucide-react';
import { auditService, extractErrorMessage } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import { EmptyState, ErrorBanner, LoadingSkeleton } from '../components/Feedback';

export default function AuditHistoryPage() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadEvents = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await auditService.listAuditEvents();
      setEvents(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEvents();
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Audit History</h1>
        <p className="mt-1 text-sm text-slate-600">
          Immutable log of case lifecycle events, supervisor runs, and human approval actions.
        </p>
      </div>

      <ErrorBanner message={error} onRetry={loadEvents} />

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : events.length === 0 ? (
        <EmptyState
          icon={ClipboardCheck}
          title="No audit events recorded"
          description="Audit events are logged automatically when cases are created, reviewed, or approved."
        />
      ) : (
        <div className="space-y-3">
          {events.map((ev) => (
            <div
              key={ev.id}
              className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <StatusBadge value={ev.event_type} />
                  {ev.case_reference && (
                    <span className="text-xs font-semibold text-blue-600">{ev.case_reference}</span>
                  )}
                </div>
                <span className="text-xs text-slate-500">
                  {new Date(ev.created_at).toLocaleString()} · {ev.actor_type}: {ev.actor_id}
                </span>
              </div>
              <p className="mt-2 text-sm text-slate-800">{ev.summary}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
