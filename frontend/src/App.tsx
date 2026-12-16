import { Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { AppProvider } from './context/AppContext';
import { AssistantPage } from './pages/AssistantPage';
import { CashFlowPage } from './pages/CashFlowPage';
import { CreditPage } from './pages/CreditPage';
import { DashboardPage } from './pages/DashboardPage';
import { InventoryPage } from './pages/InventoryPage';
import { PrivacySettingsPage } from './pages/PrivacySettingsPage';
import { ReportsPage } from './pages/ReportsPage';
import { StressTestsPage } from './pages/StressTestsPage';
import { TwinPage } from './pages/TwinPage';
import { WelcomePage } from './pages/WelcomePage';
import { WhatIfPage } from './pages/WhatIfPage';

export default function App() {
  return (
    <AppProvider>
      <Layout>
        <Routes>
          <Route path="/" element={<WelcomePage />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/twin" element={<TwinPage />} />
          <Route path="/what-if" element={<WhatIfPage />} />
          <Route path="/credit" element={<CreditPage />} />
          <Route path="/cash-flow" element={<CashFlowPage />} />
          <Route path="/inventory" element={<InventoryPage />} />
          <Route path="/stress-tests" element={<StressTestsPage />} />
          <Route path="/assistant" element={<AssistantPage />} />
          <Route path="/privacy" element={<PrivacySettingsPage />} />
          <Route path="/settings" element={<PrivacySettingsPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </AppProvider>
  );
}
