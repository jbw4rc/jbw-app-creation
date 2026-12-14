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
  "asOf": "2026-12-14T03:24:52.852Z",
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
    "IND": 9,
    "PHX": 10,
    "CLE": 11,
    "CHI": 12,
    "OKC": 13,
    "DEN": 14,
    "TOR": 15,
    "DAL": 16,
    "NYK": 17,
    "ORL": 18,
    "GSW": 19,
    "POR": 20,
    "DET": 21,
    "MEM": 23,
    "MIA": 24,
    "BOS": 25,
    "PHI": 26,
    "MIN": 27,
    "LAL": 28,
    "HOU": 29,
    "SAS": 30
  }
};
