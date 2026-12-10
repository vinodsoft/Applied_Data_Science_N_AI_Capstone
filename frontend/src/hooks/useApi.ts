import { useState, useCallback } from 'react';
import type { AxiosResponse, AxiosProgressEvent } from 'axios';

type ApiFunction<TData, TArgs extends unknown[]> = (...args: TArgs) => Promise<AxiosResponse<TData>>;

export function useApi<TData, TArgs extends unknown[]>(apiFunc: ApiFunction<TData, TArgs>) {
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number>(0); 

  const handleProgress = (progressEvent: AxiosProgressEvent) => {
    if (progressEvent.total) {
      const percentCompleted = Math.round((progressEvent.loaded * 100) / progressEvent.total);
      setUploadProgress(percentCompleted);
    }
  };

  const request = useCallback(async (...args: TArgs): Promise<TData> => {
    setIsLoading(true);
    setError(null);
    setUploadProgress(0); 
    try {
      const response = await apiFunc(...args);
      return response.data;
    } catch (err: unknown) {
        if(err instanceof Error) {
            const errorMessage = err?.message || 'Something went wrong while calling API';
            setError(errorMessage);
            throw err;
        }
      const errorMessage = 'Something went wrong while calling API';
      setError(errorMessage);
      throw new Error(errorMessage, { cause: err });
    } finally {
      setIsLoading(false);
    }
  }, [apiFunc]);

  return { isLoading, error, uploadProgress, handleProgress, request };
}