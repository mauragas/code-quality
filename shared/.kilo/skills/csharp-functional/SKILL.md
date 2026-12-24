---
name: csharp-functional
description: "Functional Result/Maybe patterns. Use when: writing Result, Maybe, UnitResult, DomainError patterns; mapping domain errors to HTTP; writing command handler return types; using value object Create factories; and handling null-free business flows. Covers the repo's local functional primitive conventions."
---

# Functional primitives — Result and Maybe patterns

Example type and code names (`OrderAggregate`, `OrderId`, `CustomerDto`) are illustrative. Substitute the consuming repo's own aggregate, value-object, and DTO names.

## When to Use

- Writing or reviewing command/query handlers that return `Result` / `UnitResult` / `Maybe`
- Creating new `DomainError` codes
- Mapping domain errors to HTTP status codes in endpoints
- Writing value object `Create()` factories
- Understanding the difference between `Result`, `UnitResult`, and `Maybe` in this codebase

## Quick Reference

| Type                                       | Used by                           | Returns                         |
| ------------------------------------------ | --------------------------------- | ------------------------------- |
| `Result<IEnumerable<object>, DomainError>` | Aggregate `Handle()` methods      | Domain events or failure        |
| `UnitResult<DomainError>`                  | Command handlers                  | Success or failure (no value)   |
| `Maybe<TAggregate>`                        | `IEventStore.LoadAsync()`         | Aggregate or nothing            |
| `Result<T, ValidationError>`               | Value object `Create()` factories | Valid value or validation error |
| `Task<Maybe<TDto>>`                        | Query handlers (single)           | DTO or nothing                  |

## Patterns

### 1. Aggregate Handle — Returns Domain Events or DomainError

```csharp
public Result<IEnumerable<object>, DomainError> HandleRename(string name, DateTimeOffset occurredAt)
{
    // Guard: return DomainError (implicit conversion to Result failure)
    if (Status == OrderStatus.Archived)
    {
        return DomainError.Of(DomainError.Codes.OrderArchived, "Cannot rename an archived flow.");
    }

    // Idempotent: return empty events (still success)
    if (Name == name)
    {
        return Array.Empty<object>();
    }

    // Success: return domain events (implicit conversion to Result success)
    return new object[]
    {
        new OrderRenamed(Guid.NewGuid(), tenantId, occurredAt, OrderId, name),
    };
}
```

### 2. Command Handler — Load, Handle, Append

```csharp
public async Task<UnitResult<DomainError>> HandleAsync(RenameOrderCommand command, CancellationToken cancellationToken = default)
{
    // Validate command BEFORE loading aggregate
    if (string.IsNullOrWhiteSpace(command.Name) || command.Name.Length > 200)
    {
        return DomainError.Of(DomainError.Codes.ValidationFailed, "Name is required...");
    }

    // Load via Maybe — check HasNoValue
    Maybe<OrderAggregate> maybeAggregate = await eventStore.LoadAsync(command.OrderId, cancellationToken);
    if (maybeAggregate.HasNoValue)
    {
        return DomainError.NotFound(nameof(OrderAggregate), command.OrderId);
    }

    // Get value ONLY after HasNoValue check
    OrderAggregate aggregate = maybeAggregate.Value;

    // Delegate to aggregate Handle — check IsFailure
    Result<IEnumerable<object>, DomainError> result = aggregate.HandleRename(command.Name, DateTimeOffset.UtcNow);
    if (result.IsFailure)
    {
        return result.Error;
    }

    // Persist (result.Value = domain events)
    await eventStore.AppendAsync(command.OrderId, result.Value, aggregate.Version, cancellationToken: cancellationToken);
    return UnitResult.Success<DomainError>();
}
```

### 3. Endpoint — Map Result to HTTP

```csharp
// Command → UnitResult<DomainError>
UnitResult<DomainError> result = await handler.HandleAsync(command, cancellationToken);
return result.Match(
    () => Results.NoContent(),          // Success
    MapDomainError);                    // Failure

// Query (single) → Maybe<TDto>
Maybe<CustomerDto> result = await handler.HandleAsync(query, cancellationToken);
return result.Match<IResult>(Results.Ok, Results.NotFound);

// Query (collection) → always Ok
IReadOnlyList<CustomerDto> result = await handler.HandleAsync(query, cancellationToken);
return Results.Ok(result);
```

### 4. MapDomainError — Per-Service Error Mapping

```csharp
private static IResult MapDomainError(DomainError error) => error.Code switch
{
    DomainError.Codes.NotFound => Results.NotFound(),
    DomainError.Codes.ValidationFailed => Results.BadRequest(error.Message),
    DomainError.Codes.MissingGraph => Results.Problem(error.Message, statusCode: 422,
        type: $"https://errors.example.com/{error.Code}"),
    _ => Results.Problem(error.Message, statusCode: 409,
             type: $"https://errors.example.com/{error.Code}")
};
```

### 5. Value Object Create — Returns Result<T, ValidationError>

```csharp
public static Result<OrderId, ValidationError> Create(Guid value) =>
    value == Guid.Empty
        ? ValidationError.Of(DomainError.Codes.ValidationFailed, "OrderId cannot be empty.")
        : new OrderId(value);

// Used at API boundary:
Result<OrderId, ValidationError> flowIdResult = OrderId.Create(flowId);
if (flowIdResult.IsFailure)
{
    return Results.BadRequest(flowIdResult.Error.Message);
}
```

### 6. Maybe in Tests (NSubstitute)

```csharp
// Aggregate exists
_eventStore.LoadAsync(id, Arg.Any<CancellationToken>())
    .Returns(Maybe.From(aggregate));

// Aggregate not found
_eventStore.LoadAsync(id, Arg.Any<CancellationToken>())
    .Returns(Maybe.None<OrderAggregate>());
```

### 7. Boundary Nulls Stay at the Boundary

```csharp
string? sdkValue = externalResult.Value;
Maybe<string> maybeValue = sdkValue.ToMaybe();

Maybe<CustomerDto> maybeCall = await httpResponse.ReadJsonMaybeAsync<CustomerDto>(cancellationToken);
return maybeCall.Match(Results.Ok, Results.NotFound);
```

- Use `Maybe<T>` for optional reference values in application, domain, and non-binding UI flows.
- Keep `T?` only at justified boundaries such as UI component parameters and two-way binding, external SDKs, framework deserialization, and published integration-event wire contracts.
- Never use `FirstOrDefault`, `SingleOrDefault`, `LastOrDefault`, `ElementAtOrDefault`, or throwing selectors like `First`, `Single`, and `Last` for element selection. Prefer `FirstOrNone`, `SingleOrNone`, `GetValueOrNone`, explicit loops, or other `Maybe<T>`-based patterns in product code. In tests, prefer assertion APIs such as `Assert.Single(...)` or `ShouldHaveSingleItem()` over selection-oriented LINQ calls.

## DomainError.Codes Reference

All codes are defined in `DomainError.Codes` in the repo's shared domain library (for example a shared `<YourProduct>.Domain` project). The codes below are examples; use the consuming repo's own domain codes:

| Code                                | HTTP | Description                         |
| ----------------------------------- | ---- | ----------------------------------- |
| `not-found`                         | 404  | Aggregate/resource not found        |
| `validation-failed`                 | 400  | Input validation failure            |
| `invalid-state-transition`          | 409  | Operation not allowed in this state |
| `already-ended`                     | 409  | Resource has already ended          |
| `concurrent-operation-in-progress`  | 409  | Another operation is in progress    |
| `required-related-resource-missing` | 422  | Required related resource missing   |
| `order-archived`                    | 409  | Order is archived                   |

## Rules

- **Never** throw domain exceptions — return `Result.Failure` or `DomainError.Of(...)`.
- **Never** call `.Value` without first checking `IsSuccess` or `HasNoValue`.
- **Never** use `.ToResult().Bind()` chaining — use explicit `if` guards (codebase convention).
- **Never** use `?? throw` — use `Maybe<T>` with `HasNoValue` check.
- **Never** use `FirstOrDefault`, `SingleOrDefault`, `LastOrDefault`, `ElementAtOrDefault`, or throwing selectors like `First`, `Single`, and `Last` for element selection; prefer `FirstOrNone`, `SingleOrNone`, explicit loops, or other `Maybe<T>`-based patterns. In tests, prefer `Assert.Single(...)` or `ShouldHaveSingleItem()`.
- **Never** add `using CSharpFunctionalExtensions;` back into source files.
- All error codes must be `public const string` in `DomainError.Codes`.
