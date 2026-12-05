import { api } from './client'

export interface ApprovedApp {
  package_name: string
  minimum_version_code: number
  version_name: string | null
  approved_by_user_id: string
  approved_at: string
}

export function listApprovedApps(organizationId: string) {
  return api.get<ApprovedApp[]>(`/organizations/${encodeURIComponent(organizationId)}/approved-apps`)
}

export function approveApp(organizationId: string, packageName: string, versionCode: number, versionName: string | null) {
  return api.put<ApprovedApp>(
    `/organizations/${encodeURIComponent(organizationId)}/approved-apps/${encodeURIComponent(packageName)}`,
    { minimum_version_code: versionCode, version_name: versionName },
  )
}
