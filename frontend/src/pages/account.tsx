import { ArrowRight, Leaf, LoaderCircle, LockKeyhole } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '../auth'
import { State } from '../components/ui'

export function Account({ kind }: { kind: 'login' | 'register' }) {
  const [params] = useSearchParams()
  const { user, authenticate, checking, statusError, retry } = useAuth()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const next = params.get('next') || '/dashboard'
  const target = /^\/(dashboard|analyze|alerts|map|reports)([/?#]|$)/.test(next) ? next : '/dashboard'
  if (user) return <Navigate to={target} replace/>
  const register = kind === 'register'

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPending(true)
    setError('')
    const data = new FormData(event.currentTarget)
    try { await authenticate(kind, String(data.get('email')), String(data.get('password'))) }
    catch (failure) { setError((failure as Error).message) }
    finally { setPending(false) }
  }

  return <div className="shell account-page">
    <div className="account-aside"><Leaf size={38}/><h1>Start with a study area.</h1><p>Save comparisons to your workspace and download them as CSV or JSON.</p></div>
    <section className="panel account-panel">
      <span className="feature-icon"><LockKeyhole size={21}/></span>
      <h2>{register ? 'Create an account' : 'Sign in'}</h2>
      <p>{register ? 'Use your email to save analyses.' : 'Access your saved analyses and reports.'}</p>
      <State loading={checking} error={statusError || undefined} retry={retry}/>
      <form className="form-stack" onSubmit={submit} key={kind}>
        <label>Email address<input type="email" name="email" autoComplete="email" required maxLength={254} placeholder="you@example.com"/></label>
        <label>Password<input type="password" name="password" autoComplete={register ? 'new-password' : 'current-password'}
          minLength={8} maxLength={128} required placeholder="At least 8 characters"/></label>
        <State error={error}/>
        <button className="button button-primary" disabled={pending || checking}>{register ? 'Create account' : 'Sign in'}
          {pending ? <LoaderCircle className="animate-spin" size={17}/> : <ArrowRight size={17}/>}</button>
      </form>
      <p className="account-switch">{register ? 'Already have an account? ' : 'New to ForestGuard? '}
        <Link to={(register ? '/login' : '/register') + '?next=' + encodeURIComponent(target)}>{register ? 'Sign in' : 'Create an account'}</Link></p>
    </section>
  </div>
}
