---
name: prisma
description: Rules for Prisma 7 with PostgreSQL. Read before changing schema.prisma or writing a query.
---
# Prisma 7

Look things up: `docs prisma <words>`, for example `docs prisma relation onDelete`.

## What matters most
- The client is generated into the project (`output` in the generator block) and imported from there, not from `@prisma/client`. Look how the project does it.
- After every change of `prisma/schema.prisma`: `prisma format`, then `prisma generate`. NEVER `migrate`, `db push` or `reset`: the owner runs the migration himself. Say at the end that one is needed.
- A relation stands on both sides: `userId` + `user User @relation(fields: [userId], references: [id], onDelete: Cascade)`, and the list `orders Order[]` in `User`.
- `@@index` on every column that is searched or points to another table. "Only once" is `@@unique([day, slot])`, never a look before saving; the error is `P2002`, "not found" is `P2025`.
- Money is `Decimal @db.Decimal(10, 2)`, a day `DateTime @db.Date`, a list of fixed words an `enum`.
- A new field in a table that has rows already is optional or has a `@default`.
- `findMany` always with `take`, and `orderBy` that ends in a unique field.
