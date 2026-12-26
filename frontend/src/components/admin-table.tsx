import { ChevronLeft, ChevronRight } from 'lucide-react';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import {
  Pagination,
  PaginationContent,
  PaginationItem,
  PaginationLink,
  PaginationNext,
  PaginationPrevious,
} from '@/components/ui/pagination';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';

import type { Key } from 'react';
import type { DataTableColumn, DataTablePagination, TextAlignment } from '@/components/admin-table-config';
import { formatTableCell, getRecordValue, ROW_LIMIT_OPTIONS } from '@/components/admin-table-config';

interface AdminDataTableProps<T> {
  records: T[];
  columns: DataTableColumn<T>[];
  pagination: DataTablePagination;
  isLoading: boolean;
  emptyMessage: string;
  loadingMessage: string;
  rowKey: (record: T, index: number) => Key;
  onPageChange: (page: number) => void;
  onLimitChange: (limit: number) => void;
}

function getVisiblePages(pageNumber: number, totalPages: number): Array<number | 'ellipsis'> {
  if (totalPages <= 7) return Array.from({ length: totalPages }, (_, index) => index + 1);
  if (pageNumber <= 4) return [1, 2, 3, 4, 5, 'ellipsis', totalPages];
  if (pageNumber >= totalPages - 3) {
    return [1, 'ellipsis', totalPages - 4, totalPages - 3, totalPages - 2, totalPages - 1, totalPages];
  }
  return [1, 'ellipsis', pageNumber - 1, pageNumber, pageNumber + 1, 'ellipsis', totalPages];
}

function alignmentClass(alignment: TextAlignment) {
  if (alignment === 'center') return 'text-center';
  if (alignment === 'right') return 'text-right';
  return 'text-left';
}

function overflowClass(column: DataTableColumn<unknown>) {
  if (column.cell_text_overflow === 'hidden') return 'overflow-hidden whitespace-nowrap';
  if (column.cell_text_overflow === 'scroll') return 'overflow-x-auto whitespace-nowrap';
  return 'overflow-hidden text-ellipsis whitespace-nowrap';
}

export function AdminDataTable<T>({
  records,
  columns,
  pagination,
  isLoading,
  emptyMessage,
  loadingMessage,
  rowKey,
  onPageChange,
  onLimitChange,
}: AdminDataTableProps<T>) {
  const { page_number: pageNumber, limit, total, total_pages: totalPages } = pagination;
  const visiblePages = getVisiblePages(pageNumber, totalPages);

  return (
    <section className="flex min-h-[32rem] w-full flex-col gap-3 md:h-full md:min-h-0">
      <div className="flex w-full flex-col items-stretch justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 sm:flex-row sm:flex-wrap sm:items-center sm:gap-3">
        <div className="flex items-center gap-2 text-sm text-slate-600">
          <span>Rows per page</span>
          <Select value={String(limit)} onValueChange={(value) => onLimitChange(Number(value))}>
            <SelectTrigger size="sm" className="w-20" aria-label="Rows per page">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="w-20">
              {ROW_LIMIT_OPTIONS.map((option) => (
                <SelectItem key={option} value={String(option)}>{option}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <Pagination className="mx-0 w-full justify-start overflow-x-auto sm:w-auto sm:justify-center">
          <PaginationContent className="w-max shrink-0">
            <PaginationItem>
              <PaginationPrevious
                disabled={isLoading || pageNumber <= 1}
                onClick={() => onPageChange(Math.max(1, pageNumber - 1))}
              >
                <ChevronLeft /> Previous
              </PaginationPrevious>
            </PaginationItem>
            {visiblePages.map((page, index) => (
              <PaginationItem key={page === 'ellipsis' ? `ellipsis-${index}` : page}>
                {page === 'ellipsis' ? (
                  <span className="px-1 text-sm text-slate-400">…</span>
                ) : (
                  <PaginationLink
                    isActive={pageNumber === page}
                    disabled={isLoading}
                    onClick={() => onPageChange(page)}
                  >
                    {page}
                  </PaginationLink>
                )}
              </PaginationItem>
            ))}
            <PaginationItem>
              <PaginationNext
                disabled={isLoading || pageNumber >= totalPages}
                onClick={() => onPageChange(Math.min(totalPages, pageNumber + 1))}
              >
                Next <ChevronRight />
              </PaginationNext>
            </PaginationItem>
          </PaginationContent>
        </Pagination>

        <p className="text-sm text-slate-500 sm:ml-auto">
          {total > 0 ? `${total} records · Page ${pageNumber} of ${totalPages}` : `Page ${pageNumber}`}
        </p>
      </div>

      <div
        className="min-h-0 w-full flex-1 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm"
        aria-label={isLoading ? loadingMessage : undefined}
      >
        <div className="modern-scrollbar h-full max-h-full overflow-auto overscroll-contain">
          <Table className="relative min-w-full border-separate border-spacing-0 bg-white">
            <TableHeader>
              <TableRow className="border-b-0 hover:bg-white">
                <TableHead className="sticky top-0 left-0 z-30 h-10 w-14 border-b border-slate-200 bg-white px-3 text-center text-xs font-bold text-slate-900">#</TableHead>
                {columns.map((column) => (
                  <TableHead
                    key={column.cell_name}
                    className={`sticky top-0 z-20 h-10 border-b border-slate-200 bg-white px-3 text-xs font-bold whitespace-nowrap text-slate-900 ${alignmentClass(column.cell_header_alignment)} ${column.cell_width ?? 'w-48'}`}
                  >
                    {column.cell_header_title}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoading ? (
                Array.from({ length: 10 }, (_, rowIndex) => (
                  <TableRow key={`skeleton-${rowIndex}`}>
                    <TableCell className="sticky left-0 z-10 w-14 border-b border-slate-100 bg-white px-3">
                      <div className="mx-auto h-3 w-5 animate-pulse rounded bg-slate-200" />
                    </TableCell>
                    {columns.map((column) => (
                      <TableCell
                        key={column.cell_name}
                        className={`border-b border-slate-100 px-3 py-2 ${column.cell_width ?? 'w-48 max-w-48'} ${alignmentClass(column.cell_data_alignment)}`}
                      >
                        <div className="h-3 w-full max-w-40 animate-pulse rounded bg-slate-200" />
                      </TableCell>
                    ))}
                  </TableRow>
                ))
              ) : records.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={columns.length + 1} className="h-24 text-center text-slate-500">
                    {emptyMessage}
                  </TableCell>
                </TableRow>
              ) : records.map((record, index) => (
                <TableRow key={rowKey(record, index)}>
                  <TableCell className="sticky left-0 z-10 w-14 border-b border-slate-100 bg-white px-3 text-center text-xs text-slate-500">
                    {(pageNumber - 1) * limit + index + 1}
                  </TableCell>
                  {columns.map((column) => {
                    const displayValue = formatTableCell(getRecordValue(record, column.cell_name));
                    return (
                      <TableCell
                        key={column.cell_name}
                        className={`border-b border-slate-100 px-3 py-2 text-xs text-slate-700 ${column.cell_width ?? 'w-48'} ${alignmentClass(column.cell_data_alignment)}`}
                        title={displayValue}
                      >
                        {column.cell_custom_component ? (
                          column.cell_custom_component(record, index)
                        ) : (
                          <span className={`block w-full ${overflowClass(column as DataTableColumn<unknown>)}`}>
                            {displayValue}
                          </span>
                        )}
                      </TableCell>
                    );
                  })}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </div>
    </section>
  );
}
