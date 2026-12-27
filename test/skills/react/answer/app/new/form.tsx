'use client';
import { useActionState } from 'react';
import { save } from './actions';
export function NewCar() {
  const [state, action, pending] = useActionState(save, { plate: '', owner: '', plateError: '', ownerError: '', saved: '' });
  return (
    <form action={action}>
      <input name="plate" defaultValue={state.plate} /><p>{state.plateError}</p>
      <input name="owner" defaultValue={state.owner} /><p>{state.ownerError}</p>
      <button disabled={pending}>Save</button>{state.saved && <p>Saved {state.saved}</p>}
    </form>
  );
}
