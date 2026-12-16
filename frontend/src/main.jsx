import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import Admin from "./Admin.jsx";
import "./App.css";

// /admin opens the document admin page; everything else is the chat.
const isAdmin = window.location.pathname.replace(/\/+$/, "") === "/admin";
createRoot(document.getElementById("root")).render(isAdmin ? <Admin /> : <App />);
