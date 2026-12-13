import {
  BrowserRouter,
  Link,
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { useAuth } from "./auth-context";
import { AppProviders } from "./providers";
import { AppLayout } from "../components/layout/AppLayout";
import { LoginPage } from "../features/auth/pages/LoginPage";
import { RegisterPage } from "../features/auth/pages/RegisterPage";
import { DiscoverPage } from "../features/events/pages/DiscoverPage";
import { EventDetailPage } from "../features/events/pages/EventDetailPage";
import { BookingsPage } from "../features/bookings/pages/BookingsPage";
import { AdminEventsPage } from "../features/admin-events/pages/AdminEventsPage";

function RequireAuthentication() {
  const auth = useAuth();
  const location = useLocation();
  if (auth.status === "loading") {
    return <SessionLoading />;
  }
  if (auth.status === "anonymous") {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: location.pathname, expired: auth.expired }}
      />
    );
  }
  return <Outlet />;
}

function SessionLoading() {
  return (
    <main className="auth-loading" aria-busy="true">
      <span className="spinner" aria-hidden="true" />
      Checking your session…
    </main>
  );
}

function RequireAdministrator() {
  const { user } = useAuth();
  if (user?.role !== "admin") {
    return (
      <main className="page wrap">
        <h1>Access denied</h1>
        <p className="muted">This area is available to event administrators.</p>
        <Link className="button button--secondary" to="/events">
          Return to events
        </Link>
      </main>
    );
  }
  return <Outlet />;
}

function SignedOutOnly({ children }: { children: React.ReactNode }) {
  const { status } = useAuth();
  if (status === "loading") return <SessionLoading />;
  return status === "authenticated" ? (
    <Navigate to="/events" replace />
  ) : (
    <>{children}</>
  );
}

function AppRoutes() {
  return (
    <Routes>
      <Route
        path="/login"
        element={
          <SignedOutOnly>
            <LoginPage />
          </SignedOutOnly>
        }
      />
      <Route
        path="/register"
        element={
          <SignedOutOnly>
            <RegisterPage />
          </SignedOutOnly>
        }
      />
      <Route element={<RequireAuthentication />}>
        <Route element={<AppLayout />}>
          <Route index element={<Navigate to="/events" replace />} />
          <Route path="/events" element={<DiscoverPage />} />
          <Route path="/events/:eventId" element={<EventDetailPage />} />
          <Route path="/bookings" element={<BookingsPage />} />
          <Route element={<RequireAdministrator />}>
            <Route path="/admin" element={<AdminEventsPage />} />
          </Route>
        </Route>
      </Route>
      <Route
        path="*"
        element={
          <main className="page wrap">
            <h1>Page not found</h1>
            <Link to="/events">Go to events</Link>
          </main>
        }
      />
    </Routes>
  );
}

export function App() {
  return (
    <AppProviders>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AppProviders>
  );
}
