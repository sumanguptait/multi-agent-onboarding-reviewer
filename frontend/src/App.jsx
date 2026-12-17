import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import { ToastProvider } from './components/ToastProvider';
import DashboardPage from './pages/DashboardPage';
import OnboardingCasesPage from './pages/OnboardingCasesPage';
import CreateCasePage from './pages/CreateCasePage';
import CaseDetailsPage from './pages/CaseDetailsPage';
import ReviewExecutionPage from './pages/ReviewExecutionPage';
import AgentFindingsPage from './pages/AgentFindingsPage';
import ReviewHistoryPage from './pages/ReviewHistoryPage';
import AuditHistoryPage from './pages/AuditHistoryPage';

export default function App() {
  return (
    <ToastProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/cases" element={<OnboardingCasesPage />} />
            <Route path="/cases/new" element={<CreateCasePage />} />
            <Route path="/cases/:caseId" element={<CaseDetailsPage />} />
            <Route path="/reviews/execute" element={<ReviewExecutionPage />} />
            <Route path="/findings" element={<AgentFindingsPage />} />
            <Route path="/reviews/history" element={<ReviewHistoryPage />} />
            <Route path="/audit" element={<AuditHistoryPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ToastProvider>
  );
}
