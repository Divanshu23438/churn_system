import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Layout } from './components/Layout';
import { Overview } from './pages/Overview';
import { ChurnAnalytics } from './pages/ChurnAnalytics';
import { RiskAnalysis } from './pages/RiskAnalysis';
import { CustomerManagement } from './pages/CustomerManagement';
import { ChurnPrediction } from './pages/ChurnPrediction';
import { RetentionRecommendations } from './pages/RetentionRecommendations';
import { ModelPerformance } from './pages/ModelPerformance';

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Overview />} />
          <Route path="overview" element={<Overview />} />
          <Route path="analytics" element={<ChurnAnalytics />} />
          <Route path="risk-analysis" element={<RiskAnalysis />} />
          <Route path="customers" element={<CustomerManagement />} />
          <Route path="predict" element={<ChurnPrediction />} />
          <Route path="recommendations" element={<RetentionRecommendations />} />
          <Route path="model-performance" element={<ModelPerformance />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
