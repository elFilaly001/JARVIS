---
name: tailwind
description: Rules for styling with Tailwind CSS 4. Read before writing classes, colours or a theme.
---
# Tailwind CSS 4

Look things up: `docs tailwind <words>`, for example `docs tailwind theme variables colors`.

## What matters most
- Everything is styled with classes in the component. No style sheets of your own, no `@apply`, no `style={{...}}`.
- Tailwind reads the files as plain text and makes only classes it finds WHOLE. A name put together does nothing:
  ```tsx
  // wrong: `bg-${colour}-100`
  const tones = { low: 'bg-sky-100 text-sky-900', high: 'bg-red-100 text-red-900' };
  <span className={`rounded-full px-3 py-1 ${tones[level]}`}>
  ```
- Set-up is in the one CSS file, there is no `tailwind.config.js`:
  ```css
  @import "tailwindcss";
  @theme { --color-ocean: #075985; }
  ```
  Each variable makes classes: `--color-ocean` gives `bg-ocean`, `text-ocean`, `border-ocean`; `--font-title` gives `font-title`.
- Small screens first: classes without a prefix are for phones, `md:` and `lg:` add what changes on wider ones. `grid gap-4 sm:grid-cols-2`.
- Space between children comes from the parent: `flex gap-4` or `grid gap-4`, not margins on each child.
- A border needs its colour: `border border-gray-200` (without it, it takes the colour of the text).
- Everything that can be clicked shows its focus: `focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ocean`.
- Languages from right to left: `ms-`, `me-`, `ps-`, `pe-`, `text-start` instead of left and right.

## Old names that are different now
- `shadow-sm` is `shadow-xs`, `shadow` is `shadow-sm`; the same for `rounded` and `blur`. `ring` is `ring-3`, `outline-none` is `outline-hidden`.
- `bg-opacity-50` is gone: `bg-black/50`. `flex-shrink-0` is `shrink-0`. `@tailwind base` is `@import "tailwindcss"`.
- Two classes that set the same thing (`p-2 p-4`): which one wins does not depend on their order. Write one.
