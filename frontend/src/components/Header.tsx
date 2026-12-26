import { LogInIcon, LogOutIcon} from 'lucide-react';
import { UploadDocumentForm } from './UploadDocumentForm';
import { Button } from './ui/button';

interface HeaderProps {
  currentView: 'workspace' | 'dashboard';
  onLoginClick: () => void;
  onLogout: () => void;
}

export function Header({ currentView, onLoginClick, onLogout }: HeaderProps) {
  return (
    <header className="z-30 flex h-10 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-2 sm:px-5">
      <div className="flex flex-row items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span> <img src="/favicon-32x32.svg" /> </span>
          <span className="text-base font-bold tracking-tight text-indigo-600 sm:text-xl">LexAudit <small className="hidden text-sm font-normal text-slate-600 sm:inline">( Contract Document Analyser )</small></span>
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        {currentView === 'workspace' ? (
          <>
            <UploadDocumentForm />
            <Button
              type="button"
              size="icon"
              aria-label="Login"
              title="Login"
              onClick={onLoginClick}
            >
              <LogInIcon />
            </Button>
          </>
        ) : (
          <Button
            type="button"
            size="icon"
            aria-label="Logout"
            title="Logout"
            onClick={onLogout}
          >
            <LogOutIcon />
          </Button>
        )}
      </div>
    </header>
  );
}
