import { ArrowRight, Leaf, Menu, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { useAuth } from './auth'
import { Brand, Heading } from './components/ui'
import { Home, About } from './pages/info'
import { Dashboard } from './pages/dashboard'
import { Analyze } from './pages/analyze'
import { Alerts, Explore } from './pages/monitor'
import { Reports, Report } from './pages/reports'
import { Account } from './pages/account'
import { UseCases } from './pages/usecases'

const links = [['/dashboard', 'Dashboard'], ['/analyze', 'Analyze'], ['/reports', 'Reports'], ['/map', 'Explore map'], ['/alerts', 'Alerts'], ['/about', 'Methodology']]

function Navigation() {
  const { user, signOut } = useAuth()
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  useEffect(() => setOpen(false), [pathname])
  return <header className="site-header"><div className="shell nav-shell">
    <Brand/>
    <button className="icon-button menu-button" aria-expanded={open} aria-controls="primary-nav" aria-label={open ? 'Close menu' : 'Open menu'}
      onClick={() => setOpen(!open)}>{open ? <X size={22}/> : <Menu size={22}/>}</button>
    <nav id="primary-nav" className={open ? 'nav-links is-open' : 'nav-links'} aria-label="Primary">
      {links.map(([url, label]) => <NavLink key={url} to={url}>{label}</NavLink>)}
    </nav>
    <div className="nav-account">
      {user ? <button className="button button-small button-light" onClick={signOut}>Sign out</button>
        : <Link className="button button-small button-light" to="/login">Sign in <ArrowRight size={15}/></Link>}
    </div>
  </div></header>
}

function Footer() {
  return <footer className="site-footer"><div className="shell footer-inner">
    <span className="footer-brand"><Leaf size={17}/> ForestGuard AI</span>
    <p>Forest monitoring for education and research.</p>
    <div><Link to="/about">Methodology</Link><a href="https://sdgs.un.org/goals">UN Sustainable Development Goals</a></div>
  </div></footer>
}

export function App() {
  const { pathname } = useLocation()
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])
  return <>
    <a className="skip-link" href="#main">Skip to content</a><Navigation/>
    <main id="main">
      <Routes>
        <Route path="/" element={<Home/>}/>
        <Route path="/dashboard" element={<Dashboard/>}/>
        <Route path="/analyze" element={<Analyze/>}/>
        <Route path="/alerts" element={<Alerts/>}/>
        <Route path="/map" element={<Explore/>}/>
        <Route path="/reports" element={<Reports/>}/>
        <Route path="/reports/:id" element={<Report/>}/>
        <Route path="/use-cases" element={<UseCases/>}/>
        <Route path="/about" element={<About/>}/>
        <Route path="/login" element={<Account kind="login"/>}/>
        <Route path="/register" element={<Account kind="register"/>}/>
        <Route path="*" element={<div className="shell page"><Heading title="Page not found"/><Link className="button button-primary" to="/">Back to home</Link></div>}/>
      </Routes>
    </main>
    <Footer/>
  </>
}
