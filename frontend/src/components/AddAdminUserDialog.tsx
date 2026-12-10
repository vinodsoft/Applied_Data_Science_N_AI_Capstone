import { useState, type SyntheticEvent } from 'react';
import { EyeIcon, EyeOffIcon, UserRoundPlus, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from '@/components/ui/input-group';
import {
  Dialog,
  DialogBackdrop,
  DialogClose,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogPopup,
  DialogPortal,
} from '@/components/ui/dialog';
import { Toast } from '@/components/ui/toast';
import { FileService } from '@/services/FileService';

const INVALID_NAME_CHARS = /[[\]{}()\\/:'".;#@$^&*]/;
const INVALID_USERNAME_CHARS = /[[\]{}()\\/:'".;#@$^&*]/;

function getPasswordStrength(password: string): 'weak' | 'average' | 'strong' {
  let score = 0;
  if (password.length >= 8) score += 1;
  if (password.length >= 12) score += 1;
  if (/[a-z]/.test(password) && /[A-Z]/.test(password)) score += 1;
  if (/\d/.test(password)) score += 1;
  if (/[^A-Za-z0-9]/.test(password)) score += 1;
  if (score <= 2) return 'weak';
  if (score <= 4) return 'average';
  return 'strong';
}

interface AddAdminUserDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onUserAdded: () => void;
  user?: {
    id: string | number;
    name: string;
    username: string;
  } | null;
}

export function AddAdminUserDialog({ open, onOpenChange, onUserAdded, user = null }: AddAdminUserDialogProps) {
  const [fullName, setFullName] = useState(user?.name ?? '');
  const [username, setUsername] = useState(user?.username ?? '');
  const [password, setPassword] = useState('');
  const [isPasswordVisible, setIsPasswordVisible] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [status, setStatus] = useState<{ title: string; description: string; destructive: boolean } | null>(null);

  const resetForm = () => {
    setFullName('');
    setUsername('');
    setPassword('');
    setIsPasswordVisible(false);
    setStatus(null);
  };

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen) resetForm();
    onOpenChange(nextOpen);
  };

  const fullNameValid = fullName.length > 0
    && /^[A-Za-z]/.test(fullName)
    && !INVALID_NAME_CHARS.test(fullName);
  const usernameValid = username.length > 0 && !INVALID_USERNAME_CHARS.test(username);
  const passwordStrength = getPasswordStrength(password);

  const handleSubmit = async (event: SyntheticEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (!fullNameValid) {
      setStatus({ title: 'Invalid full name', description: 'Start with a letter and remove unsupported characters.', destructive: true });
      return;
    }
    if (!usernameValid) {
      setStatus({ title: 'Invalid username', description: 'Remove unsupported characters from the username.', destructive: true });
      return;
    }

    setIsSubmitting(true);
    setStatus(null);
    try {
      const response = user
        ? await FileService.updateAdminUser({
            id: user.id,
            name: fullName,
            username,
            ...(password ? { password } : {}),
          })
        : await FileService.addAdminUser({ name: fullName, username, password });
      if (!response.data.success) {
        setStatus({
          title: user ? 'Unable to update user' : 'Unable to add user',
          description: response.data.message || 'Please try again.',
          destructive: true,
        });
        return;
      }
      setStatus({
        title: user ? 'User updated' : 'User added',
        description: `${fullName} was ${user ? 'updated' : 'added'} successfully.`,
        destructive: false,
      });
      onUserAdded();
      resetForm();
      onOpenChange(false);
    } catch (error) {
      setStatus({
        title: 'Unable to add user',
        description: error instanceof Error ? error.message : 'Please try again.',
        destructive: true,
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  const strengthClasses = {
    weak: 'bg-red-500',
    average: 'bg-amber-500',
    strong: 'bg-emerald-500',
  };

  return (
    <>
      <Dialog open={open} onOpenChange={handleOpenChange}>
        <DialogPortal>
          <DialogBackdrop />
          <DialogPopup className="flex h-[min(520px,calc(100vh-2rem))] max-h-[calc(100vh-2rem)] max-w-md flex-col overflow-hidden p-0">
            <div className="shrink-0 border-b border-slate-200 px-6 py-5">
              <div className="flex items-start justify-between gap-4">
                <DialogHeader className="gap-1">
                  <div className="mb-1 flex items-center gap-2 text-indigo-600">
                    <div className="flex size-9 items-center justify-center rounded-lg bg-indigo-50 ring-1 ring-indigo-100">
                      <UserRoundPlus className="size-5" />
                    </div>
                    <span className="text-[16px] font-bold">{user ? 'Edit User' : 'Add User'}</span>
                  </div>
                  <DialogDescription>{user ? 'Update the administrator account.' : 'Create an administrator account.'}</DialogDescription>
                </DialogHeader>
                <DialogClose className="size-9 shrink-0 rounded-full border-none bg-slate-100 p-0 text-slate-500 hover:bg-slate-200">
                  <X className="size-4" />
                </DialogClose>
              </div>
            </div>

            <div className="modern-scrollbar min-h-0 flex-1 overflow-y-auto px-6 py-4">
              <form id="add-admin-user-form" className="space-y-4" onSubmit={handleSubmit}>
                <div className="space-y-1.5">
                  <label htmlFor="full-name" className="text-sm font-medium text-slate-700">Full Name</label>
                  <Input
                    id="full-name"
                    value={fullName}
                    maxLength={100}
                    autoComplete="name"
                    placeholder="Enter full name"
                    aria-invalid={!fullNameValid && fullName.length > 0}
                    onChange={(event) => {
                      const value = event.target.value;
                      if (value.length <= 100) setFullName(value);
                    }}
                    required
                  />
                  <p className="text-xs text-slate-500">Start with a letter. Maximum 100 characters.</p>
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="new-username" className="text-sm font-medium text-slate-700">User Name</label>
                  <Input
                    id="new-username"
                    value={username}
                    maxLength={50}
                    autoComplete="username"
                    placeholder="Enter user name"
                    aria-invalid={!usernameValid && username.length > 0}
                    onChange={(event) => {
                      const value = event.target.value;
                      if (value.length <= 50) setUsername(value);
                    }}
                    required
                  />
                  <p className="text-xs text-slate-500">Maximum 50 characters.</p>
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="new-password" className="text-sm font-medium text-slate-700">Password</label>
                  <InputGroup>
                    <InputGroupInput
                      id="new-password"
                      type={isPasswordVisible ? 'text' : 'password'}
                      value={password}
                      autoComplete="new-password"
                      placeholder={user ? 'Leave blank to keep current password' : 'Enter password'}
                      onChange={(event) => setPassword(event.target.value)}
                      required={!user}
                    />
                    <InputGroupAddon align="inline-end" className="cursor-pointer">
                      <InputGroupButton
                        size="icon-sm"
                        aria-label={isPasswordVisible ? 'Hide password' : 'Show password'}
                        title={isPasswordVisible ? 'Hide password' : 'Show password'}
                        onClick={() => setIsPasswordVisible((visible) => !visible)}
                      >
                        {isPasswordVisible ? <EyeOffIcon /> : <EyeIcon />}
                      </InputGroupButton>
                    </InputGroupAddon>
                  </InputGroup>

                  <div className="h-6 space-y-1" aria-live="polite">
                    {password.length > 0 && (
                      <>
                        <div className="grid grid-cols-3 gap-1">
                          {[0, 1, 2].map((index) => (
                            <span
                              key={index}
                              className={`h-1.5 rounded-full ${index < (passwordStrength === 'weak' ? 1 : passwordStrength === 'average' ? 2 : 3) ? strengthClasses[passwordStrength] : 'bg-slate-200'}`}
                            />
                          ))}
                        </div>
                        <p className={`text-xs font-medium capitalize ${passwordStrength === 'strong' ? 'text-emerald-600' : passwordStrength === 'average' ? 'text-amber-600' : 'text-red-600'}`}>
                          {passwordStrength}
                        </p>
                      </>
                    )}
                  </div>
                </div>
              </form>
            </div>

            <DialogFooter className="shrink-0 border-t border-slate-200 bg-slate-50/80 px-6 py-4">
              <Button type="button" variant="outline" onClick={() => handleOpenChange(false)} disabled={isSubmitting}>Cancel</Button>
              <Button
                type="submit"
                form="add-admin-user-form"
                disabled={isSubmitting || !fullNameValid || !usernameValid || (!user && password.length === 0)}
              >
                {isSubmitting ? (user ? 'Updating…' : 'Adding…') : (user ? 'Update User' : 'Add User')}
              </Button>
            </DialogFooter>
          </DialogPopup>
        </DialogPortal>
      </Dialog>

      {status && (
        <Toast
          title={status.title}
          description={status.description}
          variant={status.destructive ? 'destructive' : 'default'}
          position="top-center"
          onClose={() => setStatus(null)}
        />
      )}
    </>
  );
}
