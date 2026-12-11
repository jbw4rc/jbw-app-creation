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
  "asOf": "2026-12-11T05:26:33.539Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "CHA": 3,
    "NOP": 5,
    "UTA": 6,
    "BKN": 7,
    "IND": 8,
    "PHX": 10,
    "CHI": 11,
    "CLE": 12,
    "OKC": 13,
    "GSW": 14,
    "TOR": 15,
    "DAL": 16,
    "ORL": 17,
    "NYK": 18,
    "DEN": 19,
    "ATL": 20,
    "POR": 21,
    "MEM": 22,
    "DET": 23,
    "BOS": 25,
    "PHI": 26,
    "MIN": 27,
    "LAL": 28,
    "SAS": 30
  }
};
