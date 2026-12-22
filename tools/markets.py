"""Markets in the xarg-data set, in download order, with the size of one price point in each raw Dukascopy file.
New markets come first, then the forex pairs. Change Y1 at the start of each new year."""
Y0, Y1 = 2014, 2026
MARKETS = [
    ("XAUUSD", 0.001),         # gold
    ("USA500IDXUSD", 0.001),   # S&P 500
    ("USATECHIDXUSD", 0.001),  # Nasdaq 100
    ("DEUIDXEUR", 0.001),      # DAX 40
    ("GBRIDXGBP", 0.001),      # FTSE 100
    ("XAGUSD", 0.001),         # silver
    ("JPNIDXJPY", 0.001),      # Nikkei 225
    ("LIGHTCMDUSD", 0.001),    # US crude oil
    ("EURUSD", 0.00001), ("GBPUSD", 0.00001), ("USDJPY", 0.001), ("AUDUSD", 0.00001),
    ("USDCAD", 0.00001), ("USDCHF", 0.00001), ("NZDUSD", 0.00001), ("EURJPY", 0.001),
    ("GBPJPY", 0.001), ("EURGBP", 0.00001), ("AUDJPY", 0.001), ("EURCHF", 0.00001),
]
