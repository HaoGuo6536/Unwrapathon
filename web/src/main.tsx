import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// Bundled font files (no runtime CDN requests): geometric sans throughout, Unbounded for the
// futuristic display titles and Jost for everything else. See styles.css --font-display/--font-ui.
import '@fontsource-variable/unbounded'
import '@fontsource-variable/jost'
import './styles.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
