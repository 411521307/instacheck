import { StrictMode, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import SimpleView from './SimpleView.jsx'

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

  if (view === 'simple') {
    return <SimpleView onSwitchToTech={() => switchView('tech')} />
  }
  return <App onSwitchToSimple={() => switchView('simple')} />
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <Root />
  </StrictMode>,
)
