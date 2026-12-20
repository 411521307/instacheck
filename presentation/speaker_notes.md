# InstaCheck — Natural Speaker Notes (8 Slides, ≈ 3–4 minutes)

Keep it relaxed and conversational — talk like you're showing a friend something cool you built.

---

### Slide 1 — InstaCheck
> "Hey everyone! Today I'm showing **InstaCheck** — a tool we built for our AI Lab project to help everyday people quickly check if something online is true, false, mixed, or a scam. It works both as a website and right inside Chrome while you're reading."

### Slide 2 — The Problem
> "Three things bothered us. First, rumors and half-truths move way faster than fact-checks. Second, scammers love making fake support accounts like `@maybank_support_my2` or sneaky links that look real at a glance. And third, pasting everything into a normal chatbot is annoying — and chatbots can sometimes sound totally confident even when they don't have real proof."

### Slide 3 — One Simple Box
> "So our main rule was: keep it simple enough for anyone to use. You don't even have to choose between 'Fact Check' and 'Scam Check.' Just drop anything into one box — a sentence, a news link, a sketchy username, or a DM — and InstaCheck figures it out and gives you a plain-English answer."

### Slide 4 — How It Works
> "Behind the scenes it takes five quick steps. It reads what you pasted or highlighted, routes it to fact-checking or scam checking, searches real live sources (Wikipedia, Google Fact Check, and web search), runs two independent judges on scam messages, and then Python checks every single citation ID (`S1`, `S2`…) so the AI literally can't make up a link. Also, for safety, we never actually open suspicious phishing URLs."

### Slide 5 — Two Views + Extension
> "We built three ways to use the same backend: a **Simple View** for everyday people with zero jargon, a **Tech View** for developers and grading with all the citations and tiers, and a **Chrome Extension** where you just highlight text on an article and a small floating card pops up right there."

### Slide 6 — What's So Good About This?
> "Three things make InstaCheck more than just a simple chatbot. First, we trained our **own offline AI model** on 5,574 real messages. Second, we wrote **hard Python guards** that reject fake source IDs and catch hidden Cyrillic lookalikes like `pаypal`. Third, it's honest when proof is missing — saying *Unverified* instead of guessing."

### Slide 7 — Real Dataset Report Card
> "Here's our real test on **1,115 unseen messages** from the public UCI SMS Spam Collection. Simple keyword rules alone only caught **18.8%** of real scams. Once we added our trained offline Logistic Regression model, it jumped to **96% of scams caught**, **99.3% overall accuracy**, and only **2 false alarms** out of 966 safe messages."

### Slide 8 — Limits & Next Steps
> "To be totally honest about limits: our offline model was trained on SMS spam rather than private social-media stats, free-tier APIs can rate-limit rapid bursts, and two-part mixed claims are still tricky. Next, we'd love to add inline Page X-Ray highlights, a local NLI model so facts get two judges too, and multilingual support. Thanks — happy to take any questions!"
