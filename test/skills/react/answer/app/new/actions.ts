'use server';
import { addCar } from '@/lib/cars';
export type State = { plate: string; owner: string; plateError: string; ownerError: string; saved: string };
export async function save(_: State, form: FormData): Promise<State> {
  const plate = String(form.get('plate') ?? '').trim(), owner = String(form.get('owner') ?? '').trim();
  if (!plate || !owner) return { plate, owner, plateError: plate ? '' : 'Enter a plate', ownerError: owner ? '' : 'Enter an owner', saved: '' };
  return { plate: '', owner: '', plateError: '', ownerError: '', saved: addCar(plate, owner).plate };
}
