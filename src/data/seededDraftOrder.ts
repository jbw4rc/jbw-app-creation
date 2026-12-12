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
  "asOf": "2026-12-12T05:19:41.520Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "LAC": 3,
    "CHA": 4,
    "NOP": 5,
    "BKN": 7,
    "IND": 8,
    "PHX": 10,
    "CHI": 11,
    "CLE": 12,
    "OKC": 13,
    "DEN": 14,
    "TOR": 15,
    "GSW": 16,
    "ORL": 17,
    "NYK": 18,
    "DAL": 19,
    "ATL": 20,
    "POR": 21,
    "MEM": 22,
    "DET": 23,
    "BOS": 25,
    "PHI": 26,
    "LAL": 28,
    "HOU": 29,
    "SAS": 30
  }
};
