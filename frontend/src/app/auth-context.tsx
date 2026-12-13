import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { authApi } from "../lib/api/api";
import { setUnauthorizedHandler } from "../lib/api/client";
import type { ApiError } from "../lib/api/errors";
import {
  clearAccessToken,
  readAccessToken,
  storeAccessToken,
} from "../lib/auth/session-storage";
import { queryKeys } from "../lib/query/keys";
import type {
  LoginRequest,
  LoginResponse,
  RegistrationRequest,
  UserSummary,
} from "../lib/api/types";

type AuthStatus = "loading" | "anonymous" | "authenticated";
type AuthContextValue = {
  status: AuthStatus;
  user: UserSummary | null;
  expired: boolean;
  error: Error | null;
  signIn: (credentials: LoginRequest) => Promise<LoginResponse>;
  signUp: (details: RegistrationRequest) => Promise<UserSummary>;
  signOut: () => void;
  clearExpiredNotice: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<AuthStatus>(() =>
    readAccessToken() ? "loading" : "anonymous",
  );
  const [user, setUser] = useState<UserSummary | null>(null);
  const [expired, setExpired] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearAccessToken();
      queryClient.clear();
      setUser(null);
      setStatus("anonymous");
      setExpired(true);
    });
    return () => setUnauthorizedHandler(undefined);
  }, [queryClient]);

  useEffect(() => {
    if (!readAccessToken()) {
      return;
    }
    let active = true;
    authApi
      .me()
      .then((currentUser) => {
        if (!active) return;
        setUser(currentUser);
        setStatus("authenticated");
        queryClient.setQueryData(queryKeys.auth.me, currentUser);
      })
      .catch((reason: unknown) => {
        if (!active) return;
        setUser(null);
        setStatus("anonymous");
        setError(reason as ApiError);
      });
    return () => {
      active = false;
    };
  }, [queryClient]);

  const signIn = useCallback(
    async (credentials: LoginRequest) => {
      setError(null);
      const response = await authApi.login(credentials);
      queryClient.clear();
      storeAccessToken(response.access_token);
      setUser(response.user);
      setStatus("authenticated");
      setExpired(false);
      queryClient.setQueryData(queryKeys.auth.me, response.user);
      return response;
    },
    [queryClient],
  );

  const signUp = useCallback(async (details: RegistrationRequest) => {
    setError(null);
    return await authApi.register(details);
  }, []);

  const signOut = useCallback(() => {
    clearAccessToken();
    queryClient.clear();
    setUser(null);
    setError(null);
    setExpired(false);
    setStatus("anonymous");
  }, [queryClient]);

  const clearExpiredNotice = useCallback(() => setExpired(false), []);
  const value = useMemo(
    () => ({
      status,
      user,
      expired,
      error,
      signIn,
      signUp,
      signOut,
      clearExpiredNotice,
    }),
    [status, user, expired, error, signIn, signUp, signOut, clearExpiredNotice],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider.");
  return value;
}
