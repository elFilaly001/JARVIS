/** What the login and register forms get back. Every error is the name of a text: t(`account.${errors.email}`). The password never comes back. */
export type AccountState = {
  errors: Partial<Record<'name' | 'email' | 'password', 'nameMissing' | 'emailWrong' | 'emailTaken' | 'passwordShort' | 'loginWrong'>>
  name: string
  email: string
}

export const noErrors: AccountState = { errors: {}, name: '', email: '' }
