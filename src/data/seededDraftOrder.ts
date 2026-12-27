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
  "asOf": "2026-12-27T17:50:48.574Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "LAC": 3,
    "NOP": 4,
    "WAS": 5,
    "UTA": 6,
    "TOR": 7,
    "CHA": 9,
    "PHX": 10,
    "CHI": 11,
    "IND": 12,
    "GSW": 13,
    "OKC": 14,
    "CLE": 15,
    "POR": 16,
    "NYK": 17,
    "ORL": 18,
    "DET": 19,
    "DEN": 20,
    "ATL": 21,
    "DAL": 22,
    "MIA": 23,
    "MIN": 25,
    "MEM": 26,
    "HOU": 27,
    "LAL": 28,
    "SAS": 30
  }
};
