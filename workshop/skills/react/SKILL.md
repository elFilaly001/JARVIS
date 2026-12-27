---
name: react
description: Rules for React 19 components, state and forms. Read before writing a component that holds state or a form.
---
# React 19

Look things up: `docs react <words>`, for example `docs react useActionState`.

## What matters most
- What can be worked out from props or state is worked out while rendering. No second state for it, and no `useEffect` to keep two states the same.
- `useEffect` is only for things outside React (a timer, an event of the window), and gives back a function that cleans up.
- State is never changed in place: `setItems(items.map(...))`, not `items.push(...)`. When the new value needs the old one: `setCount(c => c + 1)`.
- A list needs a `key` that belongs to the item (its id), never its place in the list.
- Forms use an action. In Next.js it stands in a file of its own, and gets the state from before FIRST, then the form:
  ```tsx
  // actions.ts
  'use server';
  export type State = { error: string; title: string };
  export async function addBook(before: State, form: FormData): Promise<State> {
    const title = String(form.get('title') ?? '').trim();
    if (!title) return { error: 'The title is missing', title };   // what was typed goes back
    save(title);
    return { error: '', title: '' };
  }

  // form.tsx
  'use client';
  const [state, action, pending] = useActionState(addBook, { error: '', title: '' });
  return (
    <form action={action}>
      <label htmlFor="title">Title</label>
      <input id="title" name="title" defaultValue={state.title} aria-describedby="title-error" />
      <p id="title-error" role="alert">{state.error}</p>
      <button disabled={pending}>Save</button>
    </form>
  );
  ```
- React EMPTIES the fields after every action, also after an error. So the action gives back what was typed, and every field takes it as its `defaultValue`.
- With several fields: one error for each of them in the state, and every one that was typed.
- `ref` is an ordinary prop; `forwardRef` is not needed any more. `use(promise)` reads a promise, `use(Context)` a context.

## Mistakes made often
- `useFormState` from `react-dom`: it is `useActionState` from `react` now.
- `useEffect(async () => ...)`: put an async function inside and call it.
- A hook inside an `if` or a loop, or after an early `return`.
- A field with `value` and no `onChange` can't be typed in: use `defaultValue`.
- A button in a form that does not send it needs `type="button"`.
