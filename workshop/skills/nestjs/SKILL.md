---
name: nestjs
description: Rules for a NestJS 11/12 back end. Read before writing a module, controller, service or DTO.
---
# NestJS

Look things up: `docs nestjs <words>`, for example `docs nestjs validation pipe`. First open a module that is there already and write the new one the same way: names, guards, answers, tests.

## What matters most
- One folder for each thing under `src/`: `orders.module.ts`, `orders.controller.ts`, `orders.service.ts`, `dto/create-order.dto.ts`, `dto/update-order.dto.ts`. The module goes into `imports` of `app.module.ts`.
- The controller only receives and answers; all work and all database calls are in the service.
- A DTO is a CLASS with a decorator of class-validator on EVERY field (`@IsString() @MaxLength(200)`): with `whitelist` and `forbidNonWhitelisted` a field without one is refused. Numbers from JSON: `@IsInt()`; from a query: `@Type(() => Number)`.
- `UpdateOrderDto extends PartialType(CreateOrderDto)` from `@nestjs/mapped-types`.
- Every route is closed unless the order says that everybody may use it: the guards of the project on the controller, copied from a module that has them. The owner of a row comes from the guard (`@CurrentUser()`), NEVER from the body.
- Every query of somebody's rows asks for the owner too: `where: { id, userId }`. Somebody else's row is `NotFoundException`, not `Forbidden`.
- Several writes that belong together: `$transaction`.
- With `"type": "module"` in package.json local imports end in `.js`.

## Mistakes made often
- `process.env` read all over the place; a service that is used in another module but not in `exports`; `async` without `await` around a database call, so its error is lost.
- Sending the row as it is, with a password or a token in it: use `select`.
- `@Param('id') id: number` is still text: `ParseIntPipe` or `ParseUUIDPipe`.
