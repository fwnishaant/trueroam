import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { startTheme } from "./parts/Theme";
import "@fontsource-variable/overpass";
import "./style.css";

startTheme();
createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
