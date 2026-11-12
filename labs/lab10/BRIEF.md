# Brief — Aurora Policy History service

**From:** Fraud Analytics and Claims Triage, Aurora Health
**To:** Platform Engineering
**Re:** A service we can ask about a policy's claim history

---

Several of our systems need to ask the same questions about a policy: what it
is, what has been claimed on it, and how much activity there has been
recently. Today each system reads the warehouse extract itself, and they do not
agree with each other. We would like one small service that answers these
questions, that every system calls, and that gives everyone the same answer.

### What we need to ask

1. **The policy itself**: plan, sum insured, start date, eldest insured age,
   whether a pre-existing disease was declared, language, city tier.
2. **Its claims, as of a date**: every claim on the policy dated on or before
   that date, in the order the claims were filed. For each claim we need its
   id, date, amount and diagnosis group, and nothing else.
3. **A summary, as of a date**: how many claims in total; how many in the last
   365 days and how much was claimed in them; the first and last claim dates.
   By "the last 365 days" we mean the 365 days ending on the date we ask about,
   that date included. A claim exactly 365 days earlier is outside.

If we do not give a date, answer as of the latest data you have.

### The data

The extract from the nightly job, taken on **31 December 2025**:
`claims.parquet` and `policies.parquet`, as in `data/claims/` (see its
`DATA_CARD.md`). It covers claims dated **1 January 2024 to 31 December 2025**.

The service must **refuse to answer for dates it cannot answer truthfully**:
before the history begins, or after the extract was taken. Silence about a
date is not the same as "no claims", and our fraud rules would read it that
way.

### What must never come out of this service

The extract also carries each claim's outcome (whether it was rejected, the
amount approved, the assessor's note) and the free-text diagnosis as the
customer wrote it. **None of that may be returned, ever.** Outcomes are
decided by assessors later and must not reach triage; free text can contain
personal health information.

### How we will call it

- Over HTTP, JSON responses, from inside our network.
- Policy ids look like `AUR-7000803`. An unknown policy is not an error in our
  request; a malformed id is.
- Our triage flow calls the summary on every claim, so it must be fast: **p95
  under 50 ms** from our side.

### How Platform Engineering will run it

The same rules as every service: a container image that runs as a non-root
user, with a health check, listening on port 8000 inside the container. The
data is mounted into the container at run time, at `/data`. **It is not built
into the image**: the extract changes every night, and images get copied to
places data must not go.

We will test your service against our own acceptance checks when you tell us it
is ready.

— Fraud Analytics & Claims Triage
