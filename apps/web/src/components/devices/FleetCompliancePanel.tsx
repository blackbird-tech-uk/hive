import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../lib/api/client'
import { compareScannerApps, scannerAppProfile } from '../../lib/api/provisioning'
import type { Device, InstalledApplication } from '../../lib/api/types'

type Props = {
  organizationId: string
  devices: Device[]
  minimums: Readonly<Record<string, number>>
  libraryReady: boolean
}
type Result = { device: Device; apps: InstalledApplication[]; verified: boolean }
const MAX_AGE = 24 * 60 * 60 * 1000

export function FleetCompliancePanel({ organizationId, devices, minimums, libraryReady }: Props) {
  const [results, setResults] = useState<Result[]>([])
  const [loading, setLoading] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [filter, setFilter] = useState('All')
  useEffect(() => {
    if (!refresh) return
    let active = true
    async function review() {
      setLoading(true)
      setResults([])
      const collected: Result[] = []
      for (let i = 0; i < devices.length && active; i += 5) {
        const batch = await Promise.all(devices.slice(i, i + 5).map(async (device): Promise<Result> => {
          try {
            const apps = await api.get<InstalledApplication[]>(`/organizations/${encodeURIComponent(organizationId)}/devices/${encodeURIComponent(device.id)}/apps`)
            return { device, apps, verified: apps.length > 0 }
          } catch {
            return { device, apps: [], verified: false }
          }
        }))
        collected.push(...batch)
        if (active) setResults([...collected])
      }
      if (active) setLoading(false)
    }
    void review()
    return () => { active = false }
  }, [devices, organizationId, refresh])
  const now = Date.now()
  const rows = devices.map((device) => {
    const result = results.find((row) => row.device.id === device.id)
    const fresh = !!result?.verified && result.apps.every((app) => {
      const age = now - Date.parse(app.reported_at)
      return Number.isFinite(age) && age >= 0 && age <= MAX_AGE
    })
    const checks = compareScannerApps(result?.apps ?? [], minimums, fresh && libraryReady)
    const status = checks.some((app) => app.status === 'Missing' || app.status === 'Disabled') ? 'Missing or disabled'
      : checks.some((app) => app.status === 'Update required') ? 'Updates required'
      : checks.every((app) => app.status === 'Compliant') ? 'Compliant' : 'Not verified'
    return { device, checks, status }
  })
  const statuses = ['Compliant', 'Updates required', 'Missing or disabled', 'Not verified']
  return (
    <section className="device-dashboard-panel">
      <h2>Fleet application compliance</h2>
      <p>Checks reported inventory against approved minimum versions. Reports older than 24 hours are unverified. This does not confirm physical scanning readiness.</p>
      <button className="secondary-button" type="button" disabled={loading || !libraryReady} onClick={() => setRefresh((n) => n + 1)}>{loading ? 'Checking fleet…' : 'Check fleet'}</button>
      <p>{results.length} / {devices.length} inventories reviewed</p>
      {statuses.map((status) => <p key={status}><strong>{rows.filter((row) => row.status === status).length}</strong> {status}</p>)}
      <h3>Application breakdown</h3>
      {scannerAppProfile.map((app) => <p key={app.packageName}>{app.label}: {rows.filter((row) => row.checks.some((check) => check.packageName === app.packageName && check.status === 'Update required')).length} updates required</p>)}
      <label>Filter scanners <select value={filter} onChange={(event) => setFilter(event.target.value)}>
        {['All', ...statuses].map((status) => <option key={status}>{status}</option>)}
      </select></label>
      <div className="device-applications-table-wrapper">
        <table className="device-applications-table">
          <thead><tr><th>Scanner</th><th>Status</th><th>Application issues</th></tr></thead>
          <tbody>{rows.filter((row) => filter === 'All' || row.status === filter).map(({ device, status, checks }) => <tr key={device.id}>
            <td><Link to={`/devices/${device.id}`}>{device.asset_id}</Link></td>
            <td>{status}</td>
            <td>{checks.filter((check) => check.status !== 'Compliant').map((check) => `${check.label}: ${check.status}`).join('; ') || 'None reported'}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </section>
  )
}
