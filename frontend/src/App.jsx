import { BrowserRouter, Routes, Route, Navigate, useNavigate } from "react-router-dom";
import { useDispatch, useSelector } from "react-redux";
import { useEffect } from "react";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import AgentInterface from "./components/AgentInterface";
import RoleDashboard from "./pages/RoleDashboard";
import { AccessibilityProvider } from "./accessibility/AccessibilityContext";
import { logout } from "./redux/authSlice";
import { api } from "./services/api";
import { landingPath } from "./auth/roleRoutes";

function ProtectedRoute({ children, roles }) {
  const { token, user } = useSelector((s) => s.auth);
  if (!token || !user) {
    return <Navigate to="/login" replace />;
  }
  if (!roles.includes(user.role)) return <AccessDenied />;
  return children;
}

function AccessDenied() {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  return (
    <main className="max-w-xl mx-auto p-6" role="alert">
      <h1 className="text-2xl font-bold mb-2">Access denied</h1>
      <p className="mb-4">Your account does not have permission to view this page.</p>
      <button className="underline" onClick={() => { dispatch(logout()); navigate("/login", { replace: true }); }}>Log out</button>
    </main>
  );
}

function HomeRedirect() {
  const { token, user } = useSelector((s) => s.auth);
  return <Navigate to={token && user ? landingPath(user.role) : "/login"} replace />;
}

function GuestRoute({ children }) {
  const { token, user } = useSelector((s) => s.auth);
  return token && user ? <Navigate to={landingPath(user.role)} replace /> : children;
}

function AuthCacheReset() {
  const token = useSelector((s) => s.auth.token);
  const dispatch = useDispatch();
  useEffect(() => {
    dispatch(api.util.resetApiState());
  }, [token, dispatch]);
  return null;
}

export default function App() {
  return (
    <AccessibilityProvider>
      <BrowserRouter>
        <AuthCacheReset />
        <a href="#main-content" className="skip-link">Skip to main content</a>
        <div id="main-content" tabIndex="-1">
          <Routes>
            <Route path="/" element={<HomeRedirect />} />
            <Route path="/login" element={<GuestRoute><Login /></GuestRoute>} />
            <Route path="/register" element={<GuestRoute><Register /></GuestRoute>} />
            <Route
              path="/agent"
              element={
                <ProtectedRoute roles={["STUDENT"]}>
                  <AgentInterface />
                </ProtectedRoute>
              }
            />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute roles={["STUDENT"]}>
                  <Dashboard />
                </ProtectedRoute>
              }
            />
            <Route path="/admin" element={<ProtectedRoute roles={["ADMIN"]}><RoleDashboard role="ADMIN" /></ProtectedRoute>} />
            <Route path="/officer" element={<ProtectedRoute roles={["OFFICER"]}><RoleDashboard role="OFFICER" /></ProtectedRoute>} />
            <Route path="*" element={<HomeRedirect />} />
          </Routes>
        </div>
      </BrowserRouter>
    </AccessibilityProvider>
  );
}
