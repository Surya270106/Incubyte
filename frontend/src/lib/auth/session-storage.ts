const ACCESS_TOKEN_KEY = "incubyte.access-token";

export function readAccessToken(): string | null {
  return typeof window === "undefined"
    ? null
    : window.sessionStorage.getItem(ACCESS_TOKEN_KEY);
}

export function storeAccessToken(token: string): void {
  window.sessionStorage.setItem(ACCESS_TOKEN_KEY, token);
}

export function clearAccessToken(): void {
  if (typeof window !== "undefined")
    window.sessionStorage.removeItem(ACCESS_TOKEN_KEY);
}
