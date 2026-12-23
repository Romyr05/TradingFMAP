"""Corporate actions that Alpaca lacks or has wrong.

Alpaca leaves some out. It lists many others before 2021 as reverse splits, using the
number of new shares as the split ratio. jobs/load_prices.py rejects those because
the price doesn't fit. The real ones are here. In each case the old share plus the new shares
were worth about the same as the day before.
"""

# Old ticker, first day without the new shares, new shares per old share, new ticker
SPIN_OFFS = [
    # sec.gov/Archives/edgar/data/1336917/000133691717000017/ua-20161231x10k.htm
    ("UA", "2016-04-08", 1, "UA.C"),
    # sec.gov/Archives/edgar/data/1636023/000157104916015408/t1601375_ex99-1.htm
    ("WRK", "2016-05-16", 1 / 6, "NGVT"),
    # sec.gov/Archives/edgar/data/4281/000119312516760946/d487729d8k.htm
    ("AA", "2016-11-01", 1 / 3, "AA"),
    # sec.gov/Archives/edgar/data/833444/000110465916153134/a16-20376_18k.htm
    ("JCI", "2016-10-31", 1 / 10, "ADNT"),
    # sec.gov/Archives/edgar/data/1041061/000104106116000097/form8k11316.htm
    ("YUM", "2016-11-01", 1, "YUMC"),
    # sec.gov/Archives/edgar/data/108772/000119312517000337/d312814dex991.htm
    ("XRX", "2017-01-03", 1 / 5, "CNDT"),
    # sec.gov/Archives/edgar/data/39899/000003989917000033/tgna-20170630x10q.htm
    ("TGNA", "2017-06-01", 1 / 3, "CARS"),
    # sec.gov/Archives/edgar/data/920760/000119312517325037/d478116dex991.htm
    ("LEN", "2017-11-09", 1 / 50, "LEN.B"),
    # sec.gov/Archives/edgar/data/1521332/000119312517344144/d498099d8k.htm
    ("DLPH", "2017-12-05", 1 / 3, "DLPH"),
    # sec.gov/Archives/edgar/data/77360/000119312518106293/d562331d8k.htm
    ("PNR", "2018-05-01", 1, "NVT"),
    # sec.gov/Archives/edgar/data/33213/000104746918007182/a2237122z8-k.htm
    ("EQT", "2018-11-13", 0.8, "ETRN"),
    # sec.gov/Archives/edgar/data/96223/000119312519259224/d809899dex99.htm
    ("JEF", "2019-09-27", 0.0250589, "SPB"),
    # sec.gov/Archives/edgar/data/1466258/000114036120004470/nc10009348x1_ex99-1.htm
    ("IR", "2020-03-02", 0.8824, "IR"),
    # sec.gov/Archives/edgar/data/4281/000110465920044246/tm2015195d1_ex99-1.htm
    ("ARNC", "2020-04-01", 1 / 4, "ARNC"),
    # sec.gov/Archives/edgar/data/101829/000114036120008397/nc10010681x2_8k.htm
    ("UTX", "2020-04-03", 1, "CARR"),
    ("UTX", "2020-04-03", 0.5, "OTIS"),
    # sec.gov/Archives/edgar/data/310158/000119312521180657/d190548d8k.htm
    ("MRK", "2021-06-03", 1 / 10, "OGN"),
    # sec.gov/Archives/edgar/data/51143/000155837021014643/ibm-20211103x8k.htm
    ("IBM", "2021-11-04", 1 / 5, "KD"),
    # sec.gov/Archives/edgar/data/701985/000070198521000030/bbwi-20210731.htm
    ("LB", "2021-08-03", 1 / 3, "VSCO"),
]

# Dollar price of new shares on the first day, for shares not traded in the US
FOREIGN_PRICES = {
    # Technip Energies: technipfmc.com/media/az0nakmr/
    # technip-energies-website-faq-final-update-2021-05-21_.pdf
    "THNPF": 15.33,
}

# Old ticker, first day after the merger, new shares per old share, cash per old share
MERGERS = [
    # sec.gov/Archives/edgar/data/896159/000119312516430900/d113231d8k.htm
    ("CB", "2016-01-15", 0.6019, 62.93),
    # Baker Hughes joined GE's oil business
    # sec.gov/Archives/edgar/data/1701605/000119312517220954/d421375dex991.htm
    ("BHI", "2017-07-05", 1, 17.50),
    # Bemis became Amcor
    # sec.gov/Archives/edgar/data/1748790/000174879019000003/amcor-2019form10xkxjune302.htm
    ("BMS", "2019-06-11", 5.1, 0),
    # WestRock became Smurfit Westrock
    # sec.gov/Archives/edgar/data/2005951/000110465924051327/tm243828-15_s4a.htm
    ("WRK", "2024-07-08", 1, 5.00),
]


# Old ticker, first day without the dividend, dollars per share
DIVIDENDS = [
    # Special dividend, mostly in shares. A reverse split the same day offset those
    # sec.gov/Archives/edgar/data/922864/000092286419000003/a8-kq42018earningsrelease.htm
    ("AIV", "2019-02-21", 1.93),
    # Alpaca lists the rest only under the company's next ticker, from before the rename.
    # Don't match by ticker alone: it also lists other companies' dividends there.
    # sec.gov/Archives/edgar/data/18926/000001892621000017/ctl-20201231.htm
    ("CTL", "2020-08-28", 0.25),
    # sec.gov/Archives/edgar/data/858470/000085847021000060/cog-20210930.htm
    ("COG", "2021-05-12", 0.11),
    ("COG", "2021-08-11", 0.11),
    # sec.gov/Archives/edgar/data/1156039/000119312522110122/d542944dex991.htm
    ("ANTM", "2022-06-09", 1.28),
    # sec.gov/Archives/edgar/data/1095073/000109507323000007/re-20221231.htm
    ("RE", "2023-03-15", 1.65),
    # No filing found for these two. They fit the company's other quarterly dividends
    ("WLTW", "2021-12-30", 0.80),
    ("FBHS", "2022-11-23", 0.28),
]


def actions() -> list[tuple[str, dict]]:
    """The corrections in Alpaca's format."""
    spin_offs = [
        {
            "id": f"manual-{old}-{new}-{day}",
            "source_symbol": old,
            "ex_date": day,
            "source_rate": 1,
            "new_rate": ratio,
            "new_symbol": new,
        }
        for old, day, ratio, new in SPIN_OFFS
    ]
    splits = [
        {
            "id": f"manual-{old}-{day}-shares",
            "symbol": old,
            "ex_date": day,
            "old_rate": 1,
            "new_rate": ratio,
        }
        for old, day, ratio, _ in MERGERS
        if ratio != 1
    ]
    dividends = [
        {"id": f"manual-{old}-{day}-cash", "symbol": old, "ex_date": day, "rate": cash}
        for old, day, cash in [(old, day, cash) for old, day, _, cash in MERGERS]
        + DIVIDENDS
        if cash
    ]
    return (
        [("spin_offs", action) for action in spin_offs]
        + [("forward_splits", action) for action in splits]
        + [("cash_dividends", action) for action in dividends]
    )
