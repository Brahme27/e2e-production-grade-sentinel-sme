[Sentinel-SME guide](../README.md) › Part 12: The console

# 12.1 The credit analyst's console

In [the last chapter](../11-keeping-it-running/03-the-lab-notebook-and-the-gate.md) we made sure a
new model must earn its place. Everything so far lives behind an API, which is perfect for other
programs and useless for Priya. She needs a screen. This chapter is about the **console**, the web
app a credit analyst opens.

## Built with Next.js

The console is built with **Next.js**, a popular framework for web apps built on React (a library
for building screens out of reusable pieces). Next.js gives us pages *and* a small server of our own
in one project, which matters for security below. It's written in TypeScript, JavaScript with type
labels, the same idea as Python's type hints. **Tailwind** handles styling with small, reusable
classes, and **Recharts** draws the charts. JavaScript libraries are installed with **pnpm**, which
keeps a lock file the way uv does for Python.

A quick Python dashboard tool such as Streamlit would have been faster to start. But a tool a credit
team relies on needs its own pages, a server side that can keep secrets, and proper tests, and that
is what a web framework gives you.

## Three pages

**Companies** is where Priya starts. She searches the register by name or number and sees the
company's band and 12-month PD, its risk curve to 24 months, the reasons raising and lowering its
risk, key balance-sheet figures this year against last, its filing record (each set of accounts
marked on time or late) and, one click away, a checked credit memo. Brightwell is invented, so here
is a real company from the public register as the console shows it:

![The Companies page: a real company in the watch band, with its risk curve, reasons, key figures, filing record and a verified memo](../../docs/screenshots/company.png)

Notice the details from earlier parts: the *watch* badge (Part 8), the curve that allows for a tidy
closure (Part 7), reasons in plain sentences (Part 9), and the green line above the memo saying every
figure was traced to the evidence.

**Portfolios** holds the watchlists. Priya pastes or uploads her book (company number and exposure
on each line) and sees it scored riskiest first, with expected loss per company, a "rescore now"
button, and the band migrations since the last run.

![The Portfolios page: a small watchlist scored riskiest first, with exposure and expected loss](../../docs/screenshots/portfolio.png)

**Model** is the report card: the ladder, the calibration chart, the ablations, the survival table,
performance by accounts type, the backtest and the drift numbers, all read from the same reports
that `docs/RESULTS.md` is built from.

![The Model page: the model ladder, calibration chart, ablations, survival, segments, backtest and drift](../../docs/screenshots/model.png)

## Keeping the key out of the browser

The API needs a secret key (Chapter 10.2). If the browser called the API directly, the key would have
to sit in the browser, where anyone could read it. So the browser only ever talks to the console's own
server. A small **proxy** there forwards a short list of allowed requests (companies, portfolios and
the model report) to the API and adds the secret key on the way. It refuses tricks such as oddly
built paths that try to reach other parts of the API, and requests that change data but come from
another website. This pattern is often called a "backend for frontend".

It's like a receptionist who passes your request to the back office, adding the staff pass you
aren't allowed to carry yourself.

## Tested like a person would use it

Unit tests check functions; they don't check that a button works. For that we use **Playwright**,
which drives a real browser: it types a company name, clicks the result, waits for the score, asks for
a memo, builds a watchlist and opens the Model page, then checks what appears. Against the full Docker
stack with real data, all four of these end-to-end tests pass. The CI job for the console also runs
its linter and a full production build on every change.

> **Try it:** once the stack is running (`uv run poe up`, covered in Part 13), open
> `http://localhost:3000`, search for any company you know, and open its page. Then create a small
> watchlist on the Portfolios page.

*Want the details? See `walkthrough/12-console/README.md` and the `frontend/` folder.*

So far: Priya has a console with three pages, the secret key never leaves the server, and a robot
clicks through it to prove it works. Next, we pack the whole system into containers so it runs the
same on any machine.

**Next →** [13.1 The whole stack in containers](../13-shipping-it/01-the-whole-stack-in-containers.md)
