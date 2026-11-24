# Stack profile: TypeScript, NestJS, Apollo GraphQL (code first), Drizzle, Postgres

Loaded after `core.md` when `@nestjs/core` is in `package.json`: the repo, or the app directory the
ticket touches, is a TypeScript NestJS backend. Otherwise skip this profile. It carries only what
this stack adds: the verify commands, the rules that split on language or framework, the docs-first
API list, and the shape of each recurring kind of file. Where it is silent, `core.md` decides; where
both are silent, the repo's majority pattern decides.

## Verify

Read `package.json` scripts and the config files present before running anything. Run what the
repo has; say in the report what it lacks. Never add a config file inside a ticket; that is
`setup-skills`'s.

| Step | Command | If absent |
| --- | --- | --- |
| format | `npx prettier --check <touched files>` (`--write` to fix) | run with prettier defaults and say so |
| lint | `npx eslint <touched files>` | no `eslint.config.*` or `.eslintrc*`: skip, report it |
| type check | `npx tsc --noEmit -p tsconfig.json` | never skipped; the build depends on it |
| radius run | `python3 <skill dir>/../run-tests/radius.py --base <base> --head HEAD`, then the command it prints (`npx jest --findRelatedTests` over the changed files) | the selector prints `all` with the reason for a change to `jest.config.*`, a `tsconfig`, `package.json`, the lockfile or a jest setup file: the wide run alone in a first verify, no wide run in a fix round; the block says why |
| named tests, fix rounds | `npx jest <path or pattern>` | say what exists and what covers the change |
| wide run | the command named by the `Wide-run command:` line of the repo's `## Agent workflow` block, run as written through `epf3-slot --`; no such line: the full command, `npm test`, through `epf3-slot` as `worker.md` step 6 says; once, after the radius run | a suite that cannot pass for reasons outside the ticket: say so, do not fix it |
| generated files | the repo's regeneration script (`npm run db:sync`, boot-time schema emit) | never hand-edit `schema.ts`, `relations.ts`, `schema.gql`, `graphql.ts` |

The type check runs with the repo's current flags. Do not turn `strict`, `strictNullChecks` or
`noImplicitAny` on inside a ticket; that is a sized ticket of its own. Write as if they were on.

## Rules

Types

- `type` by default, `interface` when something extends it, `class` for anything decorated:
  DTOs, `@ObjectType`, `@InputType`, `@ArgsType` must be classes because TypeScript erases
  interfaces at runtime. String enums only where `registerEnumType` needs one.
- Named exports only. `import type` for types, plain `import` for values, as separate statements.
- Import from the source path, through the `@/` alias or a relative path inside the feature
  folder. Do not create new barrel `index.ts` files; add a line to an existing one only because
  the folder shape requires it.
- Treat every `findFirst`, `find`, array index and optional field as possibly `undefined`. With
  the strict flags off the compiler does not say so; you do.
- Catch variables are `unknown`. Narrow with a discriminant, `in`, `typeof` or a type guard,
  never `as`.
- No new `any`. The database handle a service injects may already be typed `any`; leave it (core
  rule 21) and note it in the report.
- Every promise is awaited, returned or explicitly voided.

Errors

- Read services and query resolvers throw nothing and catch nothing; Apollo formats what
  propagates. A read service with no `try` is correct.
- Mutations return a result object with `success` and `message` and never throw. The frontend
  renders that payload.
- REST controllers are the only place a Nest HTTP exception is thrown (`NotFoundException`,
  `BadRequestException` and the rest).
- Wrap with `new Error(message, { cause })`. Never `'... ' + error.message`, which drops the
  stack.
- One `db.transaction` around a multi-table write, with the `try` outside the transaction.

Boundaries

- The GraphQL schema is the input boundary: nullability, scalars, registered enums. A manual
  check belongs at the top of the service method, once. `class-validator` decorators go on an
  input only when `main.ts` registers a global `ValidationPipe`; check before adding any.
- Numerics cross the database boundary as strings and are converted in the mapper; serial ids
  are compared as `BigInt(id)`; dates become `Date` in the mapper. The mapper is the one place
  this happens.
- Filter composition goes through the shared filter helpers, which return `null` when there is
  nothing to filter. Push a filter only when it is not `null`.
- No repository layer. Drizzle is written inline in the service. Do not introduce one.

Logging

- `private readonly logger = new Logger(ClassName.name)` in write services and storage
  adapters only. None in read services and resolvers. No `console.*` outside `scripts/` and the
  CLI entry points.

Naming and files

- Files are `<feature>.<role>.ts` in kebab-case: `.resolver.ts`, `.service.ts`, `.type.ts`,
  `.input.ts`, `.dataloader.ts`, `.module.ts`, `.controller.ts`. A GraphQL resolver is never
  filed as a controller.
- Classes are `PascalCase` with the feature's existing prefix casing; do not introduce a second
  casing for the same prefix.
- Anything published in the GraphQL schema is camelCase.

## Docs first

Check the installed version, then the docs, before writing any of these (core rule 26):

- NestJS lifecycle hooks (`OnModuleInit`, `OnApplicationBootstrap`, `OnModuleDestroy`,
  `BeforeApplicationShutdown`, `OnApplicationShutdown`; shutdown ones fire on signals only after
  `enableShutdownHooks`), module registration, guards, interceptors, pipes, exception filters.
- `@nestjs/graphql` code-first decorators, `registerEnumType`, field resolvers, DataLoader
  wiring.
- Drizzle query builder, relational queries, `sql` fragments, transactions.
- `class-validator` and `class-transformer`, when a `ValidationPipe` exists.
- Apollo Server error formatting.

## Kinds and their shapes

The shape of each kind is stated here, and the nearest sibling is the reference. A sibling
that contradicts a line below is a Noticed item (manage-tickets, Discovered work), not a
pattern to copy.

**Query resolver** (`<feature>.resolver.ts`). `@Resolver(() => Type)`. Constructor injects
services as `private readonly`. Every method is one line delegating to a service. Filters arrive
as one nullable `@Args('filters')` of the feature's filter input. `description` on `@Query` is
where user-facing meaning is documented; no JSDoc. Explicit return types. No logic, no `try`, no
logger.

**Mutation resolver** (same file). `@Mutation(() => Result, { description })` with a single
`@Args('input')` of an `@InputType`. Returns the result object; never throws. The result
`@ObjectType` lives in `.type.ts`, not inline in the resolver.

**Field resolver**. `@ResolveField(() => [Child])` with `@Parent()`, delegating to the child
service by the parent's version-scoped id. Batch through the feature's DataLoader when one is
wired; if none is, say so in the report rather than adding an unwired one.

**Read service** (`<feature>.service.ts`). `@Injectable()`, injects the database handle.
`findAll(filters = {})` builds a where-clause list through the shared helpers, runs the data and
count queries in one `Promise.all`, maps rows through `private mapToGraphQLType(row)` and spreads
the pagination meta. `findOne` and `findByX` are thin calls to `findAll`. Single-row-by-id
lookups query inline with `BigInt`. The mapper is the last method, passed unbound to `.map()`,
and uses no `this`. No `try`, no logger, no JSDoc.

**Write service**. Same injection plus the logger. One transaction around the whole write;
children inserted with `tx.insert(...).values(rows.map(...))`; cross-record serialisation with
an advisory lock, commented with why. The `try` sits outside the transaction, logs, and returns
the failure result. The result type is exported from `.type.ts`.

**Object type** (`<feature>.type.ts`). One `@ObjectType()` per entity, `{ nullable: true }`
paired with `?`, explicit `Int`, `Float`, `ID` where the scalar is ambiguous. The paginated
wrapper extends the shared pagination meta in the same file. Prose why-comments above field
groups only where the group needs one.

**Input type** (`<feature>.input.ts`, or the shared filters file for filter inputs). One
`@InputType()`; plural names for array filters, singular for scalars; decorator and property on
separate lines, matching the majority.

**DataLoader** (`<feature>.dataloader.ts`). `@Injectable()` holding one `DataLoader` whose batch
function issues one query for all keys and re-orders results to the input order with a `Map`.
Registered in the module and injected by the resolver that uses it, or not created.

**Module** (`<feature>.module.ts`, and the domain module that collects them). Every provider
registered by hand under its feature; read services also exported. A new feature adds its block
in the existing order.

**REST controller** (`<feature>.controller.ts`). `@Controller('path')`, `@Get` and `@Post`,
`@Res()` only when streaming. The only place Nest HTTP exceptions are thrown. File-level JSDoc
stating the contract when the endpoint is called from outside the repo.

**SQL migration** (`src/database/schema/NNNN_<slug>.sql`). Next number, a banner stating the
business reason, idempotent statements (`ADD COLUMN IF NOT EXISTS`), then the regeneration
command and the regenerated files in the same commit. Applied out of band, not by the
deploy; the ticket's report names that step.

**Report preset** (`presets/<name>.preset.ts`). One exported constant of the preset type, data
only, registered in the preset registry. Adding a report means adding a preset, not code.

**Config** (`src/common/config/*.ts`). Read `process.env` once at module scope with a default;
a feature switch is `process.env.X === 'true'` checked at call time. No new config module.

**Script** (`src/**/connect.ts`, `scripts/*.ts`). The only files where `console.*` and
`process.exit` belong. `dotenv.config()` at the top, `require.main === module` guard.
