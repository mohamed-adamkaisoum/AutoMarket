import { NavLink, Outlet } from "react-router-dom";
import { BarChart3, Car, Gauge, Search } from "lucide-react";

const nav = [
  { to: "/", label: "Accueil", icon: Car, end: true },
  { to: "/recherche", label: "Recherche", icon: Search },
  { to: "/analyse", label: "Estimation", icon: Gauge },
  { to: "/marche", label: "Marché", icon: BarChart3 },
];

export function Layout() {
  return (
    <div className="app">
      <header className="header">
        <div className="header-inner">
          <NavLink to="/" className="logo">
            <svg width="43" height="36" viewBox="0 0 48 36" aria-hidden="true"><path fill="#dc4924" d="M0 32 18 4h10L10 32zm15 0L31 7l17 25H37l-6-10-6 10z"/></svg>
            <strong>AutoMarket</strong>
          </NavLink>
          <nav className="header-nav">
            {nav.map(({ to, label, icon: Icon, end }) => (
              <NavLink key={to} to={to} end={end} className={({ isActive }) => (isActive ? "active" : "")}>
                <Icon size={17} />
                {label}
              </NavLink>
            ))}
          </nav><span className="country"><i/> Maroc · MAD</span>
        </div>
      </header>
      <main className="main">
        <Outlet />
      </main>
      <footer className="footer">
        <p>Avito Maroc · Annonces vérifiées sous 48 h · Prix affichés, disponibilité à vérifier</p>
      </footer>
    </div>
  );
}
