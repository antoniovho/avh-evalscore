import { Link, Outlet } from "@tanstack/react-router";
import {
  Activity,
  ArrowUpRight,
  FileText,
  FlaskConical,
  GitCompareArrows,
  LayoutDashboard,
  Menu,
  Moon,
  Sun,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";

function initialTheme() {
  try {
    const saved = localStorage.getItem("evalscore-theme");
    if (saved === "dark" || saved === "light") return saved;
  } catch {
    /* Storage may be disabled. */
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function Shell() {
  const [theme, setTheme] = useState(initialTheme);
  const [menuOpen, setMenuOpen] = useState(false);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("evalscore-theme", theme);
    } catch {
      /* Theme still works without storage. */
    }
  }, [theme]);
  return (
    <div className="app-shell">
      <a className="skip-link" href="#content">
        Skip to content
      </a>
      <aside className={`sidebar ${menuOpen ? "is-open" : ""}`}>
        <Link to="/" className="brand" onClick={() => setMenuOpen(false)}>
          <span className="brand-icon">
            <Activity size={21} />
          </span>
          evalscore<span className="brand-dot">.</span>
        </Link>
        <span className="nav-caption">WORKSPACE</span>
        <nav aria-label="Main navigation">
          <Link to="/traces" onClick={() => setMenuOpen(false)}>
            <Activity size={18} />
            Imported traces
          </Link>
          <Link to="/" activeOptions={{ exact: true }} onClick={() => setMenuOpen(false)}>
            <LayoutDashboard size={18} />
            Overview
          </Link>
          <Link to="/evaluations" onClick={() => setMenuOpen(false)}>
            <FlaskConical size={18} />
            Evaluations
          </Link>
          <Link to="/metrics" onClick={() => setMenuOpen(false)}>
            <Activity size={18} />
            Metric catalog
          </Link>
          <Link to="/experiments" onClick={() => setMenuOpen(false)}>
            <GitCompareArrows size={18} />
            Experiments
          </Link>
          <Link to="/prompts" onClick={() => setMenuOpen(false)}>
            <FileText size={18} />
            Prompts
          </Link>
          <Link to="/prompt-optimizations" onClick={() => setMenuOpen(false)}>
            <FileText size={18} />
            Optimizations
          </Link>
        </nav>
        <div className="sidebar-note">
          <span className="small-dot" />
          Built for reproducibility
          <p>
            From a prompt to evidence.
            <br />
            Make every evaluation count.
          </p>
        </div>
        <div className="sidebar-footer">
          <span className="avatar">AV</span>
          <div>
            Evaluation workspace<small>API contract 0.9.0</small>
          </div>
          <ArrowUpRight size={16} />
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <div>
            <button
              type="button"
              className="icon-button mobile-menu"
              aria-label={menuOpen ? "Close navigation" : "Open navigation"}
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen(!menuOpen)}
            >
              {menuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            <span className="breadcrumb">
              Workspace <span>/</span> <strong>Evalscore</strong>
            </span>
          </div>
          <button
            type="button"
            className="icon-button"
            aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
            onClick={() => setTheme(theme === "light" ? "dark" : "light")}
          >
            {theme === "light" ? <Moon size={18} /> : <Sun size={18} />}
          </button>
        </header>
        <main id="content" tabIndex={-1}>
          <Outlet />
        </main>
        <footer className="page-footer">
          EVALSCORE <span>Measure thoughtfully. Improve with evidence.</span>
        </footer>
      </div>
    </div>
  );
}
