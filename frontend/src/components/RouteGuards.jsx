import { Loader2 } from 'lucide-react'
import { Navigate, useLocation } from 'react-router-dom'
import { useMe } from '../hooks/useAuth.js'

function AuthLoadingScreen() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-bg text-muted">
      <Loader2 className="size-5 animate-spin" />
    </div>
  )
}

export function ProtectedRoute({ children }) {
  const { data: user, isPending } = useMe()
  const location = useLocation()

  if (isPending) {
    return <AuthLoadingScreen />
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  return children
}

export function GuestRoute({ children }) {
  const { data: user, isPending } = useMe()
  const location = useLocation()

  if (isPending) {
    return <AuthLoadingScreen />
  }

  if (user) {
    const fromPath = location.state?.from?.pathname
    const target = fromPath && fromPath !== '/login' ? fromPath : '/'
    return <Navigate to={target} replace />
  }

  return children
}
