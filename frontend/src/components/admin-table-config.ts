import type { ReactNode } from 'react';

export type TextAlignment = 'left' | 'center' | 'right';
export type TextOverflow = 'hidden' | 'scroll' | 'ellipse';

export interface DataTableColumn<T> {
  cell_name: string;
  cell_header_title: string;
  cell_header_alignment: TextAlignment;
  cell_data_alignment: TextAlignment;
  cell_text_overflow: TextOverflow;
  cell_width?: string;
  cell_custom_component?: (record: T, recordIndex: number) => ReactNode;
}

export interface DataTablePagination {
  page_number: number;
  limit: number;
  total: number;
  total_pages: number;
}

export const ROW_LIMIT_OPTIONS = [25, 50, 100, 200];

export function formatTableCell(value: unknown): string {
  if (value === null || value === undefined) return '—';
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

export function getRecordValue<T>(record: T, fieldName: string): unknown {
  if (typeof record === 'object' && record !== null) {
    return (record as Record<string, unknown>)[fieldName];
  }
  return undefined;
}

export function createTableColumn<T>(
  cell_name: string,
  cell_header_title: string,
  options: Partial<Omit<DataTableColumn<T>, 'cell_name' | 'cell_header_title'>> = {},
): DataTableColumn<T> {
  const centeredFields = new Set([
    'id', 'datetime', 'timestamp', 'created_at', 'file_size', 'file-size', 'document_year',
    'document type', 'document_type', 'chapter_number', 'page_start', 'page_end',
    'section_number', 'pages_count', 'custom component',
  ]);

  const normalizedName = cell_name.toLowerCase().replace(/[- ]+/g, '_');
  return {
    cell_name,
    cell_header_title,
    cell_header_alignment: 'center',
    cell_data_alignment: centeredFields.has(normalizedName) ? 'center' : 'left',
    cell_text_overflow: 'ellipse',
    ...options,
  };
}
