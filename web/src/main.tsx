import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import App from './App'
import './brand/brand.css'
import { httpSazi } from './sazi'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App sazi={httpSazi()} />
  </StrictMode>,
)
