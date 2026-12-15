import type { Api } from './contracts';
import { mockApi } from './mock';

/**
 * Vitest adapter. `vite.config.ts` aliases `@api-adapter` to this module when
 * the mode is `test`, so page tests run against typed fixtures with no server.
 */
export const usingMocks = true;
export const activeApi: Api = mockApi;
