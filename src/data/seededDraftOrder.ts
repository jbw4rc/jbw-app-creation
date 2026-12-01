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
  "asOf": "2026-12-01T01:18:48.324Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "LAC": 3,
    "CHA": 4,
    "BKN": 5,
    "UTA": 6,
    "NOP": 7,
    "IND": 8,
    "WAS": 9,
    "PHX": 10,
    "CHI": 11,
    "TOR": 12,
    "OKC": 13,
    "GSW": 14,
    "CLE": 15,
    "DEN": 16,
    "ORL": 17,
    "BOS": 18,
    "DET": 20,
    "ATL": 23,
    "POR": 24,
    "MEM": 25,
    "HOU": 27,
    "PHI": 28,
    "LAL": 29,
    "SAS": 30
  }
};
