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
  "asOf": "2026-12-17T17:43:49.898Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "LAC": 3,
    "NOP": 4,
    "CHA": 5,
    "UTA": 6,
    "WAS": 7,
    "BKN": 8,
    "TOR": 9,
    "PHX": 10,
    "CLE": 11,
    "IND": 12,
    "GSW": 13,
    "CHI": 15,
    "POR": 16,
    "ORL": 17,
    "NYK": 18,
    "DET": 19,
    "DEN": 20,
    "ATL": 21,
    "MIA": 23,
    "PHI": 24,
    "MEM": 25,
    "BOS": 26,
    "MIN": 27,
    "HOU": 28,
    "LAL": 29,
    "SAS": 30
  }
};
