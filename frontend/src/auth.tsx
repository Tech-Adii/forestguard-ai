import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, ApiError } from './api'
import type { Profile, Session } from './types'

interface Auth {
  token: string | null
  user: Profile | null
  checking: boolean
  statusError: string | null
  retry: () => void
  authenticate: (kind: 'login' | 'register', email: string, password: string) => Promise<void>
  signOut: () => void
}
const AuthContext = createContext<Auth | null>(null)
const key = 'forestguard-session'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState(() => sessionStorage.getItem(key))
  const [user, setUser] = useState<Profile | null>(null)
  const [checking, setChecking] = useState(!!token)
  const [statusError, setStatusError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  function signOut() {
    sessionStorage.removeItem(key)
    setUser(null)
    setToken(null)
    setStatusError(null)
    setChecking(false)
  }

  useEffect(() => {
    if (!token) return
    const controller = new AbortController()
    api<Profile>('/auth/me', token, { signal: controller.signal }).then(profile => {
      if (!controller.signal.aborted) {
        setUser(profile)
        setChecking(false)
      }
    }).catch(error => {
      if (controller.signal.aborted) return
      if (error instanceof ApiError && error.status === 401) signOut()
      else {
        setStatusError(error.message)
        setChecking(false)
      }
    })
    return () => controller.abort()
  }, [token, attempt])

  async function authenticate(kind: 'login' | 'register', email: string, password: string) {
    const session = await api<Session>('/auth/' + kind, null, {
      method: 'POST', body: JSON.stringify({ email, password }),
    })
    sessionStorage.setItem(key, session.access_token)
    setUser(session.user)
    setStatusError(null)
    setToken(session.access_token)
  }

  function retry() {
    setChecking(true)
    setStatusError(null)
    setAttempt(current => current + 1)
  }

  return <AuthContext.Provider value={{ token, user, checking, statusError, retry, authenticate, signOut }}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('AuthProvider is missing')
  return auth
}
