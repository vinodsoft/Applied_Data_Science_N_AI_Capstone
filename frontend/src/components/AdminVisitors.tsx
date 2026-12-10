import { useEffect, useState } from 'react';
import { FileService, type VisitorSessionRecord } from '@/services/FileService';
import { AdminDataTable } from '@/components/admin-table';
import { createTableColumn } from '@/components/admin-table-config';
const COLUMNS = [
  createTableColumn<VisitorSessionRecord>('session_id', 'Session ID', {
    cell_width: 'w-64',
    cell_header_alignment: 'left',
  }),
  createTableColumn<VisitorSessionRecord>('ip_address', 'IP Address', {
    cell_width: 'w-36',
    cell_header_alignment: 'left',
  }),
  createTableColumn<VisitorSessionRecord>('browser_agent', 'Browser Agent', {
    cell_width: 'w-96',
    cell_header_alignment: 'left',
  }),
  createTableColumn<VisitorSessionRecord>('ai_model', 'AI Model', {
    cell_width: 'w-40',
    cell_data_alignment: 'center',
  }),
  createTableColumn<VisitorSessionRecord>('created_at', 'Created At', {
    cell_width: 'w-40',
    cell_data_alignment: 'center',
  }),
];

export function AdminVisitors() {
  const [records, setRecords] = useState<VisitorSessionRecord[]>([]);
  const [pageNumber, setPageNumber] = useState(1);
  const [limit, setLimit] = useState(100);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;

    const loadVisitors = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await FileService.fetchUserSessions(pageNumber, limit);
        const payload = response.data;

        if (!payload.success) {
          throw new Error(payload.message || 'Unable to load visitor sessions.');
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
          setError(loadError instanceof Error ? loadError.message : 'Unable to load visitor sessions.');
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    };

    void loadVisitors();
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
        loadingMessage="Loading visitor sessions…"
        emptyMessage="No visitor sessions found."
        rowKey={(record, index) => String(record.session_id || index)}
        onPageChange={setPageNumber}
        onLimitChange={(nextLimit) => { setLimit(nextLimit); setPageNumber(1); }}
      />
    </>
  );
}
