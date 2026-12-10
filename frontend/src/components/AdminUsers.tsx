import { useEffect, useState } from 'react';
import { UserPlus } from 'lucide-react';
import { FileService, type AdminUserRecord } from '@/services/FileService';
import { AdminDataTable } from '@/components/admin-table';
import { createTableColumn } from '@/components/admin-table-config';
import { AddAdminUserDialog } from '@/components/AddAdminUserDialog';
import { Button } from '@/components/ui/button';
const openEditLinkClass = 'font-medium text-indigo-600 hover:text-indigo-800 hover:underline';

export function AdminUsers() {
  const [records, setRecords] = useState<AdminUserRecord[]>([]);
  const [pageNumber, setPageNumber] = useState(1);
  const [limit, setLimit] = useState(100);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isAddUserOpen, setIsAddUserOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<AdminUserRecord | null>(null);

  const openEditDialog = (record: AdminUserRecord) => {
    setEditingUser(record);
    setIsAddUserOpen(true);
  };

  const COLUMNS = [
    createTableColumn<AdminUserRecord>('id', 'ID', {
      cell_width: 'w-24',
      cell_header_alignment: 'left',
      cell_data_alignment: 'left',
      cell_custom_component: (record) => (
        <button type="button" className={openEditLinkClass} onClick={() => openEditDialog(record)}>
          {record.id}
        </button>
      ),
    }),
    createTableColumn<AdminUserRecord>('name', 'Name', {
      cell_width: 'w-64',
      cell_header_alignment: 'left',
      cell_data_alignment: 'left',
      cell_custom_component: (record) => (
        <button type="button" className={openEditLinkClass} onClick={() => openEditDialog(record)}>
          {record.name}
        </button>
      ),
    }),
    createTableColumn<AdminUserRecord>('username', 'Username', {
      cell_width: 'w-48',
      cell_header_alignment: 'left',
      cell_data_alignment: 'left',
    }),
    createTableColumn<AdminUserRecord>('created_at', 'Created At', { cell_width: 'w-44' }),
  ];
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let isMounted = true;

    const loadUsers = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await FileService.fetchAdminUsers(pageNumber, limit);
        const payload = response.data;

        if (!payload.success) {
          throw new Error(payload.message || 'Unable to load admin users.');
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
          setError(loadError instanceof Error ? loadError.message : 'Unable to load admin users.');
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    };

    void loadUsers();
    return () => {
      isMounted = false;
    };
  }, [pageNumber, limit, reloadKey]);

  return (
    <>
      {error && (
        <p className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
      )}
      <div className="flex justify-end mb-2">
        <Button type="button" onClick={() => {
          setEditingUser(null);
          setIsAddUserOpen(true);
        }}>
          <UserPlus /> Add User
        </Button>
      </div>
      <AdminDataTable
        records={records}
        columns={COLUMNS}
        pagination={{ page_number: pageNumber, limit, total, total_pages: totalPages }}
        isLoading={isLoading}
        loadingMessage="Loading admin users…"
        emptyMessage="No admin users found."
        rowKey={(record, index) => record.id || index}
        onPageChange={setPageNumber}
        onLimitChange={(nextLimit) => { setLimit(nextLimit); setPageNumber(1); }}
      />
      <AddAdminUserDialog
        key={editingUser ? `edit-${editingUser.id}` : 'add'}
        open={isAddUserOpen}
        onOpenChange={(open) => {
          setIsAddUserOpen(open);
          if (!open) setEditingUser(null);
        }}
        onUserAdded={() => setReloadKey((current) => current + 1)}
        user={editingUser}
      />
    </>
  );
}
