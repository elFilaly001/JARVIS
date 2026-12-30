// The ready parts that work with windows, menus and forms: build_test.py opens it in the browser, too.
import { House, Users } from 'lucide-react'
import type { Locale } from 'next-intl'
import { setRequestLocale } from 'next-intl/server'
import { ActionMenu } from '@/components/site/action-menu'
import { Empty } from '@/components/site/empty'
import { Finder } from '@/components/site/finder'
import { SendForm } from '@/components/site/form'
import { Hint } from '@/components/site/hint'
import { Languages } from '@/components/site/languages'
import { Loading } from '@/components/site/loading'
import { Modal } from '@/components/site/modal'
import { Navbar } from '@/components/site/navbar'
import { Pager } from '@/components/site/pager'
import { Progress } from '@/components/site/progress'
import { Questions } from '@/components/site/questions'
import { Tabs } from '@/components/site/tabs'
import { Trail } from '@/components/site/trail'
import { Workspace } from '@/components/site/workspace'
import { book } from '../actions'

const links = [{ href: '/more', label: 'More' }, { href: '/services', label: 'Services', links: [{ href: '/tyres', label: 'Tyres', text: 'New and used' }, { href: '/oil', label: 'Oil' }] }, { href: '/prices', label: 'Prices' }]
const many = Array.from({ length: 30 }, (_, i) => ({ value: String(i), label: 'Customer ' + i }))
const two = [{ value: 'a', label: 'Aa' }, { value: 'b', label: 'Bb' }]

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale as Locale)
  return <div className="grid gap-12">
    {(['row', 'centre', 'under', 'quiet'] as const).map((kind) => <Navbar key={kind} kind={kind} name={'Bar ' + kind} links={links} action={{ href: '/book', label: 'Book' }} dark={kind === 'under'}><Languages /></Navbar>)}
    <Workspace label="Office" links={[{ href: '/more', label: 'Start', icon: <House aria-hidden /> }, { href: '/people', label: 'People', icon: <Users aria-hidden />, group: 'Others' }]}>
      <div className="grid gap-12">
        <h1>More</h1>
        <Trail places={[{ href: '/books', label: 'Books' }, { label: 'This one' }]} />
        <SendForm send={book} label="Send it" fields={[{ name: 'name', label: 'Name', required: true }, { name: 'email', label: 'Email', kind: 'email', half: true }, { name: 'age', label: 'Age', kind: 'number', min: 1, max: 120, half: true },
          { name: 'customer', label: 'Customer', kind: 'choice', options: many }, { name: 'kind', label: 'Kind', kind: 'choice', options: two, value: 'b' }, { name: 'way', label: 'Way', kind: 'one', options: two, required: true }, { name: 'extras', label: 'Extras', kind: 'several', options: two },
          { name: 'news', label: 'News', kind: 'switch' }, { name: 'agreed', label: 'Agreed', kind: 'yes', required: true }, { name: 'much', label: 'How much', kind: 'range', min: 0, max: 10, value: 3 }, { name: 'day', label: 'Day', kind: 'day', half: true }, { name: 'secret', label: 'Secret', kind: 'password', half: true }, { name: 'paper', label: 'Paper', kind: 'file' }, { name: 'note', label: 'Note', kind: 'long', hint: 'Anything else' }]} />
        <Modal open="In steps" title="Two steps" place="side" look="quiet"><SendForm send={book} label="Finish" fields={[{ name: 'name', label: 'Who', required: true }, { name: 'day', label: 'When', kind: 'day', required: true }]} steps={[{ title: 'Who', fields: ['name'] }, { title: 'When', fields: ['day'] }]} /></Modal>
        <Modal open="From below" title="Below" place="bottom">Something</Modal>
        <Tabs label="Orders" tabs={[{ value: 'o', label: 'Open', content: 'Three open' }, { value: 'd', label: 'Done', content: 'Nine done' }]} />
        <Questions items={[{ title: 'How long?', content: 'One day' }, { title: 'How much?', content: 'Ask us' }]} />
        <div className="flex gap-6"><ActionMenu label="More to do" items={[{ label: 'Open it', href: '/open' }, { label: 'Prices', href: '/prices' }]} /><Hint label="What is it?">A short word about it</Hint></div>
        <Finder name="alone" label="Alone" options={many} />
        <Progress label="Places" value={12} most={40} /><Pager page={5} pages={12} path="/more" keep={{ q: 'x' }} />
        <Empty title="No orders yet" text="They will stand here." /><Loading lines={2} />
      </div>
    </Workspace>
  </div>
}
