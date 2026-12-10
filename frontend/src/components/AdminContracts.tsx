import { useEffect, useState } from 'react';
import { Download, Orbit, X } from 'lucide-react';
import { FileService, type ContractRecord, type ContractVectorRecord } from '@/services/FileService';
import { AdminDataTable } from '@/components/admin-table';
import { createTableColumn } from '@/components/admin-table-config';
import {
  Dialog,
  DialogBackdrop,
  DialogClose,
  DialogHeader,
  DialogPopup,
  DialogPortal,
  DialogTitle,
} from '@/components/ui/dialog';

const BASE_COLUMNS = [
  createTableColumn<ContractRecord>('document_id', 'Document ID', { cell_width: 'w-[150px] max-w-[150px]' }),
  createTableColumn<ContractRecord>('session_id', 'Session ID', { cell_width: 'w-[150px] max-w-[150px]' }),
  createTableColumn<ContractRecord>('original_name', 'Original Name', { cell_width: 'w-64' }),
  createTableColumn<ContractRecord>('file_name', 'File Name', { cell_width: 'w-64' }),
  createTableColumn<ContractRecord>('pages_count', 'Pages Count', { cell_width: 'w-28' }),
  createTableColumn<ContractRecord>('timestamp', 'Timestamp', { cell_width: 'w-40' }),
  createTableColumn<ContractRecord>('file_size', 'File Size', { cell_width: 'w-28' }),
  createTableColumn<ContractRecord>('file', 'File', {
    cell_data_alignment: 'center',
    cell_width: 'w-16 max-w-16',
    cell_custom_component: (record) => record.file_link ? (
      <a
        href={record.file_link}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex size-8 items-center justify-center rounded-md text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-950"
        title={`Download ${record.original_name || record.file_name || 'file'}`}
        aria-label={`Download ${record.original_name || record.file_name || 'file'}`}
      >
        <Download className="size-4" />
      </a>
    ) : <span className="text-slate-400">—</span>,
  }),
];

const VECTOR_COLUMNS = [
  createTableColumn<ContractVectorRecord>('id', 'Chunk ID', {
    cell_width: 'w-[150px] max-w-[150px]',
    cell_header_alignment: 'center',
    cell_data_alignment: 'center',
  }),
  createTableColumn<ContractVectorRecord>('page', 'Page', {
    cell_width: 'w-[150px] max-w-[150px]',
    cell_header_alignment: 'center',
    cell_data_alignment: 'center',
    cell_custom_component: (vector) => {
      const start = vector.metadata.page_start;
      const end = vector.metadata.page_end;
      return start === end ? String(start ?? '—') : `${start ?? '—'}–${end ?? '—'}`;
    },
  }),
  createTableColumn<ContractVectorRecord>('text', 'Text', { cell_width: 'w-full min-w-[600px]' }),
];

export function AdminContracts() {
  const [records, setRecords] = useState<ContractRecord[]>([]);
  const [pageNumber, setPageNumber] = useState(1);
  const [limit, setLimit] = useState(100);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedRecord, setSelectedRecord] = useState<ContractRecord | null>(null);
  const [vectors, setVectors] = useState<ContractVectorRecord[]>([]);
  const [vectorPageNumber, setVectorPageNumber] = useState(1);
  const [vectorLimit, setVectorLimit] = useState(100);
  const [vectorTotal, setVectorTotal] = useState(0);
  const [vectorTotalPages, setVectorTotalPages] = useState(1);
  const [isVectorsLoading, setIsVectorsLoading] = useState(false);
  const [vectorsError, setVectorsError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;

    const loadContracts = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await FileService.fetchContracts(pageNumber, limit);
        const payload = response.data;

        if (!payload.success) {
          throw new Error(payload.message || 'Unable to load contracts.');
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
          setError(loadError instanceof Error ? loadError.message : 'Unable to load contracts.');
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    };

    void loadContracts();
    return () => {
      isMounted = false;
    };
  }, [pageNumber, limit]);


  const openVectors = (record: ContractRecord) => {
    setSelectedRecord(record);
    setVectors([]);
    setVectorPageNumber(1);
    setVectorTotal(0);
    setVectorTotalPages(1);
  };

  useEffect(() => {
    if (!selectedRecord) return;

    let isMounted = true;
    const loadVectors = async () => {
      setIsVectorsLoading(true);
      setVectorsError(null);

      try {
        const response = await FileService.fetchContractVectors(
          selectedRecord.document_id,
          selectedRecord.collection_name || selectedRecord.document_id,
          vectorPageNumber,
          vectorLimit,
        );
        if (!response.data.success) {
          throw new Error(response.data.message || 'Unable to load vectors.');
        }
        if (isMounted) {
          const nextVectors = (response.data.rows || []).map((row, index) => {
            const chunkId = row.chunk_id ?? row.id ?? index;
            return {
              id: String(chunkId),
              text: typeof row.text === 'string' ? row.text : '',
              metadata: row,
              vector: [],
            } satisfies ContractVectorRecord;
          });
          setVectors(nextVectors);
          setVectorTotal(response.data.total ?? 0);
          setVectorTotalPages(Math.max(1, response.data.total_pages ?? 1));
        }
      } catch (loadError) {
        if (isMounted) {
          setVectorsError(loadError instanceof Error ? loadError.message : 'Unable to load vectors.');
        }
      } finally {
        if (isMounted) setIsVectorsLoading(false);
      }
    };

    void loadVectors();
    return () => { isMounted = false; };
  }, [selectedRecord, vectorPageNumber, vectorLimit]);

  const columns = [
    ...BASE_COLUMNS,
    createTableColumn<ContractRecord>('vector', 'Chunks', {
      cell_data_alignment: 'center',
      cell_width: 'w-16 max-w-16',
      cell_custom_component: (record) => (
        <button
          type="button"
          onClick={() => void openVectors(record)}
          className="inline-flex size-8 items-center justify-center rounded-md text-indigo-600 transition-colors hover:bg-indigo-50 hover:text-indigo-800"
          title={`Show vectors for ${record.original_name || record.file_name || 'document'}`}
          aria-label={`Show vectors for ${record.original_name || record.file_name || 'document'}`}
        >
          <Orbit className="size-4" />
        </button>
      ),
    }),
  ];

  return (
    <>
      {error && (
        <p className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
      )}
      <AdminDataTable
        records={records}
        columns={columns}
        pagination={{ page_number: pageNumber, limit, total, total_pages: totalPages }}
        isLoading={isLoading}
        loadingMessage="Loading contracts…"
        emptyMessage="No contracts found."
        rowKey={(record, index) => record.document_id || record.session_id || index}
        onPageChange={setPageNumber}
        onLimitChange={(nextLimit) => { setLimit(nextLimit); setPageNumber(1); }}
      />

      <Dialog open={Boolean(selectedRecord)} onOpenChange={(open) => { if (!open) setSelectedRecord(null); }}>
        <DialogPortal>
          <DialogBackdrop />
          <DialogPopup className="flex h-screen w-screen max-h-none max-w-none translate-x-[-50%] translate-y-[-50%] flex-col overflow-hidden rounded-none border-0 p-0">
            <DialogHeader className="shrink-0 border-b border-slate-200 px-6 py-4">
              <div className="flex items-center justify-between gap-4">
                <DialogTitle className="truncate">
                  {selectedRecord?.original_name || selectedRecord?.file_name || 'Document'}
                </DialogTitle>
                <DialogClose
                  aria-label="Close vectors dialog"
                  className="size-9 shrink-0 rounded-full border-none bg-slate-100 p-0 text-slate-500 hover:bg-slate-200"
                >
                  <X className="size-4" />
                </DialogClose>
              </div>
            </DialogHeader>

            <div className="min-h-0 flex-1 p-3">
              {vectorsError && (
                <p className="mb-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{vectorsError}</p>
              )}
              <AdminDataTable
                records={vectors}
                columns={VECTOR_COLUMNS}
                pagination={{ page_number: vectorPageNumber, limit: vectorLimit, total: vectorTotal, total_pages: vectorTotalPages }}
                isLoading={isVectorsLoading}
                loadingMessage="Loading vectors…"
                emptyMessage="No vectors found for this document."
                rowKey={(vector) => String(vector.id)}
                onPageChange={setVectorPageNumber}
                onLimitChange={(nextLimit) => { setVectorLimit(nextLimit); setVectorPageNumber(1); }}
              />
            </div>
          </DialogPopup>
        </DialogPortal>
      </Dialog>
    </>
  );
}
