[Sentinel-SME guide](../README.md) › Part 1: The idea

# 1.1 A supplier's worry

Welcome. If you've read [the front page](../README.md), you have already met Priya and Brightwell
Joinery. Before we install anything or write a single line of code, we need to understand the
problem properly. Good projects start with a clear problem, not with a cool tool.

## Selling now, being paid later

Priya's timber merchant rarely gets paid on the spot. It delivers the wood today and sends an
invoice that Brightwell must pay within 60 days. That arrangement is called **trade credit**: in
effect, a short, interest-free loan from a supplier to its customer. It works like the
neighbourhood kirana shop that lets regular families settle the month's bill at the end of the
month. It runs on trust, and most of the time the trust is deserved.

The trouble starts when a customer can't pay. If Brightwell collapses before the invoice is due,
Priya's company becomes one of many **unsecured creditors** (people owed money with no asset
pledged to them), and it usually recovers pennies in the pound. Banks, invoice-finance firms,
trade-credit insurers and ordinary suppliers all face the same daily question: **how likely is
this small business to fail, and how soon?**

These customers are **SMEs** (small and medium-sized enterprises), and in the UK most of them are
private limited companies. That is the population our system covers.

## Insolvent is not the same as closed

A company is **insolvent** when it can't pay its debts, and the law then puts it through a formal
procedure. In **administration**, an administrator tries to rescue the business or sell it. In
**liquidation**, its assets are sold off to pay creditors as far as they will go, either at the
directors' request or by order of a court.

**Dissolution** is different. A company can be removed from the official register without owing
anyone a penny. Often the owner retires and
asks for it to be struck off, or the owners wind up a healthy company in an orderly way. Think of
two shops closing on the same high street. One puts up a sign saying "Thank you for twenty good
years". At the other, the bailiffs arrive. Only the second one costs Priya money.

Closures are far more common than failures. Roughly 1 in 10 small UK companies closes down in a
typical year, but only about 1 in 200 becomes insolvent. Mixing the two up would teach a model
nonsense, so we keep them apart from the very first step.

## The question, as a number

Credit teams turn "how likely?" into a number called the **probability of default**, or **PD**.
In our project it means the chance that a company becomes insolvent in the next 12 months. Think
of a weather forecast. "20% chance of rain" doesn't mean it will rain a little; it means that on
days like this one, it rains about one day in five. A PD of 1% means that among companies like
Brightwell, about 1 in 100 become insolvent within a year.

A lender with a three-year loan also wants to know *when* the risk builds up. So we will forecast
not only "if" but "by when": the chance of insolvency within 6, 12, 18 and 24 months.

## Insolvencies are high right now

UK company insolvencies have stayed high since 2022, at roughly 2,000 a month, after energy
costs rose, interest rates climbed and COVID support ended. Yet most small companies have no
credit rating at all, and the paid credit-bureau scores are black boxes that cost money and are
slow to react.

## The surprising part: the evidence is public

Every UK company must file information with **Companies House**, the official register of
companies, and almost all of it is free to download: its yearly accounts (for small firms, mostly
a balance sheet), *when* it filed them and whether it was late, its status, its address, its
industry, and how many loans are secured on its assets. And when a company becomes insolvent, the
appointment of an administrator or liquidator must be published in **The Gazette**, the UK's
official public record.

So we can travel back in time: take the register as it stood on, say, 1 May 2024, describe every
company using only what was known that day, then check the Gazette to see which of them became
insolvent afterwards. That gives us millions of real examples without paying for any data.

## So what is Sentinel-SME?

**Sentinel-SME** is an early-warning system for small-company insolvency. It scores any UK
private limited company for its chance of becoming insolvent in the next 12 months, shows when
the risk builds up and why, and drafts a short credit memo whose every number is checked by a
machine. It covers about 5 million active companies, and it was trained on 2021 and 2022 and
tested on 2024 and 2025, years it never saw.

It has no payment records or court judgments (those aren't free), it isn't for consumer credit,
and it **supports a credit decision but never replaces one**. Priya still decides.

*Want the details? See `walkthrough/00-big-picture/README.md`.*

So far: we know the problem, why it matters, and why free public data can help. Next, we follow
Brightwell through the finished system, so you can see the whole picture before we build any of
it.

**Next →** [1.2 Following one company](02-following-one-company.md)
