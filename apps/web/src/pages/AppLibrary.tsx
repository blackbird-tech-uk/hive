import { useEffect, useState } from 'react'
import { FleetCompliancePanel } from '../components/devices/FleetCompliancePanel'
import { approveApp, listApprovedApps } from '../lib/api/approvedApps'
import type { ApprovedApp } from '../lib/api/approvedApps'
import { getOrganizationId } from '../lib/api/session'
import { getDevices } from '../lib/api/devices'
import { getDeviceApplications } from '../lib/api/inventory'
import { compareScannerApps, scannerAppProfile } from '../lib/api/provisioning'
import type { Device, InstalledApplication } from '../lib/api/types'

export function AppLibraryPage() {
  const organizationId = getOrganizationId()
  const [approved, setApproved] = useState<ApprovedApp[]>([])
  const [libraryReady, setLibraryReady] = useState(false)
  const [libraryError, setLibraryError] = useState('')
  const [saving, setSaving] = useState(false)
  useEffect(() => {
    let active = true
    listApprovedApps(organizationId).then((rows) => {
      if (active) { setApproved(rows); setLibraryReady(true) }
    }).catch(() => { if (active) setLibraryError('Unable to load approved versions.') })
    return () => { active = false }
  }, [organizationId])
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
  const minimums = Object.fromEntries(approved.map((app) => [app.package_name, app.minimum_version_code]))
  const rows = compareScannerApps(inventory, minimums, !loading && !error)
  async function approveObserved(app: InstalledApplication) {
    const code = app.version_code
    if (!libraryReady || saving || !app.is_enabled || code === null || !Number.isSafeInteger(code) || code <= 0) return
    if (!window.confirm(`Approve ${app.package_name} version ${app.version_name ?? code} as the minimum for this organisation? This will not install anything.`)) return
    setSaving(true)
    setLibraryError('')
    try {
      const saved = await approveApp(organizationId, app.package_name, code, app.version_name)
      setApproved((old) => [...old.filter((row) => row.package_name !== saved.package_name), saved])
    } catch (err) {
      setLibraryError(err instanceof Error ? err.message : 'Approval failed.')
    } finally { setSaving(false) }
  }
  return (
    <>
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
      {libraryError && <p role="alert">{libraryError}</p>}
      <p>{libraryReady ? `${approved.length} approved minimum versions` : 'Approved versions unavailable'}</p>
      {loading && <p>Loading reference inventory…</p>}
      {error && <p role="alert">{error}</p>}
      <div className="device-applications-table-wrapper">
        <table className="device-applications-table">
          <thead><tr><th>Application</th><th>Package</th><th>Observed version</th><th>Version code</th><th>Approved minimum</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>{rows.map(({ label, packageName, app, status }) => (
            <tr key={packageName}>
              <td>{label}</td><td><code>{packageName}</code></td>
              <td>{app?.version_name ?? 'Unknown'}</td>
              <td>{app?.version_code ?? 'Unknown'}</td>
              <td>{approved.find((row) => row.package_name === packageName)?.version_name ?? minimums[packageName] ?? 'Not approved'}</td>
              <td>{status}</td>
              <td>{app && <button type="button" className="secondary-button" disabled={!libraryReady || loading || !!error || saving || !app.is_enabled || app.version_code === null || !Number.isSafeInteger(app.version_code) || app.version_code <= (minimums[packageName] ?? 0)} onClick={() => void approveObserved(app)}>Approve observed version</button>}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <p>Approval sets a minimum version only. APK storage and installation are not enabled yet.</p>
    </section>
    <FleetCompliancePanel organizationId={organizationId} devices={devices} minimums={minimums} libraryReady={libraryReady} />
    </>
  )
}
