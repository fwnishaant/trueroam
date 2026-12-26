import { BrowserRouter, HashRouter, NavLink, Route, Routes } from "react-router-dom";
import { DEMO } from "./api";
import { Ask } from "./screens/Ask";
import { Guides } from "./screens/Guides";
import { Recorded } from "./screens/Recorded";
import { Results } from "./screens/Results";

// A static host knows only one page, so the demo keeps the address of a screen after a "#".
const Router = DEMO ? HashRouter : BrowserRouter;

export function App() {
  return (
    <Router>
      <nav className="no-print">
        <strong>TrueRoam</strong>
        <NavLink to="/">{DEMO ? "Answers" : "Ask"}</NavLink> <NavLink to="/guides">Guides</NavLink> <NavLink to="/results">Results</NavLink>
      </nav>
      {DEMO && <p className="demo">Recorded demo. These are real answers and guides, saved earlier. Nothing on this site runs live.</p>}
      <Routes>
        <Route path="/" element={DEMO ? <Recorded /> : <Ask />} />
        {DEMO && <Route path="/answers/:n" element={<Recorded />} />}
        <Route path="/guides" element={<Guides />} />
        <Route path="/guides/:title" element={<Guides />} />
        <Route path="/results" element={<Results />} />
        {DEMO && <Route path="*" element={<Recorded />} />}
      </Routes>
    </Router>
  );
}
