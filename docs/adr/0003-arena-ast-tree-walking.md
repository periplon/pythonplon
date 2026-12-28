# ADR 0003: Arena AST + tree-walking evaluator

## Status
Accepted

## Context
Blood's ownership rules make recursive owned ASTs awkward to borrow during evaluation (an AST node
borrow would conflict with mutable access to interpreter state). Compilation to bytecode would
require a full VM, frames and unwinding before basic semantics could be validated.

## Decision
- The parser builds flat arenas on `Program`: `exprs: Vec<Expr>`, `stmts: Vec<Stmt>`,
  `blocks: Vec<u32>`, `consts: Vec<Const>`, interned string/symbol pools.
- Evaluation takes `prog: Program` by immutable borrow and `mut vm: Vm` by mutable borrow
  (`eval_expr(prog, mut vm, env, expr_id)`), so AST access never aliases interpreter state.
- Python control flow is modelled explicitly as `Flow { Normal, Break, Continue, Return(Value) }`;
  exceptions are `PyErr` failure values handled with Blood `catch`.
- Calls and user-code invocations (dunder methods, `__bool__`, sorting keys, descriptors) thread
  `prog` through the operator/method layer.
- Functions store `locals: Vec<u32>` computed by a static scan of the body (excluding nested scopes
  and `global`/`nonlocal` names); the frame pre-initialises them to `Value.Unbound`, so reads before
  assignment raise `UnboundLocalError`.

## Consequences
- Fast iteration and easy differential testing; evaluator is fully re-entrant.
- Performance is limited by recursive dispatch and environment maps; later work can add resolved
  slots or a bytecode VM behind the same `Value`/`Vm` interfaces.
- Generators (`yield`) cannot suspend the host recursion stack and are therefore unsupported; a
  future bytecode VM would unlock them.
