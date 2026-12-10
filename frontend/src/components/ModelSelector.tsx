import { useCallback, useEffect, useState } from 'react';
import { CogIcon, RefreshCcw } from 'lucide-react';
import {
    Select,
    SelectContent,
    SelectGroup,
    SelectItem,
    SelectLabel,
    SelectTrigger,
    SelectValue,
} from '@/components/ui/select';
import { Toast } from '@/components/ui/toast';
import {
    FileService,
    type AIModelProvider,
} from '@/services/FileService';
import { Button } from './ui/button';

export function ModelSelector() {
    const [providers, setProviders] = useState<AIModelProvider[]>([]);
    const [selectedModelId, setSelectedModelId] = useState<string | null>(null);
    const [isLoadingModels, setIsLoadingModels] = useState(false);
    const [isSettingModel, setIsSettingModel] = useState(false);
    const [status, setStatus] = useState<{ title: string; description: string; variant: 'default' | 'destructive' } | null>(null);

    const loadModels = useCallback(async () => {
        setIsLoadingModels(true);
        try {
            const response = await FileService.fetchAIModels();
            if (!response.data.success) {
                throw new Error(response.data.message || 'Unable to fetch available models.');
            }

            const availableProviders = response.data.available_models ?? [];
            setProviders(availableProviders);
            const selectedModelId = response.data.selected_model_id
                ?? localStorage.getItem('selected_ai_model')
                ?? availableProviders[0]?.models[0]?.id
                ?? null;
            if (selectedModelId) {
                localStorage.setItem('selected_ai_model', selectedModelId);
            }
            setSelectedModelId(selectedModelId);
        } catch (error) {
            const message = error instanceof Error ? error.message : 'Unable to fetch available models.';
            setStatus({ title: 'Model list unavailable', description: message, variant: 'destructive' });
        } finally {
            setIsLoadingModels(false);
        }
    }, []);

    useEffect(() => {
        let ignore = false;

        const loadInitialModels = async () => {
            setIsLoadingModels(true);
            try {
                const response = await FileService.fetchAIModels();
                if (!response.data.success) {
                    throw new Error(response.data.message || 'Unable to fetch available models.');
                }

                if (!ignore) {
                    const availableProviders = response.data.available_models ?? [];
                    setProviders(availableProviders);
                    const initialModelId = response.data.selected_model_id
                        ?? localStorage.getItem('selected_ai_model')
                        ?? availableProviders[0]?.models[0]?.id
                        ?? null;
                    if (initialModelId) {
                        localStorage.setItem('selected_ai_model', initialModelId);
                    }
                    setSelectedModelId(initialModelId);
                }
            } catch (error) {
                if (!ignore) {
                    const message = error instanceof Error ? error.message : 'Unable to fetch available models.';
                    setStatus({ title: 'Model list unavailable', description: message, variant: 'destructive' });
                }
            } finally {
                if (!ignore) {
                    setIsLoadingModels(false);
                }
            }
        };

        void loadInitialModels();
        return () => {
            ignore = true;
        };
    }, []);

    const handleModelChange = async (modelId: string | null) => {
        if (!modelId) return;

        setSelectedModelId(modelId);
        localStorage.setItem('selected_ai_model', modelId);
        setIsSettingModel(true);
        setStatus(null);
        try {
            const response = await FileService.setAIModel(modelId);
            if (!response.data.success) {
                throw new Error(response.data.message || 'Unable to set the selected model.');
            }

            setStatus({
                title: 'Model selected',
                description: response.data.message || 'AI model updated successfully.',
                variant: 'default',
            });
        } catch (error) {
            const message = error instanceof Error ? error.message : 'Unable to set the selected model.';
            setStatus({ title: 'Model selection failed', description: message, variant: 'destructive' });
        } finally {
            setIsSettingModel(false);
        }
    };

    return (
        <>
            <div className="flex items-center gap-1.5">
            <Select
                value={selectedModelId}
                onValueChange={(value: string | null) => void handleModelChange(value)}
                disabled={isLoadingModels || isSettingModel || providers.length === 0}
            >
                <SelectTrigger className="min-w-60" aria-label="Select AI model">
                    <CogIcon size={16} />
                    <SelectValue placeholder={isLoadingModels ? 'Loading models...' : 'Select model'} />
                </SelectTrigger>
                <SelectContent className="w-64">
                    {providers.map((provider) => (
                        <SelectGroup key={provider.name}>
                            <SelectLabel>{provider.name}</SelectLabel>
                            {provider.models.map((model) => (
                                <SelectItem key={model.id} value={model.id}>
                                    {model.name}
                                </SelectItem>
                            ))}
                        </SelectGroup>
                    ))}
                </SelectContent>
            </Select>
            <Button 
                variant="secondary" 
                size="icon"
                type="button"
                aria-label="Refresh available AI models"
                title="Refresh available AI models"
                disabled={isLoadingModels || isSettingModel}
                onClick={() => void loadModels()}
            >
                <RefreshCcw size={16} className={isLoadingModels ? 'animate-spin' : ''} />
            </Button>
            </div>
            {status && (
                <Toast
                    title={status.title}
                    description={status.description}
                    variant={status.variant}
                    position="top-center"
                    swipeDirection="up"
                    onClose={() => setStatus(null)}
                />
            )}
        </>
    );
}
