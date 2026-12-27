import { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ClaimProvider } from './context/ClaimContext';
import { ToastProvider } from './context/ToastContext';
import { PublicLayout } from './components/layout/PublicLayout';
import { AppLayout } from './components/layout/AppLayout';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { AuthErrorBoundary } from './components/common/AuthErrorBoundary';

// Route-level code splitting for secondary and authenticated routes
const HowItWorksPage = lazy(() => import('./pages/HowItWorksPage').then((m) => ({ default: m.HowItWorksPage })));
const PrivacyPage = lazy(() => import('./pages/PrivacyPage').then((m) => ({ default: m.PrivacyPage })));
const GuestPage = lazy(() => import('./pages/GuestPage').then((m) => ({ default: m.GuestPage })));
const UserDashboardPage = lazy(() => import('./pages/UserDashboardPage').then((m) => ({ default: m.UserDashboardPage })));
const ProductsPage = lazy(() => import('./pages/ProductsPage').then((m) => ({ default: m.ProductsPage })));
const AddProductPage = lazy(() => import('./pages/ProductsPage').then((m) => ({ default: m.AddProductPage })));
const ProductPassportPage = lazy(() => import('./pages/ProductPassportPage').then((m) => ({ default: m.ProductPassportPage })));
const DocumentVaultPage = lazy(() => import('./pages/DocumentVaultPage').then((m) => ({ default: m.DocumentVaultPage })));
const ClaimsListPage = lazy(() => import('./pages/ClaimsListPage').then((m) => ({ default: m.ClaimsListPage })));
const ClaimDetailPage = lazy(() => import('./pages/ClaimDetailPage').then((m) => ({ default: m.ClaimDetailPage })));
const ClaimWorkflowPage = lazy(() => import('./pages/ClaimWorkflowPage').then((m) => ({ default: m.ClaimWorkflowPage })));
const RemindersPage = lazy(() => import('./pages/RemindersPage').then((m) => ({ default: m.RemindersPage })));
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })));

function RouteFallback() {
  return (
    <div style={{ padding: 48, display: 'flex', justifyContent: 'center' }}>
      <div className="spinner" aria-label="Loading page..." />
    </div>
  );
}

function Protected({ children }) {
  const { isAuthenticated, checking } = useAuth();
  if (checking) {
    return (
      <div className="auth-viewport">
        <div className="spinner" aria-label="Checking session..." />
      </div>
    );
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return <AppLayout>{children}</AppLayout>;
}

function AppRoutes() {
  return (
    <Suspense fallback={<RouteFallback />}>
      <Routes>
        {/* Public pages */}
        <Route path="/" element={<PublicLayout><LandingPage /></PublicLayout>} />
        <Route path="/how-it-works" element={<PublicLayout><HowItWorksPage /></PublicLayout>} />
        <Route path="/privacy" element={<PublicLayout><PrivacyPage /></PublicLayout>} />
        <Route path="/login" element={<AuthErrorBoundary><LoginPage /></AuthErrorBoundary>} />
        <Route path="/register" element={<AuthErrorBoundary><RegisterPage /></AuthErrorBoundary>} />
        <Route path="/guest" element={<GuestPage />} />

        {/* Authenticated pages */}
        <Route path="/dashboard" element={<Protected><UserDashboardPage /></Protected>} />
        <Route path="/products" element={<Protected><ProductsPage /></Protected>} />
        <Route path="/products/new" element={<Protected><AddProductPage /></Protected>} />
        <Route path="/products/:productId" element={<Protected><ProductPassportPage /></Protected>} />
        <Route path="/claims" element={<Protected><ClaimsListPage /></Protected>} />
        <Route path="/claims/new" element={<Protected><ClaimWorkflowPage /></Protected>} />
        <Route path="/claims/:claimId" element={<Protected><ClaimDetailPage /></Protected>} />
        <Route path="/vault" element={<Protected><DocumentVaultPage /></Protected>} />
        <Route path="/reminders" element={<Protected><RemindersPage /></Protected>} />
        <Route path="/settings" element={<Protected><SettingsPage /></Protected>} />

        {/* Custom 404 */}
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <ClaimProvider>
            <BrowserRouter>
              <AppRoutes />
            </BrowserRouter>
          </ClaimProvider>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
