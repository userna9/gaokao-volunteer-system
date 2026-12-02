export interface LibraryDocument {
  id: string
  title: string
  province: string
  year: number | null
  track: string
  kind: string
  special: boolean
  format: string
  size: number
  pages: number | null
  rows: number | null
  school: string
  source_note: string
  source_url: string
  copies: number
}

export function formatFileSize(bytes: number) {
  return bytes >= 1_048_576
    ? (bytes / 1_048_576).toFixed(1) + ' MB'
    : Math.max(1, Math.round(bytes / 1024)) + ' KB'
}
