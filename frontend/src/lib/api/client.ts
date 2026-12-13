import { client } from "./generated/client.gen";
import { readAccessToken, clearAccessToken } from "../auth/session-storage";
import { ApiError } from "./errors";

const apiBaseUrl =
  import.meta.env.VITE_API_BASE_URL?.trim() || "http://localhost:8000";
let unauthorizedHandler: (() => void) | undefined;

client.setConfig({
  baseUrl: apiBaseUrl,
  auth: () => readAccessToken() ?? "",
});

export function setUnauthorizedHandler(
  handler: (() => void) | undefined,
): void {
  unauthorizedHandler = handler;
}

type GeneratedResult = {
  data?: unknown;
  error?: unknown;
  response?: Response;
};

function makeApiError(result: GeneratedResult): ApiError {
  const status = result.response?.status ?? 0;
  const envelope = result.error as
    { error?: { code?: unknown; message?: unknown } } | undefined;
  const code =
    typeof envelope?.error?.code === "string"
      ? envelope.error.code
      : status === 0
        ? "NETWORK_ERROR"
        : status === 401
          ? "AUTHENTICATION_FAILED"
          : status >= 500
            ? "INTERNAL_SERVER_ERROR"
            : "REQUEST_FAILED";
  const message =
    typeof envelope?.error?.message === "string"
      ? envelope.error.message
      : "The request could not be completed.";
  return new ApiError(status, code, message);
}

export async function requestData<T>(
  request: Promise<unknown>,
  options: { authenticated?: boolean; allowEmpty?: boolean } = {},
): Promise<T> {
  const authenticated = options.authenticated ?? true;
  try {
    const result = (await request) as GeneratedResult;
    if (result.error !== undefined) {
      const error = makeApiError(result);
      if (authenticated && error.status === 401) {
        clearAccessToken();
        unauthorizedHandler?.();
      }
      throw error;
    }
    if (result.response && !result.response.ok) {
      const error = makeApiError(result);
      if (authenticated && error.status === 401) {
        clearAccessToken();
        unauthorizedHandler?.();
      }
      throw error;
    }
    if (result.data === undefined) {
      if (result.response?.status === 204 && options.allowEmpty) {
        return undefined as T;
      }
      throw new ApiError(
        result.response?.status ?? 0,
        "EMPTY_RESPONSE",
        "The service returned no data.",
      );
    }
    return result.data as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      0,
      "NETWORK_ERROR",
      "The network request could not be completed.",
    );
  }
}
