import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Sidebar } from "./components/Sidebar";
import { StatusPage } from "./pages/StatusPage";
import { LiveWinProbabilityPage } from "./pages/LiveWinProbabilityPage";
import { TodaysMatchesPage } from "./pages/TodaysMatchesPage";
import { MatchHubPage } from "./pages/MatchHubPage";
import { ValueBetsPage } from "./pages/ValueBetsPage";
import { PlayerPropsPage } from "./pages/PlayerPropsPage";
import { TeamDeepDivePage } from "./pages/TeamDeepDivePage";
import { FixturesTablePage } from "./pages/FixturesTablePage";
import { ModelHealthPage } from "./pages/ModelHealthPage";
import { MatchupExplorerPage } from "./pages/MatchupExplorerPage";
import { AdvancedAnalyticsPage } from "./pages/AdvancedAnalyticsPage";
import { LeaderboardsPage } from "./pages/LeaderboardsPage";
import { FantasyLabPage } from "./pages/FantasyLabPage";
import { StatisticsPage } from "./pages/StatisticsPage";
import { RivalryAnalyzerPage } from "./pages/RivalryAnalyzerPage";
import { ModelPerformancePage } from "./pages/ModelPerformancePage";
import { NotFoundPage } from "./pages/NotFoundPage";

/* Route paths mirror the st.Page url_path values from the old predictions.py,
 * with Today's Matches (the default page) also served at "/". */
export default function App() {
  return (
    <BrowserRouter>
      <div className="wo-app">
        <Sidebar />
        <main className="wo-main">
          <div className="wo-block">
            <Routes>
              <Route path="/" element={<TodaysMatchesPage />} />
              <Route path="/status" element={<StatusPage />} />
              <Route path="/live-win-probability" element={<LiveWinProbabilityPage />} />
              <Route path="/todays-matches" element={<TodaysMatchesPage />} />
              <Route path="/match-hub" element={<MatchHubPage />} />
              <Route path="/value-bets" element={<ValueBetsPage />} />
              <Route path="/player-props" element={<PlayerPropsPage />} />
              <Route path="/team-deep-dive" element={<TeamDeepDivePage />} />
              <Route path="/fixtures-table" element={<FixturesTablePage />} />
              <Route path="/model-health" element={<ModelHealthPage />} />
              <Route path="/matchup-explorer" element={<MatchupExplorerPage />} />
              <Route path="/advanced-intelligence" element={<AdvancedAnalyticsPage />} />
              <Route path="/leaderboards" element={<LeaderboardsPage />} />
              <Route path="/fantasy-lab" element={<FantasyLabPage />} />
              <Route path="/statistics" element={<StatisticsPage />} />
              <Route path="/rivalry-analyzer" element={<RivalryAnalyzerPage />} />
              <Route path="/performance" element={<ModelPerformancePage />} />
              <Route path="/index.html" element={<Navigate to="/" replace />} />
              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </div>
        </main>
      </div>
    </BrowserRouter>
  );
}
