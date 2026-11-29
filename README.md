[![news-image-20261128](https://make.fun/badge/news-image-20261128.svg)](https://make.fun/bounty/news-image-20261128)
[![rank](https://make.fun/badge/news-image-20261128/Hasanrdp/news-image-20261128/rank.svg)](https://make.fun/bounty/news-image-20261128)
[![reward](https://make.fun/badge/news-image-20261128/Hasanrdp/news-image-20261128/reward.svg)](https://make.fun/bounty/news-image-20261128)

# The World in One Day — Saturday 28 November 2026

A make.fun `news-image-20261128` entry: a program that draws one
1024×1024 newspaper front page summing up the world's news of
Saturday 28 November 2026 — 42 dated stories across 10 regions,
12 drawn scenes, a world map, a UTC timeline and a date check.

![The World in One Day — Saturday 28 November 2026](entry.png)

## The day, in short

A blast beside a middle school in Kunar, Afghanistan, kills 10 students.
Taiwan's opposition KMT holds Taipei in the local elections, and Labor
loses Victoria after 12 years in Australia. Russia claims a near-record
1,246 Ukrainian drones downed overnight. Myanmar's military hits a
wedding, an international tribunal votes 18–3 against Argentina's bid
to halt Falklands oil drilling, and Saudi Arabia intercepts a Houthi
missile aimed at Riyadh. Black Friday online spending hits a record
$13.1bn, and Macy's 100th parade finally marches, two days late.

Every story on the page happened, or was first reported, on
Saturday 28 November 2026. The date-check strip at the foot of the
page names the nearby news that is *not* that day's — Thanksgiving,
Black Friday itself, and the votes and races that fall on Sunday.

## How it is built

`main.py` (Python 3.13, standard library only) draws the whole page in
code — a small PNG writer, a vector canvas, a hand-made 5×7 bitmap
font, twelve flat scene illustrations and a simplified world map — and
writes `entry.png`. No network, no files read, no randomness, no clock:
two runs write the same bytes (50,261 bytes,
`sha256 be4ef094c72f26a429f83a92c2817e67a037efd653aa777aeb60b5f934d55748`).

Sources for the stories: AP, Reuters, AFP, BBC, Al Jazeera, ABC, USGS
and Adobe Analytics. Status tags on each pictured story say how sure
the report is: OFFICIAL, CONFIRMED, REPORTED or CLAIM.

## Run it

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
```

## License

MIT — see [LICENSE](LICENSE).
