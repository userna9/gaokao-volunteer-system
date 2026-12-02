export type ContentKind = 'media' | 'campus' | 'department' | 'policy' | 'facility'
export const kindNames: Record<ContentKind, string> = { media: '图片与视频', campus: '校区地址', department: '院系设置', policy: '招生政策', facility: '校园设施' }
export const policyNames: Record<string, string> = { charter: '招生章程', transfer: '转专业', news: '招生动态', guide: '报考指南' }
export interface ContentItem { id: string; school_id: number; kind: ContentKind; data: Record<string, any>; published: boolean; revision: number; map_url?: string; navigation_url?: string }
export interface SchoolProfile { belong: string; school_site: string; admission_site: string; department_site: string; phone: string; email: string; source_url: string; source_note: string; department_note: string }
export interface SchoolPortal { school: Record<string, any>; intro: { intro: string | null } | null; job: Record<string, unknown> | null; conflicts: string[]; note: string; portal: { profile: SchoolProfile; media: ContentItem[]; campus: ContentItem[]; department: ContentItem[]; policy: ContentItem[]; facility: ContentItem[]; updated_at: string | null } }
export const emptyProfile = (): SchoolProfile => ({ belong: '', school_site: '', admission_site: '', department_site: '', phone: '', email: '', source_url: '', source_note: '', department_note: '' })
export function display(value: unknown) { return value === null || value === undefined || value === '' ? '未提供' : String(value) }
