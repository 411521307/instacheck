import { StrictMode, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import SimpleView from './SimpleView.jsx'
import AuthGate from './AuthGate.jsx'

function Root() {
  const [view, setView] = useState(() => {
    const params = new URLSearchParams(window.location.search)
    return params.get('view') === 'simple' ? 'simple' : 'tech'
  })

  function switchView(next) {
    setView(next)
    const url = new URL(window.location.href)
    url.searchParams.set('view', next)
    window.history.replaceState({}, '', url)
  }

  const content = view === 'simple'
    ? <SimpleView onSwitchToTech={() => switchView('tech')} />
    : <App onSwitchToSimple={() => switchView('simple')} />
  return <AuthGate>{content}</AuthGate>
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <Root />
  </StrictMode>,
)
