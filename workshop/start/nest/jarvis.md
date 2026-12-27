# new-back

The back end: NestJS, Prisma, PostgreSQL in Docker.

## How to start
- `docker-compose up` in this folder, then `pnpm run start:dev`. It answers on http://localhost:3001.
- The first time, and after a change of the tables: `pnpm exec prisma migrate dev --name update`.
- To make yourself admin: register, then `node make-admin.mjs your@email`.

## Fixed code
- `src/auth`: register, login, logout, `AuthGuard`, `AdminGuard`, `@CurrentUser()`. Every route that is not for everybody has `@UseGuards(AuthGuard)`.
