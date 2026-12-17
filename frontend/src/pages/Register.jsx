import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useDispatch } from "react-redux";
import AccessibleInput from "../components/AccessibleInput";
import AccessibleButton from "../components/AccessibleButton";
import { useRegisterMutation } from "../services/api";
import { setCredentials } from "../redux/authSlice";
import { landingPath } from "../auth/roleRoutes";

export default function Register() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isBlindOrVisuallyImpaired, setIsBlindOrVisuallyImpaired] = useState(false);
  const [error, setError] = useState("");
  const [register, { isLoading }] = useRegisterMutation();
  const dispatch = useDispatch();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      const result = await register({
        name, email, password, isBlindOrVisuallyImpaired,
      }).unwrap();
      dispatch(setCredentials(result));
      navigate(landingPath(result.user?.role), { replace: true });
    } catch (err) {
      setError(err?.data?.detail || "Registration failed.");
    }
  };

  return (
    <main className="max-w-md mx-auto p-6">
      <h1 className="text-2xl font-bold mb-4">Create your account</h1>
      <form onSubmit={handleSubmit}>
        <AccessibleInput id="name" label="Full name" value={name} onChange={(e) => setName(e.target.value)} required />
        <AccessibleInput id="email" label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        <AccessibleInput id="password" label="Password (min 8 characters)" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
        <div className="mb-4 flex items-center gap-2">
          <input
            id="blind"
            type="checkbox"
            checked={isBlindOrVisuallyImpaired}
            onChange={(e) => setIsBlindOrVisuallyImpaired(e.target.checked)}
          />
          <label htmlFor="blind">I am blind or visually impaired</label>
        </div>
        {error && <p role="alert" className="text-red-600 mb-3">{error}</p>}
        <AccessibleButton type="submit" disabled={isLoading} ariaLabel="Create account">
          {isLoading ? "Creating account…" : "Create account"}
        </AccessibleButton>
      </form>
      <p className="mt-4">
        Already have an account? <Link to="/login" className="text-brand-600 underline">Log in</Link>
      </p>
    </main>
  );
}
