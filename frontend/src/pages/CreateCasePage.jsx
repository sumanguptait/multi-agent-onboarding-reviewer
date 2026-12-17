import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Trash2 } from 'lucide-react';
import { extractErrorMessage, onboardingCaseService } from '../services/api';
import { useToast } from '../components/ToastProvider';
import { ErrorBanner } from '../components/Feedback';

export default function CreateCasePage() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const [form, setForm] = useState({
    case_reference: `SYN-CASE-${Math.floor(100 + Math.random() * 900)}`,
    autonomy_mode: 'HUMAN_APPROVAL_REQUIRED',
    account_type: 'PERSONAL_CHECKING',
    notes: '',
    customer_profile: {
      full_name: '',
      date_of_birth: '1990-01-15',
      email: '',
      phone: '+1-555-0100',
      nationality: 'US',
      tax_residency_country: 'US',
    },
    identity_details: {
      document_type: 'PASSPORT',
      document_number: '',
      issuing_country: 'US',
      issue_date: '2022-01-01',
      expiry_date: '2032-01-01',
      national_id_last4: '0000',
      verified_name_on_id: '',
      verified_dob_on_id: '1990-01-15',
    },
    address_details: {
      street_line1: '',
      street_line2: '',
      city: '',
      state_province: '',
      postal_code: '',
      country: 'US',
      residency_months: 24,
    },
    employment_details: {
      employment_status: 'EMPLOYED',
      employer_name: '',
      occupation: '',
      annual_income_usd: 85000,
      source_of_funds: 'SALARY',
    },
    supporting_documents: [
      {
        document_type: 'PASSPORT',
        file_name: 'passport_synthetic.pdf',
        document_status: 'PRESENT',
      },
    ],
    risk_indicators: [],
  });

  const updateSection = (section, field, value) => {
    setForm((prev) => ({
      ...prev,
      [section]: {
        ...prev[section],
        [field]: value,
      },
    }));
  };

  const addDocument = () => {
    setForm((prev) => ({
      ...prev,
      supporting_documents: [
        ...prev.supporting_documents,
        { document_type: 'UTILITY_BILL', file_name: '', document_status: 'PRESENT' },
      ],
    }));
  };

  const removeDocument = (idx) => {
    setForm((prev) => ({
      ...prev,
      supporting_documents: prev.supporting_documents.filter((_, i) => i !== idx),
    }));
  };

  const updateDocument = (idx, field, value) => {
    setForm((prev) => ({
      ...prev,
      supporting_documents: prev.supporting_documents.map((d, i) =>
        i === idx ? { ...d, [field]: value } : d
      ),
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      const payload = {
        ...form,
        address_details: {
          ...form.address_details,
          residency_months: Number(form.address_details.residency_months) || 0,
        },
        employment_details: {
          ...form.employment_details,
          annual_income_usd: Number(form.employment_details.annual_income_usd) || 0,
        },
      };
      const created = await onboardingCaseService.createCase(payload);
      addToast(`Created synthetic case ${created.case_reference}`, 'success');
      navigate(`/cases/${created.id}`);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Create Synthetic Onboarding Case</h1>
        <p className="mt-1 text-sm text-slate-600">
          Enter fictional customer and KYC attributes. Never enter real customer PII.
        </p>
      </div>

      <ErrorBanner message={error} />

      <form onSubmit={handleSubmit} className="space-y-6">
        <section className="rounded-xl border border-slate-200 bg-white p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Case Metadata</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-700">Case Reference</label>
              <input
                required
                value={form.case_reference}
                onChange={(e) => setForm({ ...form, case_reference: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Account Type</label>
              <select
                value={form.account_type}
                onChange={(e) => setForm({ ...form, account_type: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="PERSONAL_CHECKING">PERSONAL_CHECKING</option>
                <option value="PERSONAL_SAVINGS">PERSONAL_SAVINGS</option>
                <option value="BUSINESS_CHECKING">BUSINESS_CHECKING</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Autonomy Mode</label>
              <select
                value={form.autonomy_mode}
                onChange={(e) => setForm({ ...form, autonomy_mode: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="HUMAN_APPROVAL_REQUIRED">HUMAN_APPROVAL_REQUIRED</option>
                <option value="HUMAN_REVIEW_ON_EXCEPTION">HUMAN_REVIEW_ON_EXCEPTION</option>
              </select>
            </div>
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Customer Profile</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <input
              required
              placeholder="Full Name (Fictional)"
              value={form.customer_profile.full_name}
              onChange={(e) => updateSection('customer_profile', 'full_name', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              type="date"
              value={form.customer_profile.date_of_birth}
              onChange={(e) => updateSection('customer_profile', 'date_of_birth', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              type="email"
              placeholder="Email (@example.test)"
              value={form.customer_profile.email}
              onChange={(e) => updateSection('customer_profile', 'email', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Phone"
              value={form.customer_profile.phone}
              onChange={(e) => updateSection('customer_profile', 'phone', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Nationality (e.g. US)"
              value={form.customer_profile.nationality}
              onChange={(e) => updateSection('customer_profile', 'nationality', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Tax Residency Country"
              value={form.customer_profile.tax_residency_country}
              onChange={(e) =>
                updateSection('customer_profile', 'tax_residency_country', e.target.value)
              }
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Identity & Address</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <input
              required
              placeholder="ID Document Type (e.g. PASSPORT)"
              value={form.identity_details.document_type}
              onChange={(e) => updateSection('identity_details', 'document_type', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Synthetic ID Number"
              value={form.identity_details.document_number}
              onChange={(e) => updateSection('identity_details', 'document_number', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Issuing Country"
              value={form.identity_details.issuing_country}
              onChange={(e) => updateSection('identity_details', 'issuing_country', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Street Line 1"
              value={form.address_details.street_line1}
              onChange={(e) => updateSection('address_details', 'street_line1', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="City"
              value={form.address_details.city}
              onChange={(e) => updateSection('address_details', 'city', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Postal Code"
              value={form.address_details.postal_code}
              onChange={(e) => updateSection('address_details', 'postal_code', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Employment & Source of Funds</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <input
              required
              placeholder="Employment Status"
              value={form.employment_details.employment_status}
              onChange={(e) =>
                updateSection('employment_details', 'employment_status', e.target.value)
              }
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="Employer Name"
              value={form.employment_details.employer_name}
              onChange={(e) => updateSection('employment_details', 'employer_name', e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Source of Funds"
              value={form.employment_details.source_of_funds}
              onChange={(e) =>
                updateSection('employment_details', 'source_of_funds', e.target.value)
              }
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Supporting Documents</h2>
            <button
              type="button"
              onClick={addDocument}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Document
            </button>
          </div>
          <div className="space-y-3">
            {form.supporting_documents.map((doc, idx) => (
              <div key={idx} className="grid grid-cols-1 gap-3 sm:grid-cols-4 items-center">
                <input
                  required
                  placeholder="Document Type"
                  value={doc.document_type}
                  onChange={(e) => updateDocument(idx, 'document_type', e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  placeholder="File Name"
                  value={doc.file_name || ''}
                  onChange={(e) => updateDocument(idx, 'file_name', e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <select
                  value={doc.document_status}
                  onChange={(e) => updateDocument(idx, 'document_status', e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="PRESENT">PRESENT</option>
                  <option value="MISSING">MISSING</option>
                  <option value="EXPIRED">EXPIRED</option>
                  <option value="UNREADABLE">UNREADABLE</option>
                </select>
                <button
                  type="button"
                  onClick={() => removeDocument(idx)}
                  className="inline-flex items-center justify-center rounded-lg border border-rose-200 p-2 text-rose-600 hover:bg-rose-50"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        </section>

        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={() => navigate('/cases')}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {submitting ? 'Creating...' : 'Create Synthetic Case'}
          </button>
        </div>
      </form>
    </div>
  );
}
