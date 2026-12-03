/* Static rosters and venue constants mirrored from utils/data.py — used by
 * Team Deep Dive and Statistics selects, exactly as the Streamlit app did. */

export const IPL_TEAMS_2026: string[] = [
  "Mumbai Indians",
  "Chennai Super Kings",
  "Royal Challengers Bengaluru",
  "Kolkata Knight Riders",
  "Delhi Capitals",
  "Punjab Kings",
  "Rajasthan Royals",
  "Sunrisers Hyderabad",
  "Gujarat Titans",
  "Lucknow Super Giants",
];

export interface VenueInfo {
  city: string;
  lat: number;
  lon: number;
  avg_first_innings: number;
  chase_win_rate: number;
}

export const IPL_VENUES: Record<string, VenueInfo> = {
  "Wankhede Stadium": { city: "Mumbai", lat: 18.9388, lon: 72.8258, avg_first_innings: 172, chase_win_rate: 0.44 },
  "MA Chidambaram Stadium": { city: "Chennai", lat: 13.0629, lon: 80.2792, avg_first_innings: 162, chase_win_rate: 0.4 },
  "M. Chinnaswamy Stadium": { city: "Bengaluru", lat: 12.9791, lon: 77.5496, avg_first_innings: 176, chase_win_rate: 0.48 },
  "Eden Gardens": { city: "Kolkata", lat: 22.5647, lon: 88.3433, avg_first_innings: 168, chase_win_rate: 0.43 },
  "Arun Jaitley Stadium": { city: "Delhi", lat: 28.6364, lon: 77.2173, avg_first_innings: 170, chase_win_rate: 0.46 },
  "Narendra Modi Stadium": { city: "Ahmedabad", lat: 23.0908, lon: 72.0846, avg_first_innings: 174, chase_win_rate: 0.47 },
  "Rajiv Gandhi Intl Cricket Stadium": { city: "Hyderabad", lat: 17.4042, lon: 78.5428, avg_first_innings: 167, chase_win_rate: 0.45 },
  "Sawai Mansingh Stadium": { city: "Jaipur", lat: 26.8949, lon: 75.8009, avg_first_innings: 165, chase_win_rate: 0.42 },
  "BRSABV Ekana Cricket Stadium": { city: "Lucknow", lat: 26.8467, lon: 80.9462, avg_first_innings: 163, chase_win_rate: 0.41 },
  "Himachal Pradesh Cricket Association Stadium": { city: "Dharamsala", lat: 32.2198, lon: 76.3234, avg_first_innings: 158, chase_win_rate: 0.39 },
};

export const TEAM_PLAYERS: Record<string, { batters: string[]; bowlers: string[] }> = {
  "Mumbai Indians": {
    batters: ["RG Sharma", "SA Yadav", "Tilak Varma", "HH Pandya", "RD Rickelton", "Naman Dhir"],
    bowlers: ["JJ Bumrah", "HH Pandya", "TA Boult", "DL Chahar", "MJ Santner"],
  },
  "Chennai Super Kings": {
    batters: ["RD Gaikwad", "S Dube", "RA Jadeja", "R Ravindra", "MS Dhoni", "A Mhatre"],
    bowlers: ["RA Jadeja", "M Pathirana", "TU Deshpande", "Noor Ahmad", "KK Ahmed"],
  },
  "Royal Challengers Bengaluru": {
    batters: ["V Kohli", "RM Patidar", "PD Salt", "F du Plessis", "D Padikkal", "JM Sharma"],
    bowlers: ["Yash Dayal", "B Kumar", "JR Hazlewood", "Suyash Sharma", "KH Pandya"],
  },
  "Kolkata Knight Riders": {
    batters: ["SP Narine", "A Raghuvanshi", "RK Singh", "AM Rahane", "VR Iyer", "AD Russell"],
    bowlers: ["SP Narine", "CV Varun", "VG Arora", "Harshit Rana", "AD Russell"],
  },
  "Delhi Capitals": {
    batters: ["KL Rahul", "RR Pant", "T Stubbs", "AR Patel", "Abishek Porel", "Sameer Rizvi"],
    bowlers: ["Kuldeep Yadav", "AR Patel", "Mukesh Kumar", "KK Ahmed", "V Nigam"],
  },
  "Punjab Kings": {
    batters: ["SS Iyer", "P Simran Singh", "Shashank Singh", "Priyansh Arya", "SM Curran", "N Wadhera"],
    bowlers: ["Arshdeep Singh", "M Jansen", "HV Patel", "YS Chahal", "SM Curran"],
  },
  "Rajasthan Royals": {
    batters: ["YBK Jaiswal", "SV Samson", "R Parag", "SO Hetmyer", "Dhruv Jurel", "V Suryavanshi"],
    bowlers: ["Sandeep Sharma", "JC Archer", "YS Chahal", "Avesh Khan", "R Ashwin"],
  },
  "Sunrisers Hyderabad": {
    batters: ["TM Head", "Abhishek Sharma", "H Klaasen", "Nithish Kumar Reddy", "Ishan Kishan", "Aniket Verma"],
    bowlers: ["PJ Cummins", "B Kumar", "HV Patel", "JD Unadkat", "E Malinga"],
  },
  "Gujarat Titans": {
    batters: ["Shubman Gill", "B Sai Sudharsan", "JC Buttler", "Washington Sundar", "R Tewatia", "M Shahrukh Khan"],
    bowlers: ["Rashid Khan", "Mohammed Siraj", "M Prasidh Krishna", "R Sai Kishore", "K Rabada"],
  },
  "Lucknow Super Giants": {
    batters: ["N Pooran", "AK Markram", "MR Marsh", "A Badoni", "RR Pant", "KL Rahul"],
    bowlers: ["Ravi Bishnoi", "Avesh Khan", "Mohsin Khan", "DS Rathi", "Prince Yadav"],
  },
};

/** utils.data.get_team_form shape (production: cache rows or empty). */
export interface FormEntry {
  match: number;
  opponent: string;
  result: string;
  score: number;
  opp_score: number;
  powerplay_runs: number;
  death_economy: number;
  date: string;
}
