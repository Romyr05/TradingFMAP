# Issue #5: are the returns correct?

Checked on 2026-12-24 against Yahoo Finance, for the milestone "Foundations" (#32).

**Short answer:** yes, for the 596 stocks we could compare. 99.991% of their daily returns match
Yahoo, above issue #5's 99.9% target. All nine bugs below are fixed in the code and the database.
The days left are mostly small, or Yahoo's error (see
[Where Yahoo is not the answer](#where-yahoo-is-not-the-answer)).

In the sections on the bugs, "now" means before the fixes.

## Results

A day matches when our return is within 1 percentage point of Yahoo's.

| Version | Days that differ | Match |
|---|---|---|
| Before the fixes | 533 of 1,310,559 | 99.9593% |
| Bugs 1, 2, 5, 7 and 8 fixed | 504 of 1,307,790 | 99.9615% |
| Bug 4 fixed too | 471 of 1,307,770 | 99.9640% |
| **Database now: all nine fixed** | **116 of 1,307,771** | **99.9911%** |

Later rows have fewer days because prices without trades, or from the wrong company, are dropped.
No day got worse after the fixes.

**Why the first 99.96% pass hid this:** splits are rare. Nine missed splits are nine days out of 1.3
million, yet each one ruins a year of that stock's trend. An average can't be the only test.

## What the bugs do to a ranking

The trend factor uses the 12-month return, skipping the latest month. Bug 2 alone changes it like this:

| Stock | Date | Before | Bug 2 fixed | Yahoo |
|---|---|---|---|---|
| Tesla | 2021-01-04 | +35.9% | +579.5% | +579.5% |
| Interactive Brokers | 2025-09-02 | -48.4% | +107.5% | +107.5% |
| Palo Alto Networks | 2023-07-03 | -56.6% | +30.2% | +30.2% |
| Williams-Sonoma | 2025-04-01 | -38.0% | +25.8% | +25.8% |
| Texas Pacific Land | 2024-12-02 | -30.2% | +114.0% | +114.0% |
| Hilton | 2017-07-03 | +195.8% | +45.7% | +45.7% |

## The bugs

### 1. The load job crashed before saving (fixed)

- **Cause:** the free Alpaca plan refuses very recent prices. The job used the computer's date
  instead of New York's, and looked up spin-off prices up to 30 days ahead, into the future.
- **Fix:** use New York's date, and never ask past the last allowed day.
- **Proof:** the job finished, and all 21 corrections are saved (13 of them were before).

### 2. Splits from before a company joined the index are skipped (fixed)

- **Cause:** prices load from 400 days before joining, but splits and dividends only from the
  joining date. Tesla split in August 2020 and joined in December, so its split was dropped.
- **Size:** 9 splits, 347 dividends and 1 spin-off.
- **Fix:** in `load_actions`, start 400 days before joining, the same as prices.
- **Proof:** all 9 split days now equal Yahoo. Tesla's goes from -77.5% to +12.6% (Yahoo:
  +12.6%). The database gained these 9 splits and 339 dividends. The other dividends belong to
  the earlier owner of a reused ticker (bug 5).

### 3. Some closing prices are not the official close (fixed)

- **Cause:** a stock's official close is set by an auction just after 4 pm. On the wrong days
  we checked, Alpaca's daily bar holds a different price from its own auction data. Most are
  in March 2020, when markets were hectic.
- **Example:** on 2020-03-12 our Carnival close is 23% above the official one. On 2019-01-24
  our PG&E close is 28% below it.
- **Size:** this explains about 345 of the 508 remaining differences. It is rare otherwise:
  1 of 2,081 stock-days on four ordinary dates.
- **Fix:** take the close from Alpaca's `/v2/stocks/auctions`. It comes from the exchange, not
  Yahoo, so Yahoo stays an independent check.
- **Proof:** Carnival's and PG&E's days now equal Yahoo. 199 closes moved by more than 1%, 179 of
  them in March 2020. Every new close is within that day's high and low.
- **Cost:** the auction data needs about 6 times as many requests as prices. A full load took 27
  minutes instead of 8, on a computer that was also short of memory.

### 4. A reused ticker gives a company someone else's history (fixed)

- **Cause:** when a new company takes over a ticker, we ask for the 400 days before under that
  ticker, and get the old company's prices.

| Company | Its early prices are really | False move on joining |
|---|---|---|
| Under Armour (UA, 2016) | the Class A shares | -12.6% (Yahoo: +6.4%) |
| Fox (FOXA, 2019) | old Twenty-First Century Fox | -21.5% (Yahoo: -3.3%) |
| Fox (FOX, 2019) | old Twenty-First Century Fox | -22.5% (Yahoo: -3.2%) |
| Dow (DOW, 2019) | the last price of old Dow, repeated | -15.6% (Yahoo: +5.1%) |

- **Fix:** link UA.C to UA as one company. For a new company, drop early prices that are copies
  of the old company's. The old company keeps them. Fox and Dow then have no 12-month trend
  until they have enough history. Dow's repeated prices go away with bug 8.
- **Don't** drop early prices just because the ticker was reused: Ingersoll-Rand also took over
  a ticker (IR), but its early prices are correctly its own, from when it traded as GDI.
- **Proof:** Under Armour's rename day is now +6.4%, equal to Yahoo. Its false 49% drop on
  2016-04-08 is gone. Both Fox classes match Yahoo on all 1,951 days compared. No other company's
  prices changed.

### 5. One correction is applied to two companies (fixed)

- **Cause:** on 2020-03-02 the ticker IR passed from Trane to Ingersoll-Rand. A week of leeway
  after a rename makes the spin-off match both.
- **Effect:** Ingersoll-Rand shows a false +77% day. Yahoo shows 0.0%.
- **Fix:** give each action to one company. Here, that is the one that held the ticker before.
- **Proof:** without the extra rows, the day is 0.0%. This is the only action saved twice.

### 6. Some spin-offs are missing or have no value (fixed)

| Company | Date | Problem | Now | Yahoo |
|---|---|---|---|---|
| Bath & Body Works | 2021-08-03 | Victoria's Secret spin-off missing | -17.4% | +2.2% |
| FMC Technologies | 2021-02-16 | Technip Energies has no US price at Alpaca | -21.5% | +5.5% |
| Jefferies | 2019-09-27 | Spectrum Brands shares missing | -9.1% | -2.9% |
| Lennar | 2017-11-09 | Class B share dividend missing | +0.6% | +2.3% |

- **Fix:** added to `corrections.py`, each with a company document as its source.
- **Proof:**

| Company | After the fix | Yahoo |
|---|---|---|
| Bath & Body Works | +2.6% | +2.2% |
| Jefferies | -2.7% | -2.9% |
| Lennar | +2.3% | +2.3% |
| FMC Technologies | +8.2% | +5.5% |

FMC still differs because Technip Energies only traded in Paris. We use the value the company
published: $15.33 a share, the average price on the first day.

### 7. The split check accepts some upside-down splits (fixed)

See [Handling splits](#handling-splits). No wrong split is in the database because of this today.

### 8. Days without trades are stored as prices (fixed)

- **Cause:** Alpaca fills some days with the last price and zero volume.
- **Size:** 732 rows. 277 are before joining (276 of them Dow) and 439 are after leaving the index.
- **Effect:** a stock that stopped trading looks flat instead of gone.
- **Fix:** skip rows with zero volume. The 732 saved rows were deleted.

### 9. Some dividends are listed only under a company's next ticker (fixed)

- **Cause:** Alpaca files a few dividends from before a rename under the new ticker. We only look
  for the ticker used on that day.
- **Size:** 7 dividends, at Lumen, Coterra (2), Elevance, Everest, Fortune Brands and Willis
  Towers Watson.
- **Fix:** listed by hand in `corrections.py`. A general rule would be wrong: of the other actions
  listed that way, nearly all belong to companies that used the ticker earlier.
- **Proof:** the five that Yahoo covers now match it within 0.03 points. All seven fill a gap in the
  company's quarterly dividends.
- **Limit:** no company filing was found for Willis Towers Watson's and Fortune Brands' dividends.

### Also fixed

- Willis Towers Watson was stored as two companies, because the member list lacks its rename from
  WLTW to WTW. It is one again.
- Five corrections had no source of their own (WRK/NGVT, XRX, DLPH, IR and ARNC). Each has one now.

## Handling splits

We store real prices and a **ratio: new shares per old share**. The return is
`price today × ratio ÷ last close - 1`, so one formula covers both directions.

| Split | Ratio | Price | Calculation | Return |
|---|---|---|---|---|
| 5-for-1 (forward) | 5 | 500 → 100 | 100 × 5 ÷ 500 - 1 | 0% |
| 1-for-5 (reverse) | 0.2 | 10 → 50 | 50 × 0.2 ÷ 10 - 1 | 0% |

**Test on every split** (with bug 2 fixed):

| | Splits | Comparable | Match Yahoo that day |
|---|---|---|---|
| Forward | 99 | 98 | 97 |
| Reverse | 16 | 13 | 9 |

None of the five that differ is a wrong split direction. Yahoo double-counts Danaher and
follows a different company's history for Chubb. Ingersoll-Rand is bug 5. Honeywell's ratios
match its filing. Apartment Investment lacked a $1.93 special dividend, which is now added.

**What can go wrong, and what stops it:**

| Risk | Protection | Status |
|---|---|---|
| Split missing | List every overnight move above 20% | Only prints, so someone must read it. It showed Tesla |
| Split recorded but never happened | Reject it if the price doesn't fit | Works: 12 rejected |
| Same split listed twice | Keep one | Works |
| Ratio upside down | Same price check | Gap fixed for splits of 10% or more |

**The gap (now fixed):** we turned every saved split upside down to see if the check notices. It missed
all 5 of the largest: Google (both classes) and Amazon at 20-for-1, Booking at 25-for-1 and
Chipotle at 50-for-1. It measures error by subtraction, and "95% too low" looks no worse than
"twenty times too small".

**The fix:** compare with logarithms, where 20 times too big and 20 times too small are equally wrong:

```python
with_split = abs(log((opened * split["ratio"] + cash) / last_close))
without = abs(log((opened + cash) / last_close))
```

| Upside-down splits caught | Now | With logs |
|---|---|---|
| 10% or larger | 99 of 104 | 104 of 104 |
| Smaller than 10% | 3 of 9 | 3 of 9 |

All 115 real splits still pass and the same 12 bad ones are still rejected. Splits under 10%
are too close to normal price moves to check this way, so compare those ratios with Yahoo.

## Where Yahoo is not the answer

Yahoo is a second opinion, not the truth. Of the 116 days left:

- **Yahoo looks wrong:** Danaher (2016) and Xerox (2017) are counted twice. Johnson Controls (2016)
  follows Tyco's history. Aptiv's 2026 spin-off is missing.
- **Yahoo mixes up companies too:** it gives Cencora the dividends of CoreSite, which used the
  ticker COR before, and Ingersoll-Rand the dividends of Trane. So Alpaca doesn't lack
  Cencora's dividends, as `docs/trd/data.md` used to say.
- **Settled with company filings:** International Paper (2026-12-07) and Honeywell (2026-06-29). Both
  companies' payout ratios match ours.
- Most of the rest differ by 1 to 3 points. They were not checked one by one.

## Limits of this check

- 596 of 728 companies and share classes were compared. Most others no longer trade, so Yahoo has no data.
  DuPont and Smurfit Westrock were left out because Yahoo's history doesn't match ours.
- An error below 1 point doesn't count as a difference, so a small missing dividend can go
  unnoticed. Bug 9 was found by accident for this reason.

## How the data is made

Every rule applied to the data, in order. The code is in `api/jobs/load_prices.py`, unless noted.

**In the database now:** 728 securities, 1,443,558 daily prices, 18,124 dividends, 114 splits
and 56 spin-offs, from 2016 to 2026-12-22.

### 1. Companies (`sources/members.py`)

| Rule | Why |
|---|---|
| Keep everyone in the S&P 500 at any time since 2016, including those that left | Using only today's members would hide the failures |
| Join a renamed company into one, adding renames the list lacks | Its history must not restart |
| Use our own ID, never the ticker | Tickers get reused by other companies |

### 2. Prices

| Rule | Why |
|---|---|
| Save real prices, not adjusted for splits | Adjusted prices change every time a stock splits |
| Load 400 days before joining and 45 days after leaving | For the 12-month trend, and to sell a held stock |
| Stop at yesterday, New York time | The free plan refuses newer prices |
| Drop a new company's early prices if they are copies of the ticker's old owner's | They belong to another company |
| Use the closing auction price as the close, if there is one | It is the official close |
| Skip days with zero volume | Nobody traded, so the price is only a repeat |
| Loading again updates a row, never duplicates it | The job is safe to repeat |

### 3. Splits, dividends and spin-offs

| Rule | Why |
|---|---|
| Cover the same days as the prices | Otherwise an early split looks like a crash |
| Add our 32 corrections (`sources/corrections.py`) | Alpaca lacks some actions or has them wrong |
| Allow a match up to a week after a ticker ends | A rename and a split often share a day |
| Give each action to one company, the earlier owner of the ticker | A reused ticker matched two companies |
| Keep one of identical actions | Alpaca lists some twice |
| Reject a split if the price fits clearly better without it | Alpaca lists many spin-offs as reverse splits |
| Value a spin-off at the new shares' first opening price, or a published price if they don't trade in the US | It counts as cash received |
| Replace all saved actions in one transaction | Old rows can't linger, and a failed save changes nothing |

### 4. Returns (`returns.py`)

`(price today × split ratio + dividends + spin-off value) ÷ last close - 1`

If an action falls on a day without prices, it counts on the next day with prices.

### 5. Checks

1. List every overnight move above 20% for a person to read (305 now).
2. Compare each daily return with Yahoo's, which includes splits and dividends. Within 1
   percentage point is a match.
3. Compare every split with Yahoo's on the same day, and turn each one upside down to see if the check notices.
4. For days that differ, find out which source is wrong. Yahoo's numbers are never copied into our data.

Check 1 runs with the job. Check 2 is `api/compare_yahoo.py`, which also fails if a split day differs
without a known reason. The upside-down test and check 4 were done once.

### 6. Changes made by hand on 2026-12-24

- Deleted 732 zero-volume price rows, after a backup.
- Deleted 550 Fox prices that were copies of 21st Century Fox's, after a backup.
- Deleted the duplicate Under Armour company and its 1,659 prices. The job saved the 1,424 that
  were really Class C's again, under the right company.
- Deleted the duplicate Willis Towers Watson company with its 1,518 prices and 20 actions. The job
  saved what was really its own again, under the original company.
- Ran the load job four times to the end, then its splits and dividends step once more. Each run replaced all splits, dividends and spin-offs.
- Changed no price or ratio by hand in the database.

## Mistakes made during this check

Made by Claude while doing this work, and how each was fixed.

### In the results or the advice

| Mistake | How it was noticed | Fix |
|---|---|---|
| Said the data was mostly fine and only 8 corrections were missing | The job's list of big moves showed Tesla at -80% | Compared everything with Yahoo, which led to bugs 2 to 9 |
| Advised dropping early prices whenever another company held the ticker. This would have deleted Ingersoll-Rand's real prices | A question from the owner | Drop them only if they are copies of the other company's |
| Joining Willis Towers Watson lost one real dividend | The dividend count was one lower than before | Added it back, and found 6 more like it (bug 9) |
| Expected the official closes to add little time. The load went from 8 to 27 minutes | The run itself | Not fixed, only measured. The README now says half an hour |
| Said Lennar's 2025 spin-off would probably stay without a value | It had one after the first run | None needed |

### In the temporary test scripts

None of these reached the project's code or database.

| Mistake | Effect | Fix |
|---|---|---|
| Put Class A's official closes on Under Armour's Class C prices | Showed 169 differences instead of 122 | Left that company out of the step and ran it again |
| Rebuilt the same list for every row | A script ran out of time | Built it once |
| Ran several memory-heavy checks at once | The computer slowed down and two checks were cut off | Used a lighter version |
| Used one name for two things | The first script crashed | Renamed it |
| Gave GitHub's tool files it couldn't read | The milestone issues failed. Nothing was created | Sent the text directly |

**What to learn from this:** a good average can hide big errors, so also check single days. After
every load, compare the row counts with the previous ones and explain each difference.

## What is left

1. Make the load faster. The daily job (#14) only needs recent days.
2. Find company filings for the Willis Towers Watson and Fortune Brands dividends (bug 9).
