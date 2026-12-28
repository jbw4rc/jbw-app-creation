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
  "asOf": "2026-12-28T22:03:27.932Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "LAC": 3,
    "NOP": 4,
    "WAS": 5,
    "UTA": 6,
    "BKN": 7,
    "TOR": 8,
    "CHA": 9,
    "PHX": 10,
    "CHI": 11,
    "IND": 12,
    "GSW": 13,
    "POR": 14,
    "CLE": 15,
    "OKC": 16,
    "NYK": 17,
    "ORL": 18,
    "ATL": 19,
    "DET": 20,
    "DEN": 21,
    "MIA": 22,
    "DAL": 23,
    "MIN": 24,
    "MEM": 25,
    "PHI": 26,
    "HOU": 27,
    "BOS": 28,
    "LAL": 29,
    "SAS": 30
  }
};
