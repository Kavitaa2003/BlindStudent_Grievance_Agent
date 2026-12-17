import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useDispatch } from "react-redux";
import AccessibleInput from "../components/AccessibleInput";
import AccessibleButton from "../components/AccessibleButton";
import { useLoginMutation } from "../services/api";
import { setCredentials } from "../redux/authSlice";
import { landingPath } from "../auth/roleRoutes";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [login, { isLoading }] = useLoginMutation();
  const dispatch = useDispatch();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      const result = await login({ email, password }).unwrap();
      dispatch(setCredentials(result));
      navigate(landingPath(result.user?.role), { replace: true });
    } catch (err) {
      setError(err?.data?.detail || "Login failed. Please check your credentials.");
    }
  };

  return (
    <main className="max-w-md mx-auto p-6">
      <h1 className="text-2xl font-bold mb-4">Log in</h1>
      <form onSubmit={handleSubmit}>
        <AccessibleInput id="email" label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        <AccessibleInput id="password" label="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        {error && <p role="alert" className="text-red-600 mb-3">{error}</p>}
        <AccessibleButton type="submit" disabled={isLoading} ariaLabel="Log in">
          {isLoading ? "Logging in…" : "Log in"}
        </AccessibleButton>
      </form>
      <p className="mt-4">
        Don't have an account? <Link to="/register" className="text-brand-600 underline">Register</Link>
      </p>
      <p className="mt-2 text-sm text-gray-600">
        Demo: student@example.com / Student@123
      </p>
    </main>
  );
}
