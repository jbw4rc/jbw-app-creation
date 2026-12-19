// AUTO-GENERATED projected draft order from Tankathon.
// Regenerate: node scripts/build-draftorder.mjs
//
// order: origin-team abbreviation -> projected first-round board slot (1-30)
// for the upcoming draft. Tankathon orders by projected standings and updates
// live during the season. When fewer than 25 teams parse, order is left empty
// and the draft-value engine falls back to a DARKO team-strength ranking.

export interface DraftOrderSeed {
  season: string;
  asOf: string;
  source: string;
  order: Record<string, number>;
}

export const SEEDED_DRAFT_ORDER: DraftOrderSeed = {
  "season": "2027",
  "asOf": "2026-12-19T16:38:26.691Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "LAC": 3,
    "NOP": 4,
    "BKN": 5,
    "UTA": 6,
    "CHA": 7,
    "WAS": 8,
    "CLE": 9,
    "PHX": 10,
    "IND": 11,
    "GSW": 13,
    "CHI": 15,
    "DEN": 16,
    "NYK": 17,
    "ORL": 18,
    "DAL": 19,
    "POR": 20,
    "ATL": 22,
    "MEM": 23,
    "MIA": 24,
    "PHI": 25,
    "MIN": 26,
    "BOS": 27,
    "HOU": 28,
    "LAL": 29,
    "SAS": 30
  }
};
