import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
// Guard global : y-limiti l'année f kol <input type="date" /> l 4 chiffres khw
document.addEventListener(
  "input",
  (e) => {
    if (e.target && e.target.type === "date" && e.target.value) {
      const parts = e.target.value.split("-");
      if (parts[0].length > 4) {
        parts[0] = parts[0].slice(0, 4);
        e.target.value = parts.join("-");
      }
    }
  },
  true
);
