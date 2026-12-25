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
  "asOf": "2026-12-25T18:25:44.814Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "LAC": 3,
    "NOP": 4,
    "WAS": 5,
    "UTA": 6,
    "BKN": 7,
    "CHA": 8,
    "TOR": 9,
    "PHX": 10,
    "CHI": 11,
    "GSW": 13,
    "OKC": 14,
    "CLE": 15,
    "POR": 16,
    "NYK": 17,
    "ORL": 18,
    "DET": 19,
    "DEN": 20,
    "ATL": 21,
    "PHI": 23,
    "MEM": 24,
    "MIA": 25,
    "MIN": 26,
    "HOU": 27,
    "LAL": 29,
    "SAS": 30
  }
};
