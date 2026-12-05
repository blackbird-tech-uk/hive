import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listApprovedApps, type ApprovedApp } from '../../lib/api/approvedApps'
import { compareScannerApps } from '../../lib/api/provisioning'
import type { Device, InstalledApplication } from '../../lib/api/types'

type Props = {
  device: Device
  applications: InstalledApplication[]
  loading: boolean
  error: string | null
  onReload: () => void
}

export function ProvisioningPanel({ device, applications, loading, error, onReload }: Props) {
  const [approved, setApproved] = useState<ApprovedApp[]>([])
  const [ready, setReady] = useState(false)
  const [failure, setFailure] = useState('')
  const [refresh, setRefresh] = useState(0)
  useEffect(() => {
    let active = true
    setReady(false)
    setFailure('')
    listApprovedApps(device.organization_id).then((rows) => {
      if (active) { setApproved(rows); setReady(true) }
    }).catch(() => { if (active) setFailure('Approved versions unavailable.') })
    return () => { active = false }
  }, [device.organization_id, refresh])
  const now = Date.now()
  const fresh = !loading && !error && applications.length > 0 && applications.every((app) => {
    const age = now - Date.parse(app.reported_at)
    return app.device_id === device.id && app.organization_id === device.organization_id && Number.isFinite(age) && age >= 0 && age <= 86400000
  })
  const rows = compareScannerApps(applications.filter((app) => app.device_id === device.id && app.organization_id === device.organization_id), Object.fromEntries(approved.map((app) => [app.package_name, app.minimum_version_code])), fresh && ready)
  return <section className="device-dashboard-panel">
    <div className="device-dashboard-panel-header"><div><p className="eyebrow">APPLICATION READINESS</p><h2>Provisioning</h2></div>
      <button type="button" className="secondary-button" disabled={loading} onClick={() => { onReload(); setRefresh((n) => n + 1) }}>Reload reported inventory</button>
    </div>
    <p>{rows.filter((row) => row.status === 'Compliant').length} / {rows.length} applications compliant</p>
    {!fresh && <p>Inventory unavailable, loading or older than 24 hours. Compliance is not verified.</p>}
    {!ready && <p>{failure || 'Loading approved versions…'}</p>}
    {error && <p role="alert">{error}</p>}
    <div className="device-applications-table-wrapper"><table className="device-applications-table">
      <thead><tr><th>Application</th><th>Reported version</th><th>Approved minimum</th><th>Status</th></tr></thead>
      <tbody>{rows.map(({label, packageName, app, status}) => <tr key={packageName}><td>{label}</td><td>{app?.version_name ?? 'Unknown'}</td><td>{ready ? approved.find((item) => item.package_name === packageName)?.minimum_version_code ?? 'Not approved' : 'Unknown'}</td><td>{status}</td></tr>)}</tbody>
    </table></div>
    <p>Based on reported inventory, not a live device-side setup result. Physical inspection is still required.</p>
    <Link to="/app-library">Manage approved versions</Link>
  </section>
}
