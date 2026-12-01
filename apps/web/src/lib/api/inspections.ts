import { api } from './client'

export interface InspectionChecks {
  hive_connection_ok: boolean
  chrome_ok: boolean
  smartscan_ok: boolean
  google_play_ok: boolean
  battery_charging_ok: boolean
  notes?: string | null
}

export interface ScannerInspection extends InspectionChecks {
  id: string
  organization_id: string
  device_id: string
  inspected_by_user_id: string
  inspector_name?: string | null
  inspected_at: string
}

function inspectionPath(organizationId: string, deviceId: string) {
  return `/organizations/${encodeURIComponent(organizationId)}/devices/${encodeURIComponent(deviceId)}/inspections`
}

export function listScannerInspections(organizationId: string, deviceId: string) {
  return api.get<ScannerInspection[]>(inspectionPath(organizationId, deviceId))
}

export function saveScannerInspection(organizationId: string, deviceId: string, checks: InspectionChecks) {
  return api.post<ScannerInspection>(inspectionPath(organizationId, deviceId), checks)
}
