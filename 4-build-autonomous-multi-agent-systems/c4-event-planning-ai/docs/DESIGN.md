# Design: Planpulse

Planpulse is a planning tool for live events: budget, run-of-show, preparation timeline, and risks. The plan reads like a call sheet a stage manager would tape to a wall: dense, ruled, and easy to scan. The brand comes from `planpulse/BRAND.md`, and the brand rules override the design defaults below.

Tagline: *A live pulse on the plan.*

## Logo

Source files are copied from the brand folder into `web/public/brand/`:

| File | Used for |
|---|---|
| `planpulse-horizontal-reversed.svg` | Site header on the dark theme |
| `planpulse-horizontal.svg` | Light backgrounds, emails, documents |
| `planpulse-icon.svg` | Mark alone |
| `planpulse-app-icon.svg` | Favicon (`web/public/favicon.svg`) and app icon |
| `planpulse-vertical.svg` | Square or title spaces |

The header logo is 30px tall. Keep clear space around it equal to a quarter of the logo height. Below 100px wide, use the app icon instead of the horizontal lockup.

## Palette

The app uses the dark variant of the brand. Paper text sits on the Ink ground.

| Token | Hex | Role |
|---|---|---|
| `--pulse` | `#DC2626` | Primary buttons, the logo line, logistics segment |
| `--amber` | `#F59E0B` | Warnings, focus ring, links on hover, the logo dot |
| `--ink` | `#1F2937` | Page ground |
| `--paper` | `#FFFFFF` | Body and heading text on dark |
| `--mist` | `#F3F4F6` | Secondary text and hairlines, at reduced opacity |

Budget bar segments: logistics in Pulse red, marketing in Signal amber, budget in Paper, schedule in Mist at 55%, risk in Pulse red at 55%. Unallocated reserve is a hatched outline. Pulse red is never used for error text, because it fails contrast on Ink at small sizes. Errors use a Pulse left rule with Paper text.

## Type

Inter throughout, as the brand specifies. Headings use weight 600. Body text is weight 400. Times and money use `font-variant-numeric: tabular-nums`, so columns align. Body line length stays near 70 characters. Headings are sentence case. There are no all-caps labels and no eyebrow text.

## Layout

```
Planpulse logo                                 Plans   Pricing   3 credits   Sign out
───────────────────────────────────────────────────────────────────────────────────
AI workshop, 200 people, six hours                                  Ready to run
Planned $35,625 of $50,000. $14,375 remains.
[logistics ████████ | marketing ███ | ··· reserve (hatched) ··················]
───────────────────────────────────────────────────────────────────────────────────
Agenda                                   Preparation
09:00-09:30  Registration                T-8 wk   Shortlist venues
09:30-10:15  Opening keynote             T-4 wk   Sign venue contract
───────────────────────────────────────────────────────────────────────────────────
Risks                                    Adjust this plan (1 credit)
- A speaker cancels                      Budget [        ]  Attendees [   ]
- No-shows reduce attendance             [Re-plan]
```

- Two columns on desktop, one column under 700px, with a 16px gutter on phones.
- The agenda is ordered by time. The times are the labels, so there are no numbered markers.
- Sections are separated by hairline rules, not cards or shadows. Corners are 2px or square.

## Motion

One page-load reveal: the content fades up 6px over 280ms. Nothing else moves on its own. A finished re-plan updates in place. `prefers-reduced-motion` removes the reveal.

## Quality floor

- Visible focus ring on every control: a 2px Signal amber outline with a 3px offset.
- Paper text on Ink has a contrast ratio well above WCAG AA.
- The layout works from 360px wide with no horizontal scroll.

## Defaults deliberately avoided

- Card grids with identical rounded corners and soft shadows for every section.
- Gradient washes and "big number with a small label" hero stats.
- Tracked-out uppercase eyebrow labels and `A · B · C` meta strings.
- A `→` appended to every link.
- Highlighting one word of a headline in a different colour or style.
