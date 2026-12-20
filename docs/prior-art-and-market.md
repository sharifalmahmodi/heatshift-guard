# Prior art, gap, and market

## Problem scale (sources checked 2026-12-20)
- ILO (2024): 2.4 billion workers exposed to excessive heat; excessive heat causes an
  estimated 22.87 million occupational injuries and 18,970 deaths per year; improved
  safety measures could save up to US$361 billion globally. Workers in the Arab states
  are among the most exposed: 83.6% of the workforce (Africa 92.9%, Asia-Pacific 74.7%,
  global 71%, 2020 figures).
- Qatar Ministerial Decision 17/2021: outdoor work banned 10:00-15:30, 1 June-15 Sep;
  work must stop whenever WBGT exceeds 32.1 C, all year. UAE/Saudi/Oman/Kuwait/Bahrain
  run fixed-clock midday bans with different windows.
- Fixed-clock bans are blunt: they stop safe morning work on mild days and do not stop
  dangerous humid mornings/evenings outside the window. WBGT instruments and radiation
  sensors are exactly what informal, agricultural, and subcontracted crews do not have.

## What exists (searched 2026-12-20)
- Index calculators/libraries: `heatstress` (PyPI, Liljegren WBGT + ACGIH guidance),
  HeatStressR (CRAN), SmartQHSE HSE calculators, pythermalcomfort/jsthermalcomfort,
  web WBGT calculators. They compute an index for a moment, typically assuming full
  meteorological inputs or an instrument reading.
- Construction HSE SaaS (e.g. GCC heat calendars linked to schedules/logs) sells
  compliance calendars at roughly US$22-24/user/month; weather/heat alert services
  sell subscriptions to enterprises, sports, and military users.
- Gap claimed, within searched sources only: no open, offline tool found that
  (1) estimates WBGT from cheap T/RH/time/latitude (+optional wind) with a model
  trained and leave-city-out evaluated across climates, (2) plans against a conformal
  upper bound with stated coverage, (3) optimizes the shift span and work/rest
  allocation under ACGIH screening + clothing + acclimatization + jurisdiction rules,
  backtested against fixed-clock policies on real historical seasons, and
  (4) emits an Arabic RTL supervisor sheet + audit JSON. HeatShift is that combination;
  it does not claim to be the first WBGT calculator or a medical device.

## Who pays, and why now
- Payer: HSE managers at construction, logistics, agriculture, and facilities firms in
  the Gulf and other hot regions; labour-inspection and insurer risk teams; NGOs running
  cash-for-work in hot climates. Pain is regulatory (stop-work law, inspections, posted
  schedules), financial (lost hours, injury claims), and reputational.
- Alternatives and price anchors: HSE SaaS ~US$22-24/user/month; WBGT instruments
  (hundreds of US$ per unit, per crew, plus calibration); consultants' heat plans.
- Revenue model (prepared, not launched): free open-source core; paid hosted multi-site
  dashboard + alerts + audit retention per site/month; paid jurisdiction-pack updates
  and onboarding for contractors; insurer/NGO deployment support. Open-core boundary is
  honest: the safety math stays free, because charging for the stop rule would be wrong.
- Unit-economics sketch (assumptions, not revenue): at US$49/site/month hosted, 20 sites
  cover ~US$980/month gross before hosting/support; a single avoided stop-work dispute
  or recovered morning shift is worth more than a year of the fee to a mid-size contractor.
  No customers or revenue are claimed.
- Adoption: supervisors get an Arabic sheet they can post; HSE gets audit JSON with input
  hash; CI/audit mode lets planners gate schedules. No worker personal data is collected.
