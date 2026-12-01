import type { InstalledApplication } from './types'

export const scannerAppProfile = [
  { label: 'HIVE Agent', packageName: 'com.blackbird.hiveagent' },
  { label: 'Google Chrome', packageName: 'com.android.chrome' },
  { label: 'SmartScan', packageName: 'com.livebuzz.newsmartscan' },
  { label: 'LiveScan', packageName: 'com.livebuzz.liveScan' },
  { label: 'EntranceScan', packageName: 'com.livebuzz.entranceScan' },
  { label: 'NoKeyboard', packageName: 'io.github.visnkmr.nokeyboard' },
  { label: 'Unitech StageGO 2', packageName: 'com.unitech.stagego2' },
] as const

export function compareScannerApps(
  inventory: InstalledApplication[],
  approvedVersions: Readonly<Record<string, number>> = {},
) {
  return scannerAppProfile.map((required) => {
    const app = inventory.find((entry) => entry.package_name === required.packageName)
    const minimum = approvedVersions[required.packageName]
    const status = inventory.length === 0 ? 'Not verified'
      : !app ? 'Missing'
      : !app.is_enabled ? 'Disabled'
      : minimum === undefined || app.version_code === null ? 'Version not verified'
      : app.version_code < minimum ? 'Update required'
      : 'Compliant'
    return { ...required, app, minimum, status }
  })
}
