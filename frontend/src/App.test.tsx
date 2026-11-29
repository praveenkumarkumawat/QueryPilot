import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { App } from './App'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test('loads monthly orders and switches to the status report', async () => {
  const fetchReport = vi.fn(async (url: string) => url.endsWith('monthly-orders')
    ? Response.json({ columns: ['Month', 'Orders'], rows: [['2025-01', 48]], truncated: false })
    : Response.json({ columns: ['Status', 'Orders'], rows: [['delivered', 749]], truncated: false }))
  vi.stubGlobal('fetch', fetchReport)

  render(<App />)
  expect(await screen.findByRole('table', { name: 'Monthly orders' })).toBeTruthy()
  expect(screen.getByRole('rowheader', { name: '2025-01' })).toBeTruthy()

  fireEvent.click(screen.getByRole('button', { name: 'Order status' }))
  expect(await screen.findByRole('table', { name: 'Order status' })).toBeTruthy()
  expect(screen.getByRole('rowheader', { name: 'delivered' })).toBeTruthy()
  expect(fetchReport.mock.calls.map(([url]) => url)).toEqual([
    '/api/reports/monthly-orders',
    '/api/reports/order-status',
  ])
})

test('shows the backend setup message and retries the report', async () => {
  const fetchReport = vi.fn()
    .mockResolvedValueOnce(Response.json({ detail: 'Create the sample database.' }, { status: 503 }))
    .mockResolvedValueOnce(Response.json({ columns: ['Month', 'Orders'], rows: [], truncated: false }))
  vi.stubGlobal('fetch', fetchReport)

  render(<App />)
  expect((await screen.findByRole('alert')).textContent).toBe('Create the sample database.')
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByText('No orders in this report.')).toBeTruthy()
  expect(fetchReport).toHaveBeenCalledTimes(2)
})
