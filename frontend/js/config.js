/* App-wide configuration.
 *
 * The frontend is served by the same FastAPI server that exposes the API, so
 * we use same-origin relative paths. This means the app works no matter which
 * host/port it's opened on (localhost, 127.0.0.1, a LAN IP, …). */
export const API_BASE = '';        // same origin
export const DB_BASE = '/api';     // persistence + LLM endpoints
