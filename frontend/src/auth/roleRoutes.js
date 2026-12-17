export function landingPath(role) {
  if (role === "ADMIN") return "/admin";
  if (role === "OFFICER") return "/officer";
  return role === "STUDENT" ? "/agent" : "/login";
}

export function tokenIsExpired(token) {
  const claims = readTokenClaims(token);
  return !claims || typeof claims.exp !== "number" || claims.exp * 1000 <= Date.now();
}

export function readTokenClaims(token) {
  try {
    const payload = token.split(".")[1];
    const base64 = payload.replace(/-/g, "+").replace(/_/g, "/");
    const normalized = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
    return JSON.parse(atob(normalized));
  } catch {
    return null;
  }
}
