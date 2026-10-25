import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// Bundled font files (no runtime CDN requests): Jost, the open Futura revival, for everything.
// Display titles use Futura itself where the system has it. See styles.css --font-display.
import '@fontsource-variable/jost'
import './styles.css'
import App from './App.tsx'
import { Toasts } from './components/Toasts'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
    <Toasts />
  </StrictMode>,
)
