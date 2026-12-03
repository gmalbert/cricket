import { NavLink } from "react-router-dom";

interface NavItem {
  to: string;
  title: string;
  icon?: string;
}

interface NavSection {
  label: string;
  items: NavItem[];
}

/* Exact navigation structure from the old predictions.py st.navigation dict. */
export const NAV_SECTIONS: NavSection[] = [
  {
    label: "",
    items: [{ to: "/status", title: "Status", icon: "🏠" }],
  },
  {
    label: "Live",
    items: [
      { to: "/live-win-probability", title: "Live Win Probability" },
      { to: "/todays-matches", title: "Today's Matches", icon: "📅" },
      { to: "/match-hub", title: "Match Hub", icon: "🧭" },
    ],
  },
  {
    label: "Markets",
    items: [
      { to: "/value-bets", title: "Value Bets", icon: "💰" },
      { to: "/player-props", title: "Player Props", icon: "🎯" },
    ],
  },
  {
    label: "Teams & Tournament",
    items: [
      { to: "/team-deep-dive", title: "Team Deep Dive", icon: "📊" },
      { to: "/fixtures-table", title: "Fixtures & Table", icon: "📅" },
    ],
  },
  {
    label: "Research",
    items: [
      { to: "/model-health", title: "Health & Coverage" },
      { to: "/matchup-explorer", title: "Matchup Explorer" },
      { to: "/advanced-intelligence", title: "Advanced Intelligence" },
      { to: "/leaderboards", title: "Leaderboards" },
      { to: "/fantasy-lab", title: "Fantasy Lab" },
      { to: "/statistics", title: "Statistics", icon: "📋" },
      { to: "/rivalry-analyzer", title: "Rivalry Analyzer", icon: "⚔️" },
    ],
  },
  {
    label: "Model",
    items: [
      { to: "/performance", title: "Performance", icon: "📈" },
    ],
  },
];

export function Sidebar() {
  return (
    <aside className="wo-sidebar">
      <div className="wo-sidebar-brand">
        <img src="/logo.png" alt="Wicket Oracle" />
        <span className="wo-brand-name">Wicket Oracle</span>
        <span className="wo-brand-caption">Cricket betting analytics</span>
      </div>
      {NAV_SECTIONS.map((section, index) => (
        <nav key={section.label || `section-${index}`}>
          {section.label ? <div className="wo-nav-section">{section.label}</div> : null}
          {section.items.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/status" || item.to === "/todays-matches"}
              className={({ isActive }) => `wo-nav-link${isActive ? " active" : ""}`}
            >
              {item.icon ? <span aria-hidden>{item.icon}</span> : null}
              <span>{item.title}</span>
            </NavLink>
          ))}
        </nav>
      ))}
    </aside>
  );
}
