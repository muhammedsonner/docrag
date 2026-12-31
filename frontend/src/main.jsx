import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import {
  MutationCache,
  QueryCache,
  QueryClient,
  QueryClientProvider,
} from '@tanstack/react-query'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'

import './index.css'
import App from './App.jsx'
import ErrorBoundary from './components/ErrorBoundary.jsx'
import { authKeys } from './hooks/useAuth.js'
import { useUiStore } from './stores/useUiStore.js'

let queryClient

function handleSessionExpired() {
  queryClient.clear()
  queryClient.setQueryData(authKeys.me, null)
  useUiStore.getState().resetAll()
}

queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (error, query) => {
      if (error?.status === 401 && query.queryKey?.[0] !== 'auth') {
        handleSessionExpired()
      }
    },
  }),
  mutationCache: new MutationCache({
    onError: (error, _variables, _context, mutation) => {
      if (error?.status === 401 && mutation.options.mutationKey?.[0] !== 'auth') {
        handleSessionExpired()
      }
    },
  }),
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      gcTime: 5 * 60_000,
      refetchOnWindowFocus: false,
      retry: (failureCount, error) => {
        const status = error?.status
        if (status >= 400 && status < 500) return false
        return failureCount < 2
      },
    },
  },
})

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <App />
        </BrowserRouter>
        {import.meta.env.DEV && <ReactQueryDevtools initialIsOpen={false} />}
      </QueryClientProvider>
    </ErrorBoundary>
  </StrictMode>
)
