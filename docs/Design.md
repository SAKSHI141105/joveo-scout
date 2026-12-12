# Design

Status: draft for approval. Goal: the UI should feel like a natural extension of joveo.com.

## 1. How these values were found, and what is ASSUMED

- I opened joveo.com on 12 December 2026 in a browser and sampled pixel colours from screenshots of the hero, nav and "Try Tandem" sections. Sampled values are close but not exact (screenshots are compressed), so every colour below is marked **SAMPLED**. Swap in exact hex codes if you can paste them from the browser's devtools.
- I could not read the site's CSS files or computed styles (no devtools access from my tools), so font family, exact radii and shadows are **ASSUMED** from what the screenshots show.
- Copy and structure (nav labels, CTA wording, tone) were read from the live page text, so those are **CONFIRMED**.
- No Joveo logo, mascot, illustration or partner logo is used. The UI uses a plain text wordmark "Talent Market Scout" with a small "built for Joveo CSMs" caption, which says what it is without implying it is an official Joveo product.

## 2. What the site looks like (observations)

- Warm off-white page background, near-black text, generous white space, centred hero.
- Brand accent is an indigo to violet gradient, used on the primary CTA ("Start for Free") and on the highlighted second line of the hero headline.
- Secondary CTA ("Get a Demo") is a white button with a thin dark border.
- Large rounded white cards on a blue to violet gradient band ("Try Tandem, your personal recruiting agent"), with a soft peach glow at the edge.
- Pill-shaped chips for product tabs; the active chip is a pale lavender fill.
- Logo mark uses four colours (teal-blue, indigo, amber, pink), which suggests a secondary palette for data.
- Headings are a clean geometric sans-serif, medium to semibold, tight letter spacing.
- Tone of voice (CONFIRMED from copy): confident, short, verb-led ("Reach the right candidates.", "Screen every applicant at scale"), benefit-first, friendly. CTAs are two or three words.

## 3. Design tokens

### 3.1 Colour

| Token | Hex | Source | Use |
|---|---|---|---|
| `--bg` | `#FEFDF9` | SAMPLED | page background |
| `--surface` | `#FFFFFF` | SAMPLED | cards, inputs |
| `--text` | `#181818` | SAMPLED | body and headings (17.4:1 on bg) |
| `--text-muted` | `#55534E` | ASSUMED, derived | secondary text (7.6:1 on bg) |
| `--text-subtle` | `#6B6964` | ASSUMED, derived | captions, timestamps (5.4:1 on bg) |
| `--border` | `#E2E0D9` | ASSUMED, derived | dividers, card borders (decorative only) |
| `--ink-navy` | `#1E1E54` | SAMPLED (wordmark) | wordmark, strong headings |
| `--brand-600` | `#4D44DA` | SAMPLED (CTA start) | primary actions, links, focus ring |
| `--brand-500` | `#604ED5` | SAMPLED (send button) | hover states |
| `--brand-400` | `#6C5AE4` | SAMPLED (headline accent) | large accent text only (4.9:1) |
| `--violet-500` | `#825DCE` | SAMPLED (CTA end) | gradient end |
| `--lavender-100` | `#DDDBFF` | SAMPLED (active chip) | selected chips, active timeline step |
| `--band-from` | `#4252C3` | SAMPLED | hero band gradient start |
| `--band-to` | `#A187EC` | SAMPLED | hero band gradient end |
| `--glow-peach` | `#EEE1E4` | SAMPLED | soft glow accent |
| `--data-teal` | `#66AECC` | SAMPLED (logo) | chart series 1 |
| `--data-indigo` | `#5A54BA` | SAMPLED (logo) | chart series 2 |
| `--data-amber` | `#CC9048` | SAMPLED (logo) | chart series 3 |
| `--data-pink` | `#C66096` | SAMPLED (logo) | chart series 4 |

Semantic colours (ASSUMED, chosen for AA contrast, not from the site):

| Meaning | Text | Background | Contrast |
|---|---|---|---|
| High confidence, Favourable | `#14532D` | `#DCFCE7` | 8.3:1 |
| Medium confidence, Competitive | `#78350F` | `#FEF3C7` | 8.2:1 |
| Low confidence | `#374151` | `#F3F4F6` | 9.4:1 |
| Hard to fill, error | `#9F1239` | `#FFE4E6` | 6.7:1 |

Gradients:
- `--grad-cta: linear-gradient(90deg, #4D44DA 0%, #825DCE 100%)` (white text: 6.7:1 at start, 4.8:1 at end).
- `--grad-band: linear-gradient(135deg, #4252C3 0%, #A187EC 70%, #EEE1E4 100%)`.

### 3.2 Typography (ASSUMED)

The site's heading font could not be confirmed. Free substitutes from Google Fonts with a similar geometric feel:

| Role | Family | Weight | Size / line height |
|---|---|---|---|
| Display (page title) | Inter Tight | 600 | 40/48, letter-spacing -0.02em |
| H2 | Inter Tight | 600 | 28/36 |
| H3 | Inter Tight | 600 | 20/28 |
| Body | Inter | 400 | 16/24 |
| Body small | Inter | 400 | 14/20 |
| Label, badge | Inter | 500 | 12/16, letter-spacing 0.02em |
| Numbers in stats | Inter, `font-variant-numeric: tabular-nums` | 600 | 32/40 |

### 3.3 Spacing, radius, shadow (ASSUMED from screenshots)

- Spacing scale (px): 4, 8, 12, 16, 24, 32, 48, 64. Page gutter 24 mobile, 48 desktop. Max content width 1200.
- Radius: buttons 6, chips 8, inputs 12, cards 20, section containers 40 (top corners only, as on the site's content panel), pills 9999.
- Shadow: cards `0 1px 2px rgba(24,24,24,0.04), 0 8px 24px rgba(77,68,218,0.08)`; floating panels `0 12px 40px rgba(24,24,24,0.12)`.

### 3.4 Tailwind theme (v4, CSS-first)

```css
/* frontend/app/globals.css */
@import "tailwindcss";

@theme {
  --color-bg: #FEFDF9;
  --color-surface: #FFFFFF;
  --color-text: #181818;
  --color-text-muted: #55534E;
  --color-text-subtle: #6B6964;
  --color-border: #E2E0D9;
  --color-ink-navy: #1E1E54;
  --color-brand-600: #4D44DA;
  --color-brand-500: #604ED5;
  --color-brand-400: #6C5AE4;
  --color-violet-500: #825DCE;
  --color-lavender-100: #DDDBFF;
  --color-high-fg: #14532D;  --color-high-bg: #DCFCE7;
  --color-med-fg: #78350F;   --color-med-bg: #FEF3C7;
  --color-low-fg: #374151;   --color-low-bg: #F3F4F6;
  --color-hard-fg: #9F1239;  --color-hard-bg: #FFE4E6;
  --color-data-teal: #66AECC;
  --color-data-indigo: #5A54BA;
  --color-data-amber: #CC9048;
  --color-data-pink: #C66096;

  --font-display: "Inter Tight", ui-sans-serif, system-ui, sans-serif;
  --font-sans: "Inter", ui-sans-serif, system-ui, sans-serif;

  --radius-btn: 6px;
  --radius-chip: 8px;
  --radius-input: 12px;
  --radius-card: 20px;
  --radius-section: 40px;

  --shadow-card: 0 1px 2px rgb(24 24 24 / 0.04), 0 8px 24px rgb(77 68 218 / 0.08);
  --shadow-float: 0 12px 40px rgb(24 24 24 / 0.12);
}

:root {
  --grad-cta: linear-gradient(90deg, #4D44DA 0%, #825DCE 100%);
  --grad-band: linear-gradient(135deg, #4252C3 0%, #A187EC 70%, #EEE1E4 100%);
}
```

shadcn/ui components read these through its CSS variables (`--primary` maps to `--color-brand-600`, `--radius` to 12px).

## 4. Component inventory

| Component | Purpose | Key states | Notes |
|---|---|---|---|
| Request bar | Type the hiring request | empty, typing, submitting, disabled while running | Large rounded input on the gradient band, like the site's "Describe the role you're hiring for" box. Placeholder: "Describe the role and location, e.g. Data Analyst, Bangalore". Optional toggle "Review the search plan before fetching". |
| Progress timeline | Shows graph nodes as they run | pending, active (lavender fill, spinner), done (check), skipped, failed | One row per node with a plain label: "Reading your request", "Checking what's unclear", "Planning the search", "Searching Adzuna", "Removing duplicates", "Checking if we have enough", "Searching more broadly (1 of 2)", "Analysing postings (batch 3 of 6)", "Crunching the numbers", "Writing the brief". Tool calls show the arguments the model chose. |
| Clarifying-question card | The first pause | open, submitting, answered (collapsed with answers) | 1 to 3 questions, each with option chips plus a free-text "Other". Primary button "Continue". Shows "Question round 2 of 2" when relevant. |
| Plan-approval card | The second pause | open, editing, approved | Editable title variant chips, location, date range, target count. Buttons "Looks good" (primary) and "Edit plan". |
| Brief header | Role, location, generated time | | Outlook pill on the right. |
| Outlook pill | Exactly one label | Favourable, Competitive, Hard to fill | Colour plus icon plus text, never colour alone. One-line reason below. |
| Stat tiles | Headline numbers | normal, low confidence, unavailable | Relevant postings, median salary, middle 50% band, disclosure share. Each number is a button that opens the evidence drawer. |
| Insight list | Findings | | Each row: finding text, confidence badge, "Based on N postings" link. |
| Confidence badge | High, Medium, Low | | Text label always visible; tooltip explains the threshold. |
| Recommendations panel | Title, band, top skills | band unavailable | Skills as chips ordered by count, with counts. |
| Evidence drawer | Postings behind a number | loading, list, empty | Right-side sheet: title, company, location, date, salary (marked "predicted, excluded" where relevant), link to the ad. |
| Run-notes panel | Questions, answers, counts, assumptions, issues | collapsed by default | Issues (rate limits, fallbacks) shown with a neutral info icon, not as errors. |
| Error state | Run failed | retryable, not retryable | Plain sentence of what failed and a "Try again" button that resumes the same thread. |
| Empty state | No postings found | | Says what was searched (titles, locations, dates) and suggests a broader request. |
| Download buttons | Export | | "Download JSON", "Download Markdown". |

## 5. Layout wireframes

Desktop, during a run:

```
+--------------------------------------------------------------------------+
| Talent Market Scout   built for Joveo CSMs                    [New run]  |
+--------------------------------------------------------------------------+
|  ######################## gradient band ################################ |
|  #   What role are you hiring for?                                     # |
|  #   +---------------------------------------------------------------+ # |
|  #   | Engineer, Texas                                       [ > ]   | # |
|  #   +---------------------------------------------------------------+ # |
|  #   [ ] Review the search plan before fetching                        # |
|  ####################################################################### |
|                                                                          |
|  PROGRESS                         |  QUESTION ROUND 1 OF 2               |
|  [x] Reading your request         |  Which kind of engineer?             |
|  [x] Checking what's unclear      |  (Software) (Civil) (Mechanical)     |
|  [>] Waiting for your answers     |  (Electrical) (Other: ______)        |
|  [ ] Planning the search          |                                      |
|  [ ] Searching Adzuna             |  All of Texas, or one city?          |
|  [ ] Analysing postings           |  (Whole state) (Austin) (Dallas)     |
|  [ ] Writing the brief            |  (Houston) (Other: ______)           |
|                                   |                       [ Continue ]   |
+--------------------------------------------------------------------------+
```

Desktop, brief ready:

```
+--------------------------------------------------------------------------+
| Software Engineer, Austin TX                      ( Competitive )        |
| Many employers are hiring for the same profile, so pay and ad quality... |
+--------------------------------------------------------------------------+
| [ NNN ]          [ $NNN,NNN ]       [ $NNk to $NNNk ]    [ NN% ]         |
| relevant         median salary      middle 50%           disclose pay    |
| postings  High   Medium             Medium               High            |
+--------------------------------------------------------------------------+
| SUMMARY  two to three sentences                                          |
| INSIGHTS                                                                 |
|  - Demand is spread across many employers ...    High   Based on NNN >   |
|  - Python appears in most postings ...           High   Based on NNN >   |
| RECOMMENDATIONS                                                          |
|  Title: Software Engineer   Band: $NNk to $NNNk                          |
|  Lead with: (Skill A NN%) (Skill B NN%) (Skill C NN%) (Skill D NN%)        |
| > Run notes (questions, counts, assumptions, issues)                     |
|                                    [Download JSON] [Download Markdown]   |
+--------------------------------------------------------------------------+
                                       Evidence drawer slides in from right
```
(NNN marks where computed numbers go. No real data in wireframes.)

Mobile: single column; timeline collapses into a one-line status bar with a "Show steps" toggle; stat tiles become a 2 by 2 grid; evidence drawer becomes a bottom sheet.

## 6. Responsive and accessibility rules

- Breakpoints: `sm` 640, `md` 768, `lg` 1024. Two columns from `lg`.
- WCAG 2.2 AA: body text at least 4.5:1, large text at least 3:1 (checked values in the tables above). `--brand-400` only for text 24px and larger.
- Never colour alone: badges and the outlook pill always carry text and an icon.
- Keyboard: everything reachable with Tab; option chips are a radio group with arrow-key navigation; Enter submits the question card; Esc closes the evidence drawer and returns focus to the number that opened it.
- Screen readers: the progress timeline is an `aria-live="polite"` region announcing each step once; the question card moves focus to its first question when it appears; stat buttons have labels like "NNN relevant postings, high confidence, show evidence".
- Visible focus ring: 2px `--brand-600` with 2px offset.
- Respect `prefers-reduced-motion`.

## 7. Motion

- Subtle and quick: 150 ms for hovers and chips, 200 to 250 ms ease-out for cards and the drawer.
- Timeline: the active step pulses gently; completed steps tick in.
- Question card slides up 8px and fades in when the pause arrives, so the user notices the agent is waiting.
- No looping animations except the active-step indicator. With reduced motion, all transitions become instant.

## 8. UX principles

1. Every number in the brief is clickable and reveals its supporting postings.
2. Confidence is always visible next to the finding, never hidden in a tooltip alone.
3. When the agent is waiting for the user, it says so plainly and nothing else moves.
4. Degradations are shown calmly in run notes ("Adzuna rate limit hit once, retried successfully"), never as scary errors.
5. Copy follows the site's tone: short, verb-led, friendly. Buttons are two or three words.
