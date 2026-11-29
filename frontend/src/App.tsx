import { useEffect, useState } from 'react'

const reports = [
  { id: 'monthly-orders', title: 'Monthly orders', groupLabel: 'Months with orders' },
  { id: 'order-status', title: 'Order status', groupLabel: 'Order statuses' },
] as const

type Report = (typeof reports)[number]
type ReportData = { columns: string[]; rows: [string, number][]; truncated: boolean }
type ReportState = { status: 'loading' } | { status: 'error'; message: string } | { status: 'ready'; data: ReportData }

const number = new Intl.NumberFormat('en')

export function App() {
  const [report, setReport] = useState<Report>(reports[0])
  const [attempt, setAttempt] = useState(0)
  const [state, setState] = useState<ReportState>({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()

    async function load() {
      try {
        const response = await fetch(`/api/reports/${report.id}`, { signal: controller.signal })
        if (!response.ok) {
          const error = await response.json().catch(() => null)
          const detail = typeof error?.detail === 'string' ? error.detail : 'The report could not be loaded.'
          if (!controller.signal.aborted) setState({ status: 'error', message: detail })
          return
        }
        const data: ReportData = await response.json()
        if (!controller.signal.aborted) setState({ status: 'ready', data })
      } catch {
        if (!controller.signal.aborted) {
          setState({ status: 'error', message: 'The report could not be loaded. Check that the backend is running.' })
        }
      }
    }

    void load()
    return () => controller.abort()
  }, [report, attempt])

  function choose(next: Report) {
    if (next === report) return
    setState({ status: 'loading' })
    setReport(next)
  }

  function retry() {
    setState({ status: 'loading' })
    setAttempt((current) => current + 1)
  }

  return (
    <>
      <header className="topbar">
        <div className="frame flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>
            <span className="text-lg font-semibold tracking-tight">QueryPilot</span>
          </div>
          <span className="data-label">Sample database</span>
        </div>
      </header>

      <main className="frame py-9 sm:py-12">
        <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">Retail overview</h1>
        <p className="mt-3 text-base text-slate-600">Explore order activity for the fictional retailer’s 2025 dataset.</p>

        <div className="report-options mt-8" role="group" aria-label="Sample reports">
          {reports.map((option) => (
            <button key={option.id} type="button" aria-pressed={option === report} onClick={() => choose(option)}>
              {option.title}
            </button>
          ))}
        </div>

        <section className="mt-6" aria-label={report.title} aria-busy={state.status === 'loading'}>
          {state.status === 'loading' && <p className="panel p-6" role="status">Loading report…</p>}
          {state.status === 'error' && (
            <div className="panel flex flex-wrap items-center justify-between gap-4 p-6">
              <p role="alert">{state.message}</p>
              <button className="retry" type="button" onClick={retry}>Try again</button>
            </div>
          )}
          {state.status === 'ready' && <ReportResults data={state.data} report={report} />}
        </section>
      </main>
    </>
  )
}

function ReportResults({ data, report }: { data: ReportData; report: Report }) {
  const total = data.rows.reduce((sum, [, count]) => sum + count, 0)

  return (
    <>
      <dl className="grid gap-4 sm:grid-cols-2">
        <div className="panel p-5">
          <dt className="text-slate-600">{data.truncated ? 'Orders shown' : 'Total orders'}</dt>
          <dd className="metric">{number.format(total)}</dd>
        </div>
        <div className="panel p-5">
          <dt className="text-slate-600">{report.groupLabel}</dt>
          <dd className="metric">{number.format(data.rows.length)}</dd>
        </div>
      </dl>

      <div className="panel mt-5 overflow-hidden">
        <h2 className="px-5 py-4 text-lg font-semibold" id="report-title">{report.title}</h2>
        {data.rows.length === 0 ? <p className="px-5 pb-5 text-slate-600">No orders in this report.</p> : (
          <table aria-labelledby="report-title">
            <thead><tr>{data.columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
            <tbody>{data.rows.map(([label, count]) => (
              <tr key={label}><th scope="row">{label}</th><td>{number.format(count)}</td></tr>
            ))}</tbody>
          </table>
        )}
        {data.truncated && <p className="px-5 py-4 text-sm text-slate-600">Some results were omitted.</p>}
      </div>
    </>
  )
}
