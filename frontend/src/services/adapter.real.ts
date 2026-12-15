import type { Api } from './contracts';
import { realApi } from './real';

/**
 * Production/development adapter. This module is the only one imported by
 * `@/services`, so the mock fixture module is not part of the production
 * bundle. Vitest swaps this alias for `adapter.mock.ts` in `vite.config.ts`.
 */
export const usingMocks = false;
export const activeApi: Api = realApi;
