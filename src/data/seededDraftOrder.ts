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
  "asOf": "2026-12-10T02:32:22.172Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "LAC": 3,
    "CHA": 4,
    "NOP": 5,
    "UTA": 6,
    "BKN": 7,
    "WAS": 8,
    "CHI": 9,
    "PHX": 10,
    "IND": 11,
    "TOR": 12,
    "OKC": 13,
    "GSW": 14,
    "CLE": 15,
    "DAL": 16,
    "NYK": 17,
    "ORL": 18,
    "DEN": 19,
    "ATL": 20,
    "DET": 21,
    "MEM": 23,
    "POR": 24,
    "BOS": 25,
    "PHI": 26,
    "LAL": 28,
    "SAS": 30
  }
};
