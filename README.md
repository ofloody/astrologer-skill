# Astrology Skill for Claude Code

A Claude Code skill that turns Claude into a professional astrologer, capable of generating natal chart readings, synastry (compatibility) analyses, and astrocartography (relocation) guidance.

## What It Does

- **Natal Chart Readings** -- Full birth chart interpretation covering the Big Three (Sun, Moon, Rising), chart shape, element/modality balance, aspects, and whole-chart synthesis
- **Synastry / Compatibility** -- Cross-aspect analysis between two charts, house overlays, composite charts, and relationship dynamics
- **Astrocartography** -- Location-based astrology to help identify places aligned with career, love, creativity, or other life goals
- **General Astrology Q&A** -- Answer questions about planetary aspects, transits, signs, houses, and more

## Installation

```bash
claude skill install /path/to/astrologer-skill/astrologer.skill
```

Or add it directly from this repo.

## Usage

Once installed, the skill activates automatically when you ask Claude about astrology topics -- birth charts, zodiac signs, planetary transits, compatibility, astrocartography, and more.

**Example prompts:**

```
Can you read my birth chart? I was born March 15, 1990 at 2:30pm in San Francisco.

What's the compatibility between someone born July 4, 1988 and March 15, 1990?

Where should I move for career growth? Here's my birth data...

What does Venus square Saturn mean in a natal chart?
```

## Chart Calculator

Includes a Python script (`astrologer/scripts/chart_calculator.py`) that computes accurate planetary positions using the Swiss Ephemeris.

**Dependencies:** `pyswisseph`, `timezonefinder`, `pytz`

If dependencies aren't installed, Claude will offer to interpret chart data you paste from external sites like astro.com.

## Skill Contents

```
astrologer.skill              # Skill definition and configuration
astrologer/
  SKILL.md                    # Skill instructions and workflow
  scripts/
    chart_calculator.py       # Swiss Ephemeris chart calculator
  references/
    natal-charts.md           # Natal reading framework
    planets-signs-houses.md   # Planet, sign, and house meanings
    aspects.md                # Aspect types, orbs, and patterns
    synastry.md               # Compatibility reading framework
    astrocartography.md       # Location-based astrology guide
    calculation-tables.md     # Dignities, decanates, fixed stars
```

## Approach

Readings use modern Western astrology with Placidus houses (configurable) and modern rulerships. The skill emphasizes whole-chart synthesis over isolated placements, treats challenging aspects as growth opportunities rather than negatives, and respects the querent's agency -- no fatalism.
