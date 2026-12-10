import { useEffect, useState } from 'react';
import { FileService, type KnowledgebaseRecord } from '@/services/FileService';
import { AdminDataTable } from '@/components/admin-table';
import { createTableColumn } from '@/components/admin-table-config';
const COLUMNS = [
  createTableColumn<Record<string, unknown>>('chunk_id', 'Chunk ID', { cell_width: 'w-28' }),
  createTableColumn<Record<string, unknown>>('parent_chunk_id', 'Parent Chunk ID', { cell_width: 'w-36' }),
  createTableColumn<Record<string, unknown>>('document_id', 'Document ID', { cell_width: 'w-28' }),
  createTableColumn<Record<string, unknown>>('document_name', 'Document Name', { cell_width: 'w-56' }),
  createTableColumn<Record<string, unknown>>('document_year', 'Document Year', { cell_width: 'w-32' }),
  createTableColumn<Record<string, unknown>>('document_type', 'Document Type', { cell_width: 'w-36' }),
  createTableColumn<Record<string, unknown>>('chapter_number', 'Chapter Number', { cell_width: 'w-32' }),
  createTableColumn<Record<string, unknown>>('chapter_title', 'Chapter Title', { cell_width: 'w-56' }),
  createTableColumn<Record<string, unknown>>('section_number', 'Section Number', { cell_width: 'w-32' }),
  createTableColumn<Record<string, unknown>>('section_title', 'Section Title', { cell_width: 'w-56' }),
  createTableColumn<Record<string, unknown>>('page_start', 'Page Start', { cell_width: 'w-28' }),
  createTableColumn<Record<string, unknown>>('page_end', 'Page End', { cell_width: 'w-28' }),
  createTableColumn<Record<string, unknown>>('text', 'Text', { cell_width: 'w-80' }),
];

export function AdminKnowledgebase() {
  const [records, setRecords] = useState<KnowledgebaseRecord[]>([]);
  const [pageNumber, setPageNumber] = useState(1);
  const [limit, setLimit] = useState(100);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;

    const loadKnowledgebase = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await FileService.fetchKnowledgebase(pageNumber, limit);
        const payload = response.data;

        if (!payload.success) {
          throw new Error(payload.message || 'Unable to load knowledgebase records.');
        }

        const nextRecords = Array.isArray(payload.rows) ? payload.rows : [];
        const nextTotal = payload.total ?? nextRecords.length;
        const nextTotalPages = payload.total_pages
          ?? Math.max(1, Math.ceil(nextTotal / limit));
        const nextPage = payload.page_number ?? pageNumber;

        if (isMounted) {
          setRecords(nextRecords);
          setTotal(nextTotal);
          setTotalPages(Math.max(1, nextTotalPages));
          setPageNumber(nextPage);
        }
      } catch (loadError) {
        if (isMounted) {
          setError(loadError instanceof Error ? loadError.message : 'Unable to load knowledgebase records.');
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    };

    void loadKnowledgebase();
    return () => {
      isMounted = false;
    };
  }, [pageNumber, limit]);

  return (
    <>
      {error && (
        <p className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
      )}
      <AdminDataTable
        records={records}
        columns={COLUMNS}
        pagination={{ page_number: pageNumber, limit, total, total_pages: totalPages }}
        isLoading={isLoading}
        loadingMessage="Loading knowledgebase records…"
        emptyMessage="No knowledgebase records found."
        rowKey={(record, index) => String(record.chunk_id ?? record.id ?? index)}
        onPageChange={setPageNumber}
        onLimitChange={(nextLimit) => { setLimit(nextLimit); setPageNumber(1); }}
      />
    </>
  );
}
