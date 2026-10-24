import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// Bundled font files (no runtime CDN requests); the faces follow hedron3.com's homepage.
// See styles.css --font-display, --font-ui and --font-body.
import '@fontsource/barlow-condensed/600.css'
import '@fontsource/barlow-condensed/700.css'
import '@fontsource/barlow-condensed/800.css'
import '@fontsource-variable/jost'
import '@fontsource-variable/manrope'
import './styles.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
