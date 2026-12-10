import { useState } from 'react';
import type { SyntheticEvent } from 'react';
import { EyeIcon, EyeOffIcon, ScaleIcon, UserRound, X, KeyRound } from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  InputGroup,
  InputGroupAddon,
  InputGroupInput,
} from "@/components/ui/input-group"
import { Dialog, DialogBackdrop, DialogPopup, DialogPortal,  DialogHeader,  DialogDescription, DialogClose, DialogFooter} from '@/components/ui/dialog';
import { Toast } from '@/components/ui/toast';
import { FileService } from '@/services/FileService';

interface LoginDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onLoginSuccess: (adminName: string) => void;
}

export function LoginDialog({ open, onOpenChange, onLoginSuccess }: LoginDialogProps) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [isPasswordVisible, setIsPasswordVisible] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [status, setStatus] = useState<{ title: string; description: string } | null>(null);

  const handleSubmit = async (event: SyntheticEvent<HTMLFormElement>) => {
    event.preventDefault();
    setIsSubmitting(true);
    setStatus(null);

    try {
      const response = await FileService.adminLogin({ username, password });

      if (!response.data.success || !response.data.token) {
        setStatus({
          title: 'Login failed',
          description: response.data.message || 'Invalid username or password.',
        });
        return;
      }

      localStorage.setItem('token', response.data.token);
      localStorage.setItem('admin_id', response.data.admin_id || '');
      localStorage.setItem('admin_name', response.data.admin_name || username);
      onOpenChange(false);
      onLoginSuccess(response.data.admin_name || username);
    } catch (error) {
      const description = error instanceof Error
        ? error.message
        : 'Unable to login. Please try again.';
      setStatus({ title: 'Login failed', description });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <Dialog open={open} onOpenChange={onOpenChange}>
        <DialogPortal>
          <DialogBackdrop />
          <DialogPopup className="flex max-h-[calc(100vh-2rem)] max-w-md flex-col overflow-hidden p-0">
            <div className="shrink-0 border-b border-slate-200 bg-white px-6 py-5">
              <div className="flex items-start justify-between gap-4">
                <DialogHeader className="gap-1">
                  <div className="mb-1 flex items-center gap-2 text-indigo-600">
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 ring-1 ring-indigo-100">
                      <ScaleIcon className="h-5 w-5" />
                    </div>
                    <span className="text-[16px] font-bold">Admin Account Login</span>
                    {/* <span className="text-base font-bold text-slate-900">Legal AI Assistant</span> */}
                  </div>
                  {/* <h2 className="text-lg font-semibold text-slate-900">Login to your account</h2> */}
                  <DialogDescription>Enter your credentials below to login to your account</DialogDescription>
                </DialogHeader>
                <DialogClose className="h-9 w-9 shrink-0 rounded-full border-none bg-slate-100 p-0 text-slate-500 hover:bg-slate-200">
                  <X className="h-4 w-4" />
                </DialogClose>
              </div>
            </div>

            <div className="modern-scrollbar min-h-0 flex-1 overflow-y-auto px-6 py-5">
              <form id="login-form" className="space-y-4" onSubmit={handleSubmit}>
                <div className="space-y-1.5">
                  <label htmlFor="admin-username" className="text-sm font-medium text-slate-700">Username</label>
                  <div className="relative">
                    <InputGroup>
                      <InputGroupAddon align="inline-start">
                        <UserRound size={16} />
                      </InputGroupAddon>
                      <InputGroupInput 
                        id="admin-username"
                        name="username"
                        autoComplete="off"
                        value={username}
                        onChange={(event) => setUsername(event.target.value)}
                        placeholder="Enter username" 
                        maxLength={100}
                        required
                      />
                    </InputGroup>                    
                  </div>
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="admin-password" className="text-sm font-medium text-slate-700">Password</label>
                  <div className="relative">
                    <InputGroup>
                      <InputGroupAddon align="inline-start">
                        <KeyRound size={16} />
                      </InputGroupAddon>
                      <InputGroupInput 
                        id="admin-password"
                        name="password"
                        type={isPasswordVisible ? 'text' : 'password'}
                        autoComplete="current-password"
                        value={password}
                        onChange={(event) => setPassword(event.target.value)}
                        className="h-10 pr-10"
                        placeholder="Enter password"
                        required
                      />
                      <InputGroupAddon align="inline-end" className='cursor-pointer'
                      aria-label={isPasswordVisible ? 'Hide password' : 'View password'}
                      title={isPasswordVisible ? 'Hide password' : 'View password'}
                      onClick={() => setIsPasswordVisible((visible) => !visible)} >
                        {isPasswordVisible ? <EyeOffIcon /> : <EyeIcon />}
                      </InputGroupAddon>
                    </InputGroup>
                  </div>
                </div>
              </form>
            </div>

            <DialogFooter className="shrink-0 border-t border-slate-200 bg-slate-50/80 px-6 py-4">
              <Button
                type="submit"
                form="login-form"
                className="h-10 w-full"
                disabled={isSubmitting}
              >
                {isSubmitting ? 'Logging in…' : 'Login'}
              </Button>
            </DialogFooter>
          </DialogPopup>
        </DialogPortal>
      </Dialog>

      {status && (
        <Toast
          title={status.title}
          description={status.description}
          variant="destructive"
          position="top-center"
          onClose={() => setStatus(null)}
        />
      )}
    </>
  );
}
