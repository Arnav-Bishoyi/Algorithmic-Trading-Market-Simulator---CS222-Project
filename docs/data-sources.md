# Historical Data Sources: Research Notes

Owner: Ashwin Priyadarshi (ashwinp4), Market Data & Storage Service

These notes summarize what I have read about possible sources of historical daily stock prices for our project. Nothing here has been tested hands-on yet; that is the next step.

## What our project needs

- Daily open, high, low, close, and volume (OHLCV) for individual US stocks.
- Several years of history, so strategies can be backtested over different market conditions.
- Split- and dividend-adjusted prices, so a stock split does not look like a crash.
- Free, or free for student use.
- Allowed for our use: an educational project run locally.

## Options

### yfinance (current plan)

- Free Python library, no API key needed.
- Not affiliated with Yahoo. Its documentation says Yahoo's finance API is intended for **personal use only**.
- Yahoo publishes **no official rate limits**. When requests are throttled, the only signal is an HTTP 429 error.
- Yahoo has changed and disabled endpoints over the years, and yfinance has had to adapt, so it can break without warning.
- Returns both `Close` and `Adj Close`, which gives us the adjusted prices we need.

What this means for us:
- Fine for a local class project, but we **should not commit downloaded Yahoo data to our repo** (that would be redistribution).
- We should cache data locally so each ticker is downloaded once.
- Tests should use generated fake data, not real downloads.
- All data access should go through one adapter class so we can switch providers if yfinance breaks.

### Alpha Vantage (ruled out as a backup)

- Free API key, but the free tier allows only **25 requests per day and 5 per minute**.
- Reportedly returns only about the **last 100 days** of daily data on a free key.
- Not enough history for multi-year backtests, so it is not a real fallback for us.

### Alpaca, Tiingo (not yet checked)

- Both advertise free tiers for historical data.
- I have not yet verified their rate limits, history length, or terms of use.

## Open questions

1. Is yfinance reliable enough for our needs? (Next step: download about 5 years of data for about 10 tickers and check for failures or missing days.)
2. Which fallback provider, if any, actually works for free?
3. Do yfinance prices match a second public source? (Spot-check a few closing prices.)

## Sources

- yfinance README: https://github.com/ranaroussi/yfinance
- Alpha Vantage free tier limits: https://www.alphavantage.co/premium/