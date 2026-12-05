import { useEffect, useState } from 'react'
import { getDevices } from '../lib/api/devices'
import { getDeviceApplications } from '../lib/api/inventory'
import { compareScannerApps, scannerAppProfile } from '../lib/api/provisioning'
import type { Device, InstalledApplication } from '../lib/api/types'

export function AppLibraryPage() {
  const [devices, setDevices] = useState<Device[]>([])
  const [selected, setSelected] = useState('')
  const [inventory, setInventory] = useState<InstalledApplication[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    getDevices().then((rows) => {
      if (active) setDevices(rows)
    }).catch(() => { if (active) setError('Unable to load devices.') })
    return () => { active = false }
  }, [])
  useEffect(() => {
    if (!selected) return
    let active = true
    getDeviceApplications(selected).then((rows) => {
      if (active) setInventory(rows)
    }).catch(() => {
      if (active) setError('Unable to load reference inventory.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [selected])
  const rows = compareScannerApps(inventory, {}, !loading && !error)
  return (
    <section className="device-dashboard-panel">
      <p className="eyebrow">DEVICE MANAGEMENT</p>
      <h1>App Library</h1>
      <p>Review the {scannerAppProfile.length} required applications against a reference scanner. Observed versions are candidates only, not approved releases.</p>
      <label>
        Reference scanner
        <select value={selected} onChange={(event) => {
          setInventory([])
          setError('')
          setLoading(Boolean(event.target.value))
          setSelected(event.target.value)
        }}>
          <option value="">Select a scanner</option>
          {devices.map((device) => <option key={device.id} value={device.id}>{device.asset_id} — {device.model}</option>)}
        </select>
      </label>
      {loading && <p>Loading reference inventory…</p>}
      {error && <p role="alert">{error}</p>}
      <div className="device-applications-table-wrapper">
        <table className="device-applications-table">
          <thead><tr><th>Application</th><th>Package</th><th>Observed version</th><th>Version code</th><th>Status</th></tr></thead>
          <tbody>{rows.map(({ label, packageName, app, status }) => (
            <tr key={packageName}>
              <td>{label}</td><td><code>{packageName}</code></td>
              <td>{app?.version_name ?? 'Unknown'}</td>
              <td>{app?.version_code ?? 'Unknown'}</td>
              <td>{status}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <p>Read-only review. Central approval, release storage and installation are not enabled yet.</p>
    </section>
  )
}
