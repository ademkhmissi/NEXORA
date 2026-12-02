import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
// Guard global : y-forci max 4 chiffres 3al année f kol <input type="date"> w <input type="datetime-local">
const enforceFourDigitYear = (root = document) => {
  root.querySelectorAll('input[type="date"], input[type="datetime-local"]').forEach((input) => {
    const isDateTime = input.type === "datetime-local";
    if (!input.getAttribute("min")) {
      input.setAttribute("min", isDateTime ? "1900-01-01T00:00" : "1900-01-01");
    }
    if (!input.getAttribute("max")) {
      input.setAttribute("max", isDateTime ? "9999-12-31T23:59" : "9999-12-31");
    }
  });
};

// Y-tabba9 3la ay formulaire jdid y-affichih React
const observer = new MutationObserver(() => enforceFourDigitYear());
observer.observe(document.documentElement, { childList: true, subtree: true });
enforceFourDigitYear();

// Sécurité zéyda wa9t el saisie walla copier-coller
document.addEventListener(
  "input",
  (e) => {
    if ((e.target?.type === "date" || e.target?.type === "datetime-local") && e.target.value) {
      const [datePart, timePart] = e.target.value.split("T");
      const parts = datePart.split("-");
      if (parts[0].length > 4) {
        parts[0] = parts[0].slice(0, 4);
        e.target.value = timePart ? `${parts.join("-")}T${timePart}` : parts.join("-");
      }
    }
  },
  true
);
