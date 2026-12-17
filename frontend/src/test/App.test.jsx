import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

import { ToastProvider } from '../components/ToastProvider';
import DashboardPage from '../pages/DashboardPage';
import OnboardingCasesPage from '../pages/OnboardingCasesPage';
import CreateCasePage from '../pages/CreateCasePage';
import ReviewExecutionPage from '../pages/ReviewExecutionPage';
import * as api from '../services/api';

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    onboardingCaseService: {
      listCases: vi.fn(),
      getCase: vi.fn(),
      createCase: vi.fn(),
      uploadCaseJson: vi.fn(),
    },
    reviewService: {
      listReviews: vi.fn(),
      triggerReview: vi.fn(),
      approveReview: vi.fn(),
      rejectReview: vi.fn(),
      requestManualReview: vi.fn(),
      getReviewTrace: vi.fn(),
      getReviewAudit: vi.fn(),
    },
  };
});

function renderWithProviders(ui, initialEntries = ['/']) {
  return render(
    <ToastProvider>
      <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
    </ToastProvider>
  );
}

describe('Multi-Agent Onboarding Case Reviewer Frontend', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders Dashboard metrics and recent review activity', async () => {
    api.onboardingCaseService.listCases.mockResolvedValue([
      { id: 'c1', case_reference: 'SYN-CASE-001', status: 'READY_FOR_REVIEW' },
      { id: 'c2', case_reference: 'SYN-CASE-002', status: 'READY_FOR_REVIEW' },
    ]);
    api.reviewService.listReviews.mockResolvedValue([
      {
        review_id: 'r1',
        case_id: 'c1',
        case_reference: 'SYN-CASE-001',
        customer_name: 'Elena Vance-Sterling',
        autonomy_mode: 'HUMAN_APPROVAL_REQUIRED',
        workflow_status: 'AWAITING_APPROVAL',
        recommendation: 'APPROVE',
        approval_status: 'PENDING_APPROVAL',
      },
    ]);

    renderWithProviders(<DashboardPage />);

    expect(await screen.findByText('Onboarding Review Dashboard')).toBeInTheDocument();
    expect(await screen.findByText('Elena Vance-Sterling')).toBeInTheDocument();
    expect(screen.getByText('Total Onboarding Cases')).toBeInTheDocument();
    expect(screen.getByText('Pending Reviews')).toBeInTheDocument();
  });

  it('renders Case List and filters cases by search input', async () => {
    api.onboardingCaseService.listCases.mockResolvedValue([
      {
        id: 'c1',
        case_reference: 'SYN-CASE-001',
        customer_name: 'Elena Vance-Sterling',
        account_type: 'PERSONAL_CHECKING',
        autonomy_mode: 'HUMAN_APPROVAL_REQUIRED',
        status: 'READY_FOR_REVIEW',
        document_count: 3,
        risk_indicator_count: 0,
      },
      {
        id: 'c2',
        case_reference: 'SYN-CASE-002',
        customer_name: 'Marcus Thorne-Keller',
        account_type: 'PERSONAL_SAVINGS',
        autonomy_mode: 'HUMAN_REVIEW_ON_EXCEPTION',
        status: 'READY_FOR_REVIEW',
        document_count: 3,
        risk_indicator_count: 1,
      },
    ]);

    renderWithProviders(<OnboardingCasesPage />);

    expect(await screen.findByText('SYN-CASE-001')).toBeInTheDocument();
    expect(screen.getByText('SYN-CASE-002')).toBeInTheDocument();

    const searchInput = screen.getByPlaceholderText(/Search by case reference/i);
    await userEvent.type(searchInput, 'Marcus');

    expect(screen.queryByText('SYN-CASE-001')).not.toBeInTheDocument();
    expect(screen.getByText('SYN-CASE-002')).toBeInTheDocument();
  });

  it('submits Create Case form and calls createCase API', async () => {
    api.onboardingCaseService.createCase.mockResolvedValue({
      id: 'c-new',
      case_reference: 'SYN-CASE-999',
    });

    renderWithProviders(
      <Routes>
        <Route path="/cases/new" element={<CreateCasePage />} />
        <Route path="/cases/:caseId" element={<div>Case Details View</div>} />
      </Routes>,
      ['/cases/new']
    );

    await userEvent.type(screen.getByPlaceholderText('Full Name (Fictional)'), 'Ava Synthetic');
    await userEvent.type(screen.getByPlaceholderText('Email (@example.test)'), 'ava@example.test');
    await userEvent.type(screen.getByPlaceholderText('Synthetic ID Number'), 'SYN-ID-100');
    await userEvent.type(screen.getByPlaceholderText('Issuing Country'), 'US');
    await userEvent.type(screen.getByPlaceholderText('Street Line 1'), '100 Main St');
    await userEvent.type(screen.getByPlaceholderText('City'), 'Austin');
    await userEvent.type(screen.getByPlaceholderText('Postal Code'), '78701');

    await userEvent.click(screen.getByRole('button', { name: /Create Synthetic Case/i }));

    await waitFor(() => {
      expect(api.onboardingCaseService.createCase).toHaveBeenCalledTimes(1);
    });
    expect(await screen.findByText('Case Details View')).toBeInTheDocument();
  });

  it('displays API error banner when loading cases fails', async () => {
    api.onboardingCaseService.listCases.mockRejectedValue({
      response: { data: { error: { message: 'Backend database unavailable' } } },
    });

    renderWithProviders(<OnboardingCasesPage />);

    expect(await screen.findByText('Backend database unavailable')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
  });

  it('executes review, displays agent status & recommendation, and handles human approval', async () => {
    api.onboardingCaseService.listCases.mockResolvedValue([
      { id: 'c1', case_reference: 'SYN-CASE-001', customer_name: 'Elena Vance-Sterling' },
    ]);
    api.onboardingCaseService.getCase.mockResolvedValue({
      id: 'c1',
      case_reference: 'SYN-CASE-001',
      account_type: 'PERSONAL_CHECKING',
      autonomy_mode: 'HUMAN_APPROVAL_REQUIRED',
      customer_profile: { full_name: 'Elena Vance-Sterling' },
      identity_details: { document_type: 'PASSPORT', document_number: 'SYN-P-904812' },
      supporting_documents: [{ id: 'd1' }],
      risk_indicators: [],
    });
    api.reviewService.triggerReview.mockResolvedValue({
      review_id: 'rev-1',
      case_id: 'c1',
      case_reference: 'SYN-CASE-001',
      autonomy_mode: 'HUMAN_APPROVAL_REQUIRED',
      workflow_status: 'AWAITING_APPROVAL',
      approval_status: 'PENDING_APPROVAL',
      requires_human_approval: true,
      execution_trace: [
        { agent_name: 'DocumentCompletenessAgent', status: 'SUCCESS', attempt_count: 1, duration_ms: 120 },
        { agent_name: 'IdentityConsistencyAgent', status: 'SUCCESS', attempt_count: 1, duration_ms: 110 },
        { agent_name: 'RiskIndicatorAgent', status: 'SUCCESS', attempt_count: 1, duration_ms: 105 },
        { agent_name: 'RecommendationAgent', status: 'SUCCESS', attempt_count: 1, duration_ms: 140 },
      ],
      final_recommendation: {
        recommendation: 'APPROVE',
        explanation: 'All synthetic documents and identity checks passed.',
        supporting_findings: ['Documents complete', 'Identity consistent'],
        confidence: 0.96,
        requires_human_review: true,
      },
    });
    api.reviewService.approveReview.mockResolvedValue({
      review_id: 'rev-1',
      workflow_status: 'COMPLETED',
      human_decision: 'APPROVED',
      approval_status: 'APPROVED',
      human_reviewer: 'compliance.analyst',
      decision_timestamp: '2026-12-17T13:35:00Z',
    });

    renderWithProviders(<ReviewExecutionPage />);

    const startBtn = await screen.findByRole('button', { name: /Start Multi-Agent Review/i });
    await userEvent.click(startBtn);

    expect(
      await screen.findByText('All synthetic documents and identity checks passed.')
    ).toBeInTheDocument();
    expect(screen.getByText('96.0%')).toBeInTheDocument();
    expect(screen.getByText('Human Approval Required')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: /^Approve$/i }));

    await waitFor(() => {
      expect(api.reviewService.approveReview).toHaveBeenCalledWith(
        'rev-1',
        expect.objectContaining({ reviewer: 'compliance.analyst' })
      );
    });
    expect(await screen.findByText(/Recorded human decision: APPROVED/i)).toBeInTheDocument();
  });
});
