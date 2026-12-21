# InstaCheck — Natural Speaker Notes (8 Slides, ≈ 3–4 minutes)

Keep it relaxed and conversational — talk like you're showing a friend something cool you built.

---

### Slide 1 — InstaCheck
> "Hey everyone! Today I'm showing **InstaCheck** — a tool we built for our AI Lab project to help everyday people quickly check if something online is true, false, mixed, or a scam message. It works both as a website and right inside Chrome while you're reading."

### Slide 2 — The Problem
> "Three things bothered us. First, rumors and half-truths move way faster than fact-checks. Second, scam DMs use fake prizes, OTP traps, and urgent threats to rush people before they pause to check. And third, pasting everything into a normal chatbot is annoying — and chatbots can sometimes sound totally confident even when they don't have real proof."

### Slide 3 — One Simple Box
> "So our main rule was: keep it simple enough for anyone to use. Just drop a claim, news link, or sketchy message into one box — and InstaCheck figures it out and gives you a plain-English answer."

### Slide 4 — How It Works
> "Behind the scenes it takes five quick steps. It reads what you pasted or highlighted, routes it to fact-checking or scam checking, searches real live sources (Wikipedia, Google Fact Check, and web search), runs our offline ML models (Scam + Fake News) alongside Live Web AI, and then Python checks every single citation ID (`S1`, `S2`…) so the AI literally can't make up a link."

### Slide 5 — Two Views + Extension
> "We built three ways to use the same backend: a **Simple View** for everyday people with zero jargon (with Two-Judge checks for both news and scams), a **Tech View** for developers and grading with all the citations and tiers, and a **Chrome Extension** where you just highlight text on an article and a small floating card pops up right there."

### Slide 6 — What's So Good About This?
> "Three things make InstaCheck more than just a simple chatbot. First, we trained **two offline AI models** — a Scam model on 5,574 messages and a Fake-News model on 12,349 articles & claims — plus viral panic/share-bait checks. Second, we wrote **hard Python guards** that reject fake source IDs and label source trustworthiness. Third, it's honest when proof is missing — saying *Unverified* instead of guessing."

### Slide 7 — Real Benchmarks (Both Offline Models)
> "Here are our real report cards on unseen data. On 1,115 scam texts, keyword rules alone only caught **18.8%**, while our trained offline model caught **96%** (**99.3%** accuracy, only 2 false alarms). And on fake news (12,349 training items), our second offline model hit **94.1%** on full articles — while **63.4%** on short claims proves why we still pair it with Live Web Search."

### Slide 8 — Limits & Next Steps
> "To be totally honest about limits: our offline models were trained on SMS spam and public news/claims rather than private social-media stats, free-tier APIs can rate-limit rapid bursts, and two-part mixed claims are still tricky. Next, we'd love to add inline Page X-Ray highlights, upgrade short-claim Judge 1 to a transformer NLI model, and support more languages. Thanks — happy to take any questions!"
