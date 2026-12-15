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
  "asOf": "2026-12-15T09:38:09.479Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "LAC": 3,
    "CHA": 4,
    "NOP": 5,
    "UTA": 6,
    "WAS": 7,
    "BKN": 8,
    "IND": 9,
    "PHX": 10,
    "CLE": 11,
    "OKC": 13,
    "GSW": 14,
    "TOR": 15,
    "DEN": 16,
    "NYK": 17,
    "ORL": 18,
    "DAL": 19,
    "POR": 20,
    "PHI": 23,
    "MIA": 25,
    "BOS": 26,
    "HOU": 27,
    "MIN": 28,
    "LAL": 29,
    "SAS": 30
  }
};
