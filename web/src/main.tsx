import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { Ask } from "./screens/Ask";
import { Guides } from "./screens/Guides";
import { Results } from "./screens/Results";
import "./style.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <nav className="no-print">
        <NavLink to="/">Ask</NavLink> <NavLink to="/guides">Guides</NavLink> <NavLink to="/results">Results</NavLink>
      </nav>
      <Routes>
        <Route path="/" element={<Ask />} />
        <Route path="/guides" element={<Guides />} />
        <Route path="/guides/:title" element={<Guides />} />
        <Route path="/results" element={<Results />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
