/* Port of pages_app/statistics.py — venue profiles, batter/bowler profiles,
 * and umpire tendencies. Profiles and venue research columns come from the
 * nightly export (computed by the same Python code the Streamlit app used). */

import { useMemo, useState } from "react";
import { Plot } from "../components/Plot";
import {
  Caption,
  Columns,
  DataTable,
  Divider,
  Markdown,
  Metric,
  Select,
  Subheader,
  Tabs,
  Title,
} from "../components/ui";
import { useData } from "../data/siteData";
import { IPL_VENUES, TEAM_PLAYERS } from "../data/staticData";
import type {
  BatterProfile,
  BowlerProfile,
  UmpireRow,
  VenueProfileRow,
} from "../data/pageTypes";

const TAB_LABELS = ["Venue Profiles", "Batter Profiles", "Bowler Profiles", "Umpire Tendencies"];
const transparent = { plot_bgcolor: "rgba(0,0,0,0)", paper_bgcolor: "rgba(0,0,0,0)" };

export function StatisticsPage() {
  const profiles = useData<{ batters: Record<string, BatterProfile>; bowlers: Record<string, BowlerProfile> }>(
    "player_profiles",
  );
  const venueProfiles = useData<{ venues: VenueProfileRow[]; scores: Record<string, number[]> }>(
    "venue_profiles",
  );
  const umpires = useData<UmpireRow[]>("umpire_tendencies");

  const [activeTab, setActiveTab] = useState(0);
  const [venue, setVenue] = useState("");
  const [batterLabel, setBatterLabel] = useState("");
  const [bowlerLabel, setBowlerLabel] = useState("");

  const venueNames = Object.keys(IPL_VENUES);
  const activeVenue = venue || venueNames[0] || "";
  const venueInfo = IPL_VENUES[activeVenue];
  const venueScores = venueProfiles.envelope?.data?.scores?.[activeVenue] ?? [];

  const allBatters = useMemo(() => {
    const list: { label: string; name: string }[] = [];
    for (const [team, roster] of Object.entries(TEAM_PLAYERS)) {
      for (const name of roster.batters) {
        list.push({ label: `${name} (${team})`, name });
      }
    }
    return list;
  }, []);
  const activeBatterLabel = batterLabel || allBatters[0]?.label || "";
  const activeBatterName = activeBatterLabel.split(" (")[0];
  const batterProfile = profiles.envelope?.data?.batters?.[activeBatterName];

  const allBowlers = useMemo(() => {
    const list: { label: string; name: string }[] = [];
    for (const [team, roster] of Object.entries(TEAM_PLAYERS)) {
      for (const name of roster.bowlers) {
        list.push({ label: `${name} (${team})`, name });
      }
    }
    return list;
  }, []);
  const activeBowlerLabel = bowlerLabel || allBowlers[0]?.label || "";
  const activeBowlerName = activeBowlerLabel.split(" (")[0];
  const bowlerProfile = profiles.envelope?.data?.bowlers?.[activeBowlerName];

  const recentScores = batterProfile?.recent_scores ?? [];

  return (
    <div>
      <Title>📋 Statistics</Title>
      <Tabs labels={TAB_LABELS} active={activeTab} onChange={setActiveTab} />

      {activeTab === 0 ? (
        <>
          <Subheader>IPL Venue Profiles</Subheader>
          <DataTable
            rows={(venueProfiles.envelope?.data?.venues ?? []) as unknown as Record<string, unknown>[]}
            columns={[
              { key: "Venue" },
              { key: "City" },
              { key: "Avg 1st Innings", num: true },
              { key: "Chase Win%" },
              { key: "Dew Impact%" },
              { key: "Avg 200+ Scores", num: true },
              { key: "Pitch" },
            ]}
          />
          <Divider />
          <Select label="Venue Detail" options={venueNames} value={activeVenue} onChange={setVenue} />
          <Columns count={3}>
            <Metric label="Avg First Innings Score" value={venueInfo?.avg_first_innings ?? "N/A"} />
            <Metric
              label="Chase Win Rate"
              value={`${Math.trunc((venueInfo?.chase_win_rate ?? 0) * 100)}%`}
            />
            <Metric label="City" value={venueInfo?.city ?? "N/A"} />
          </Columns>
          <Markdown text="**Score Distribution (Last 50 matches)**" />
          {venueScores.length > 0 ? (
            <Plot
              data={[
                {
                  type: "histogram",
                  x: venueScores,
                  nbinsx: 20,
                  marker: { color: "#3498db" },
                },
              ]}
              layout={{
                ...transparent,
                xaxis: { title: "First Innings Score" },
                yaxis: { title: "Frequency" },
                height: 280,
              }}
            />
          ) : null}
        </>
      ) : null}

      {activeTab === 1 ? (
        <>
          <Subheader>Batter Profiles</Subheader>
          <Select
            label="Select Batter"
            options={allBatters.map((item) => item.label)}
            value={activeBatterLabel}
            onChange={setBatterLabel}
          />
          {batterProfile ? (
            <>
              <Columns count={4}>
                <Metric label="Career T20 Avg" value={batterProfile.career_avg ?? "N/A"} />
                <Metric label="Career Strike Rate" value={batterProfile.career_sr ?? "N/A"} />
                <Metric label="Recent Form Avg (last 10)" value={batterProfile.recent_avg ?? "N/A"} />
                <Metric
                  label="Boundaries/Innings"
                  value={batterProfile.boundaries_per_innings ?? "N/A"}
                />
              </Columns>
              <Markdown text="**Recent 10 Innings Scores**" />
              {recentScores.length > 0 ? (
                <Plot
                  data={[
                    {
                      type: "bar",
                      x: recentScores.map((_, index) => `Inn ${index + 1}`),
                      y: recentScores,
                      marker: {
                        color: recentScores.map((score) => (score >= 30 ? "#2ecc71" : "#e74c3c")),
                      },
                      text: recentScores,
                      textposition: "auto",
                    },
                  ]}
                  layout={{ ...transparent, height: 280 }}
                />
              ) : null}
              <Columns count={3}>
                <Metric label="vs Pace Avg" value={batterProfile.vs_pace_avg ?? "N/A"} />
                <Metric label="vs Spin Avg" value={batterProfile.vs_spin_avg ?? "N/A"} />
                <Metric label="Powerplay Avg" value={batterProfile.powerplay_avg ?? "N/A"} />
              </Columns>
            </>
          ) : null}
        </>
      ) : null}

      {activeTab === 2 ? (
        <>
          <Subheader>Bowler Profiles</Subheader>
          <Select
            label="Select Bowler"
            options={allBowlers.map((item) => item.label)}
            value={activeBowlerLabel}
            onChange={setBowlerLabel}
          />
          {bowlerProfile ? (
            <>
              <Columns count={3}>
                <Metric label="Career Economy" value={bowlerProfile.career_economy ?? "N/A"} />
                <Metric label="Wickets/Match" value={bowlerProfile.wickets_per_match ?? "N/A"} />
                <Metric label="Recent Economy" value={bowlerProfile.recent_economy ?? "N/A"} />
              </Columns>
              <Markdown text="**Wickets in Last 5 Matches**" />
              {(bowlerProfile.wickets_last5 ?? []).length > 0 ? (
                <Plot
                  data={[
                    {
                      type: "bar",
                      x: (bowlerProfile.wickets_last5 ?? []).map((_, index) => `Match ${index + 1}`),
                      y: bowlerProfile.wickets_last5 ?? [],
                      marker: {
                        color: (bowlerProfile.wickets_last5 ?? []).map((wickets) =>
                          wickets >= 2 ? "#2ecc71" : "#3498db",
                        ),
                      },
                      text: bowlerProfile.wickets_last5 ?? [],
                      textposition: "auto",
                    },
                  ]}
                  layout={{ ...transparent, height: 250 }}
                />
              ) : null}
              <Plot
                data={[
                  {
                    type: "bar",
                    x: ["Powerplay (1-6)", "Middle (7-15)", "Death (16-20)"],
                    y: [
                      bowlerProfile.powerplay_economy ?? 0,
                      bowlerProfile.career_economy ?? 0,
                      bowlerProfile.death_economy ?? 0,
                    ],
                    marker: { color: ["#3498db", "#2ecc71", "#e74c3c"] },
                    text: [
                      (bowlerProfile.powerplay_economy ?? 0).toFixed(2),
                      (bowlerProfile.career_economy ?? 0).toFixed(2),
                      (bowlerProfile.death_economy ?? 0).toFixed(2),
                    ],
                    textposition: "auto",
                  },
                ]}
                layout={{ ...transparent, yaxis: { title: "Economy Rate" }, height: 260 }}
              />
              <Columns count={2}>
                <Metric label="vs LHB Economy" value={bowlerProfile.vs_lhb_economy ?? "N/A"} />
                <Metric label="vs RHB Economy" value={bowlerProfile.vs_rhb_economy ?? "N/A"} />
              </Columns>
            </>
          ) : null}
        </>
      ) : null}

      {activeTab === 3 ? (
        <>
          <Subheader>Umpire Tendencies</Subheader>
          <Caption>Wide calling rates and LBW decisions by umpire</Caption>
          <DataTable
            rows={(umpires.envelope?.data ?? []) as unknown as Record<string, unknown>[]}
            columns={[
              { key: "Umpire" },
              { key: "Avg Wides/Match", num: true },
              { key: "LBW Rate/Match", num: true },
              { key: "No-Balls/Match", num: true },
              { key: "Run Rate Tendency" },
              { key: "Matches (IPL 2026)", num: true },
            ]}
          />
        </>
      ) : null}
    </div>
  );
}
