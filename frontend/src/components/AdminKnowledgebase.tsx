import { useEffect, useState } from 'react';
import { ExternalLink, LoaderCircle, Orbit, X } from 'lucide-react';
import {
  FileService,
  type KnowledgebaseRecord,
  type KnowledgeSourceMetadataRecord,
} from '@/services/FileService';
import { AdminDataTable } from '@/components/admin-table';
import { createTableColumn } from '@/components/admin-table-config';
import { Badge } from '@/components/ui/badge'; 
import { Checkbox } from './ui/checkbox';
import {
  Dialog,
  DialogBackdrop,
  DialogClose,
  DialogHeader,
  DialogPopup,
  DialogPortal,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from "@/components/ui/button";

const CHUNK_COLUMNS = [
  createTableColumn<KnowledgebaseRecord>('chunk_id', 'Chunk ID', { cell_width: 'w-28' }),
  createTableColumn<KnowledgebaseRecord>('parent_chunk_id', 'Parent Chunk ID', { cell_width: 'w-36' }),
  createTableColumn<KnowledgebaseRecord>('document_id', 'Document ID', { cell_width: 'w-28' }),
  createTableColumn<KnowledgebaseRecord>('document_name', 'Document Name', { cell_width: 'w-56' }),
  createTableColumn<KnowledgebaseRecord>('document_year', 'Document Year', { cell_width: 'w-32' }),
  createTableColumn<KnowledgebaseRecord>('document_type', 'Document Type', { cell_width: 'w-36' }),
  createTableColumn<KnowledgebaseRecord>('chapter_number', 'Chapter Number', { cell_width: 'w-32' }),
  createTableColumn<KnowledgebaseRecord>('chapter_title', 'Chapter Title', { cell_width: 'w-56' }),
  createTableColumn<KnowledgebaseRecord>('section_number', 'Section Number', { cell_width: 'w-32' }),
  createTableColumn<KnowledgebaseRecord>('section_title', 'Section Title', { cell_width: 'w-56' }),
  createTableColumn<KnowledgebaseRecord>('page_start', 'Page Start', { cell_width: 'w-28' }),
  createTableColumn<KnowledgebaseRecord>('page_end', 'Page End', { cell_width: 'w-28' }),
  createTableColumn<KnowledgebaseRecord>('text', 'Text', { cell_width: 'w-80' }),
];

function statusBadge(value: string, type: 'boolean' | 'onboard') {
  const isPositive = type === 'boolean' ? value === 'Yes' : value === 'Active';
  const isPending = type === 'onboard' && value === 'Pending';
  const isInactive = type === 'onboard' && value === 'Inactive';
  const className = isPositive
    ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
    : isPending
      ? 'border-amber-200 bg-amber-50 text-amber-700'
      : isInactive
        ? 'border-red-200 bg-red-50 text-red-700'
      : 'border-slate-200 bg-slate-100 text-slate-600';

  return <Badge className={className}>{value}</Badge>;
}

function getSourceColumns(
  onViewChunks: (record: KnowledgeSourceMetadataRecord) => void,
  selectedDocumentIds: string[],
  onToggleSelection: (documentId: string) => void,
) {
  return [
    createTableColumn<KnowledgeSourceMetadataRecord>('sync_selection', 'Select', {
      cell_width: 'w-20',
      cell_header_alignment: 'left',
      cell_data_alignment: 'left',
      cell_custom_component: (record) => (
        <Checkbox
          // type="checkbox"
          checked={selectedDocumentIds.includes(record.document_id)}
          onCheckedChange={() => onToggleSelection(record.document_id)}
          aria-label={`Select ${record.name || record.document_id} for sync`}
          className="size-4 cursor-pointer accent-indigo-600"
        />
      ),
    }),
    createTableColumn<KnowledgeSourceMetadataRecord>('name', 'Name', {
      cell_width: 'w-64',
      cell_header_alignment: 'left',
      cell_data_alignment: 'left',
    }),
    createTableColumn<KnowledgeSourceMetadataRecord>('document_type', 'Type', {
      cell_width: 'w-36',
      cell_data_alignment: 'center',
    }),
    createTableColumn<KnowledgeSourceMetadataRecord>('year', 'Year', {
      cell_width: 'w-24',
      cell_data_alignment: 'center',
    }),
    createTableColumn<KnowledgeSourceMetadataRecord>('link', 'Link', {
      cell_width: 'w-5',
      cell_data_alignment: 'center',
      cell_header_alignment: 'center',
      cell_custom_component: (record) => record.link ? (
        <a
          className="text-indigo-600 hover:underline sm:text-center doc_link-icon-btn"
          href={record.link}
          target="_blank"
          rel="noopener noreferrer"
        >
          <ExternalLink size={16} />
        </a>
      ) : '—',
    }),
    createTableColumn<KnowledgeSourceMetadataRecord>('start_page', 'Start Page', {
      cell_width: 'w-20',
      cell_data_alignment: 'center',
    }),
    createTableColumn<KnowledgeSourceMetadataRecord>('end_page', 'End Page', {
      cell_width: 'w-20',
      cell_data_alignment: 'center',
    }),
    createTableColumn<KnowledgeSourceMetadataRecord>('skip_pages', 'Skip Pages', {
      cell_width: 'w-32',
      cell_data_alignment: 'center',
    }),
    // createTableColumn<KnowledgeSourceMetadataRecord>('created_at', 'Created At', {
    //   cell_width: 'w-40',
    //   cell_data_alignment: 'center',
    // }),
    createTableColumn<KnowledgeSourceMetadataRecord>('onboard_status', 'Status', {
      cell_width: 'w-32',
      cell_data_alignment: 'center',
      cell_custom_component: (record) => statusBadge(record.onboard_status, 'onboard'),
    }),
    createTableColumn<KnowledgeSourceMetadataRecord>('is_chunk_created', 'Chunk', {
      cell_width: 'w-28',
      cell_data_alignment: 'center',
      cell_header_alignment: 'center',
      cell_custom_component: (record) => (
        <div className="flex items-center justify-center">
          {statusBadge(record.is_chunk_created, 'boolean')}
          {record.onboard_status === 'Active' && (
            <button
              type="button"
              onClick={() => onViewChunks(record)}
              className="inline-flex size-8 items-center justify-center rounded-md text-indigo-600 transition-colors hover:bg-indigo-50 hover:text-indigo-800"
              title={`View chunks for ${record.name || record.document_id}`}
              aria-label={`View chunks for ${record.name || record.document_id}`}
            >
              <Orbit className="size-4" />
            </button>
          )}
        </div>
      ),
    }),
  ];
}

export function AdminKnowledgebase() {
  const [records, setRecords] = useState<KnowledgeSourceMetadataRecord[]>([]);
  const [pageNumber, setPageNumber] = useState(1);
  const [limit, setLimit] = useState(100);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isIngesting, setIsIngesting] = useState(false);
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<string[]>([]);
  const [ingestionMessage, setIngestionMessage] = useState('Ready to ingest knowledge sources.');
  const [reloadVersion, setReloadVersion] = useState(0);
  const [selectedRecord, setSelectedRecord] = useState<KnowledgeSourceMetadataRecord | null>(null);
  const [chunks, setChunks] = useState<KnowledgebaseRecord[]>([]);
  const [chunkPageNumber, setChunkPageNumber] = useState(1);
  const [chunkLimit, setChunkLimit] = useState(100);
  const [chunkTotal, setChunkTotal] = useState(0);
  const [chunkTotalPages, setChunkTotalPages] = useState(1);
  const [isChunksLoading, setIsChunksLoading] = useState(false);
  const [chunksError, setChunksError] = useState<string | null>(null);

  const toggleDocumentSelection = (documentId: string) => {
    console.log('..currentSelection', documentId);
    setSelectedDocumentIds((currentSelection) => (
      currentSelection.includes(documentId)
        ? currentSelection.filter((selectedId) => selectedId !== documentId)
        : [...currentSelection, documentId]
    ));
  };

  useEffect(() => {
    let isMounted = true;

    const loadKnowledgebase = async () => {
      setIsLoading(true);
      setError(null);
      try {
        const response = await FileService.fetchKnowledgebaseMetadata(pageNumber, limit);
        const payload = response.data;
        if (!payload.success) {
          throw new Error(payload.message || 'Unable to load knowledgebase sources.');
        }
        if (isMounted) {
          setRecords(Array.isArray(payload.rows) ? payload.rows : []);
          setTotal(payload.total ?? 0);
          setTotalPages(Math.max(1, payload.total_pages ?? 1));
        }
      } catch (loadError) {
        if (isMounted) {
          setError(loadError instanceof Error ? loadError.message : 'Unable to load knowledgebase sources.');
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    };

    void loadKnowledgebase();
    return () => { isMounted = false; };
  }, [pageNumber, limit, reloadVersion]);

  useEffect(() => {
    if (!selectedRecord) return;

    let isMounted = true;
    const loadChunks = async () => {
      setIsChunksLoading(true);
      setChunksError(null);
      try {
        const response = await FileService.fetchKnowledgebaseChunks(
          selectedRecord.document_id,
          chunkPageNumber,
          chunkLimit,
        );
        const payload = response.data;
        if (!payload.success) {
          throw new Error(payload.message || 'Unable to load document chunks.');
        }
        if (isMounted) {
          setChunks(Array.isArray(payload.rows) ? payload.rows : []);
          setChunkTotal(payload.total ?? 0);
          setChunkTotalPages(Math.max(1, payload.total_pages ?? 1));
        }
      } catch (loadError) {
        if (isMounted) {
          setChunksError(loadError instanceof Error ? loadError.message : 'Unable to load document chunks.');
        }
      } finally {
        if (isMounted) setIsChunksLoading(false);
      }
    };

    void loadChunks();
    return () => { isMounted = false; };
  }, [selectedRecord, chunkPageNumber, chunkLimit]);

  const openChunks = (record: KnowledgeSourceMetadataRecord) => {
    setChunks([]);
    setChunkPageNumber(1);
    setChunkTotal(0);
    setChunkTotalPages(1);
    setChunksError(null);
    setSelectedRecord(record);
  };

  const startIngestion = async () => {
    if (isIngesting) return;
    if (selectedDocumentIds.length === 0) {
      window.alert('Please select at least one document to sync.');
      return;
    }

    setIsIngesting(true);
    setIngestionMessage('Starting knowledge-base ingestion…');
    try {
      await FileService.ingestKnowledgebase(selectedDocumentIds, (event) => {
        setIngestionMessage(event.message);
        if (event.refresh_table) {
          setReloadVersion((version) => version + 1);
        }
        if (event.type === 'complete') {
          setIsIngesting(false);
          setReloadVersion((version) => version + 1);
        }
      });
    } catch (ingestionError) {
      setIngestionMessage(
        ingestionError instanceof Error
          ? ingestionError.message
          : 'Knowledge-base ingestion failed.',
      );
    } finally {
      setIsIngesting(false);
    }
  };

  const sourceColumns = getSourceColumns(openChunks, selectedDocumentIds, toggleDocumentSelection);

  return (
    <>
      {error && (
        <p className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
      )}
      <div className="flex flex-col items-stretch justify-between gap-3 rounded-lg border border-slate-200 bg-white px-3 py-3 sm:flex-row sm:items-center sm:gap-4 sm:px-4">
        <div className="flex min-w-0 flex-1 items-center gap-2">
          {isIngesting && (
            <LoaderCircle
              className="size-4 shrink-0 animate-spin text-indigo-600"
              aria-hidden="true"
            />
          )}
          <p className="min-w-0 truncate text-left text-sm text-slate-600" role="status" aria-live="polite">
            {ingestionMessage}
          </p>
        </div>
        <Button
          type="button"
          onClick={() => void startIngestion()}
          disabled={isIngesting}
          className="cursor-pointer"
        >
          {isIngesting ? 'Ingestion in progress...' : 'Sync'}
        </Button>
      </div>
      <AdminDataTable
        records={records}
        columns={sourceColumns}
        pagination={{ page_number: pageNumber, limit, total, total_pages: totalPages }}
        isLoading={isLoading}
        loadingMessage="Loading knowledgebase sources…"
        emptyMessage="No knowledgebase sources found."
        rowKey={(record) => record.source_id}
        onPageChange={setPageNumber}
        onLimitChange={(nextLimit) => { setLimit(nextLimit); setPageNumber(1); }}
      />

      <Dialog
        open={Boolean(selectedRecord)}
        onOpenChange={(open) => { if (!open) setSelectedRecord(null); }}
      >
        <DialogPortal>
          <DialogBackdrop />
          <DialogPopup className="flex h-screen w-screen max-h-none max-w-none translate-x-[-50%] translate-y-[-50%] flex-col overflow-hidden rounded-none border-0 p-0">
            <DialogHeader className="shrink-0 border-b border-slate-200 px-6 py-4">
              <div className="flex items-center justify-between gap-4">
                <DialogTitle className="truncate">
                  Chunks — {selectedRecord?.name || selectedRecord?.document_id || 'Knowledge source'}
                </DialogTitle>
                <DialogClose
                  aria-label="Close chunks dialog"
                  className="size-9 shrink-0 rounded-full border-none bg-slate-100 p-0 text-slate-500 hover:bg-slate-200"
                >
                  <X className="size-4" />
                </DialogClose>
              </div>
            </DialogHeader>

            <div className="min-h-0 flex-1 p-3">
              {chunksError && (
                <p className="mb-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{chunksError}</p>
              )}
              <AdminDataTable
                records={chunks}
                columns={CHUNK_COLUMNS}
                pagination={{
                  page_number: chunkPageNumber,
                  limit: chunkLimit,
                  total: chunkTotal,
                  total_pages: chunkTotalPages,
                }}
                isLoading={isChunksLoading}
                loadingMessage="Loading chunks…"
                emptyMessage="No chunks found for this document."
                rowKey={(record, index) => String(record.chunk_id ?? record.id ?? index)}
                onPageChange={setChunkPageNumber}
                onLimitChange={(nextLimit) => { setChunkLimit(nextLimit); setChunkPageNumber(1); }}
              />
            </div>
          </DialogPopup>
        </DialogPortal>
      </Dialog>
    </>
  );
}
