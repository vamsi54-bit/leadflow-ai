import type { Api } from './contracts';
import { activeApi, usingMocks } from '@api-adapter';

/**
 * The app talks to `@api-adapter`, resolved by Vite at build time:
 *
 * - development/production -> `services/adapter.real.ts`
 * - Vitest (`mode === 'test'`) -> `services/adapter.mock.ts`
 *
 * Because the mock adapter is never imported by the production graph, sample
 * fixtures cannot ship in the browser bundle.
 */
export const api: Api = activeApi;
export { usingMocks };

export { ApiError, errorMessage, isApiError } from './errors';
export type { Api } from './contracts';
