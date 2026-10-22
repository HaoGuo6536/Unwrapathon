import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// Bundled font files (no runtime CDN requests); see styles.css --font-sans.
import '@fontsource-variable/inter'
import './styles.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
