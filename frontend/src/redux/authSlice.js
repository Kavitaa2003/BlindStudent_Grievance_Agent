import { createSlice } from "@reduxjs/toolkit";
import { readTokenClaims, tokenIsExpired } from "../auth/roleRoutes";

function readStoredSession() {
  const token = localStorage.getItem("token");
  try {
    const user = JSON.parse(localStorage.getItem("user") || "null");
    const claims = token && readTokenClaims(token);
    if (!token || tokenIsExpired(token) || !user?.userId || claims?.sub !== user.userId || !["STUDENT", "OFFICER", "ADMIN"].includes(claims?.role)) {
      throw new Error("Invalid session");
    }
    return { token, user: { ...user, role: claims.role } };
  } catch {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    return { token: null, user: null };
  }
}

const initialState = readStoredSession();

const authSlice = createSlice({
  name: "auth",
  initialState,
  reducers: {
    setCredentials: (state, action) => {
      const { access_token, user } = action.payload;
      state.token = access_token;
      const claims = readTokenClaims(access_token);
      state.user = { ...user, role: claims?.role };
      localStorage.setItem("token", access_token);
      localStorage.setItem("user", JSON.stringify(state.user));
    },
    logout: (state) => {
      state.token = null;
      state.user = null;
      localStorage.removeItem("token");
      localStorage.removeItem("user");
    },
  },
});

export const { setCredentials, logout } = authSlice.actions;
export default authSlice.reducer;
