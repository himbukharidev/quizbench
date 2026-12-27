import { lazy, Suspense, type ReactNode } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { PageLoader } from './components/Feedback';
import { Logo } from './components/Logo';
import { useAuth } from './context/AuthContext';

const LoginPage = lazy(() => import('./pages/LoginPage'));
const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const QuizOverviewPage = lazy(() => import('./pages/QuizOverviewPage'));
const AttemptPage = lazy(() => import('./pages/AttemptPage'));
const ResultPage = lazy(() => import('./pages/ResultPage'));
const HistoryPage = lazy(() => import('./pages/HistoryPage'));
const CareerRecommendationPage = lazy(() => import('./pages/CareerRecommendationPage'));
const ModelPage = lazy(() => import('./pages/ModelPage'));
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'));

function FullScreenLoader({ label = 'Opening your desk…' }: { label?: string }) {
  return (
    <div className="app-loading">
      <Logo asLink={false} />
      <PageLoader label={label} />
    </div>
  );
}

function ProtectedOnly({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();

  if (status === 'loading') return <FullScreenLoader />;
  if (status !== 'authenticated') {
    const from = `${location.pathname}${location.search}${location.hash}`;
    return <Navigate to="/login" replace state={{ from }} />;
  }
  return <>{children}</>;
}

function ProtectedLayout() {
  return (
    <ProtectedOnly>
      <AppShell />
    </ProtectedOnly>
  );
}

export default function App() {
  return (
    <Routes>
      <Route
        path="/login"
        element={
          <Suspense fallback={<FullScreenLoader label="Loading the login page…" />}>
            <LoginPage />
          </Suspense>
        }
      />
      <Route element={<ProtectedLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="quiz/:quizId" element={<QuizOverviewPage />} />
        <Route path="result/:attemptId" element={<ResultPage />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="career" element={<CareerRecommendationPage />} />
        <Route path="model" element={<ModelPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
      <Route
        path="/attempt/:attemptId"
        element={
          <ProtectedOnly>
            <Suspense fallback={<FullScreenLoader label="Loading your attempt…" />}>
              <AttemptPage />
            </Suspense>
          </ProtectedOnly>
        }
      />
    </Routes>
  );
}
