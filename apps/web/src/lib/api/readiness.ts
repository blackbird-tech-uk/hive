import type { Device } from './types'
import type { ScannerInspection } from './inspections'

export type PackingReadiness = 'Ready' | 'Needs inspection' | 'Failed' | 'Unavailable'
export const INSPECTION_VALIDITY_MS = 7 * 24 * 60 * 60 * 1000

export function packingReadiness(device: Device, inspection: ScannerInspection | null | undefined, now: number): PackingReadiness {
  if (device.status === 'repair' || device.status === 'lost' || device.condition !== 'good') return 'Failed'
  if (inspection === undefined) return 'Unavailable'
  if (!inspection) return 'Needs inspection'
  if (!inspection.hive_connection_ok || !inspection.chrome_ok || !inspection.smartscan_ok || !inspection.google_play_ok || !inspection.battery_charging_ok) return 'Failed'
  const age = now - Date.parse(inspection.inspected_at)
  if (!Number.isFinite(age) || age < 0 || age > INSPECTION_VALIDITY_MS) return 'Needs inspection'
  return 'Ready'
}
