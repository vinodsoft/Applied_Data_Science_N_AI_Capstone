import { useCallback, useMemo, useRef, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { Header } from '@/components/Header';
import { LeftPanel } from '@/components/LeftPanel';
import { RightPanel } from '@/components/RightPanel';
import { RightHeader, type Counter } from '@/components/RightHeader';
import { Footer } from './components/Footer';
import type { CitationPayload } from '@/services/FileService';
import { LoginDialog } from '@/components/LoginDialog';
import { Dashboard } from '@/components/Dashboard';

export default function App() {
  const [selectedDocumentId, setSelectedDocumentId] = useState<string | null>(null);
  const [selectedCounter, setSelectedCounter] = useState<Counter>('all');
  const [citations, setCitations] = useState<CitationPayload[]>([]);
  const [selectedPatches, setSelectedPatches] = useState<Record<string, boolean>>({});
  const cancelAnalysisRef = useRef<() => void>(() => {});
  const resetMatrixCountersRef = useRef<() => void>(() => {});
  const registerAnalysisCancel = useCallback((cancel: () => void) => {
    cancelAnalysisRef.current = cancel;
  }, []);
  const registerSelectionReset = useCallback((reset: () => void) => {
    resetMatrixCountersRef.current = reset;
  }, []);
  const [isLoginOpen, setIsLoginOpen] = useState(false);
  const [isDocumentPanelOpen, setIsDocumentPanelOpen] = useState(true);
  const [currentView, setCurrentView] = useState<'workspace' | 'dashboard'>(() =>
    localStorage.getItem('token') ? 'dashboard' : 'workspace',
  );
  const [adminName, setAdminName] = useState(() => localStorage.getItem('admin_name') || 'Admin');

  const anomaliesDetected = useMemo(() => {
    if (selectedCounter === 'all') {
      return citations.length;
    }

    const severity = selectedCounter === 'highRisk' ? 'high' : selectedCounter;
    return citations.filter((citation) => citation.severity === severity).length;
  }, [citations, selectedCounter]);

  const selectedPatchCount = useMemo(
    () => Object.values(selectedPatches).filter(Boolean).length,
    [selectedPatches],
  );

  const handleLoginSuccess = (name: string) => {
    setAdminName(name);
    setCurrentView('dashboard');
  };

  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('admin_id');
    localStorage.removeItem('admin_name');
    sessionStorage.removeItem('admin_active_menu');
    setCurrentView('workspace');
  };

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-slate-100 font-sans text-slate-900">
      {currentView === 'workspace' && (
      <Header
        currentView={currentView}
        onLoginClick={() => setIsLoginOpen(true)}
        onLogout={handleLogout}
      />
      )}
      {currentView === 'dashboard' ? (
        <Dashboard adminName={adminName} onLogout={handleLogout} />
      ) : (
      <main className="flex min-h-0 flex-1 flex-col overflow-hidden animate-in fade-in-0 duration-300 md:flex-row">
        <section className="flex w-full min-w-0 shrink-0 flex-col overflow-hidden border-b border-slate-200 bg-slate-50/70 md:w-1/2 md:min-w-[360px] md:border-b-0 md:border-r">
          <button
            type="button"
            className="flex h-10 shrink-0 items-center justify-between bg-white px-3 text-sm font-semibold text-slate-700 md:hidden"
            aria-expanded={isDocumentPanelOpen}
            aria-controls="document-selection-panel"
            onClick={() => setIsDocumentPanelOpen((isOpen) => !isOpen)}
          >
            <span>Document selection</span>
            <ChevronDown
              className={`size-4 transition-transform duration-300 ${isDocumentPanelOpen ? 'rotate-180' : ''}`}
              aria-hidden="true"
            />
          </button>
          <div
            id="document-selection-panel"
            className={`overflow-hidden transition-[height,opacity] duration-300 ease-in-out md:h-auto md:min-h-0 md:flex-1 md:opacity-100 ${
              isDocumentPanelOpen ? 'h-[40vh] opacity-100' : 'h-0 opacity-0'
            }`}
          >
            <LeftPanel
              onBeforeSelection={() => {
                cancelAnalysisRef.current();
                resetMatrixCountersRef.current();
              }}
              onSelectionChange={(documentId) => {
                setSelectedDocumentId(documentId);
                setSelectedCounter('all');
                setCitations([]);
                setSelectedPatches({});
              }}
            />
          </div>
        </section>
        <section className="flex min-h-0 flex-1 flex-col overflow-hidden bg-slate-100/50 md:w-1/2">
          <RightHeader
            selectedDocumentId={selectedDocumentId}
            onCounterChange={setSelectedCounter}
            onCitation={(citation) => setCitations((previous) =>
              previous.some((item) => item.chunk_id === citation.chunk_id)
                ? previous
                : [citation, ...previous],
            )}
            onAnalysisStart={() => {
              setCitations([]);
              setSelectedPatches({});
            }}
            onRegisterAnalysisCancel={registerAnalysisCancel}
            onRegisterSelectionReset={registerSelectionReset}
          />
          <RightPanel
            selectedDocumentId={selectedDocumentId}
            selectedCounter={selectedCounter}
            citations={citations}
            selectedPatches={selectedPatches}
            onSelectedPatchesChange={setSelectedPatches}
          />
        </section>
      </main>
      )}
      {currentView === 'workspace' && (
        <Footer
          selectedDocumentId={selectedDocumentId}
          selectedPatches={selectedPatchCount}
          anomaliesDetected={anomaliesDetected}
          citations={citations}
          selectedPatchIds={selectedPatches}
        />
      )}
      <LoginDialog
        open={isLoginOpen}
        onOpenChange={setIsLoginOpen}
        onLoginSuccess={handleLoginSuccess}
      />
    </div >
  );
}
