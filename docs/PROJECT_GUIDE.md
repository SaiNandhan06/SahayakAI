# Project guide

This explains the whole project in plain words, so you can understand it, change it and present it.

## The idea

Your bank sends an SMS for every payment. Together those messages are a full record of your spending, but nobody reads them that way. Sahayak does. You paste messages, and it shows where the money went, warns you about limits, predicts bills and answers questions.

## What changed from version 1

Version 1 was a chatbot. Its README described SMS tracking, alerts and bill prediction, but those existed only as text for the chatbot to talk about. Version 2 builds them.

| | Version 1 | Version 2 |
|---|---|---|
| SMS reading | Described only | Real parser with highlighting |
| Categories | Left to a small LLM | Trained model with measured accuracy |
| Budgets and bills | Described only | Calculated from your payments |
| Assistant | One search, then one answer | Agent with 8 tools, steps, sources and streaming |
| Search | Embeddings only | Embeddings and keywords, measured |
| Setup | Ollama, ChromaDB and Docker | Python and Node.js |
| Data | Lost on restart, readable by guessing an ID | Saved in SQLite, protected by a random key |
| Errors | Internal details shown to users | Plain messages |

## Follow one message through the app

> Your HDFC Bank Account XXXX1234 has been debited with INR 450.00 on 21-Feb-26. Info: SWIGGY.

1. **Parse** (`sms_parser.py`): patterns find `INR 450.00`, `debited`, `SWIGGY` and `21-Feb-26`. An OTP or failed payment would be rejected here.
2. **Clean** (`textnorm.py`): `RAZORPAY*SWIGGY 8812` and `swiggy@ybl` both become `swiggy`.
3. **Classify** (`classifier.py`): the model says Food & Dining and how sure it is.
4. **Save** (`db.py`): the details are stored, not the message.
5. **Calculate** (`insights.py`): totals, limits and predicted bills include it straight away.

## The AI parts

### 1. A trained classifier
**Problem:** thousands of merchants, and new ones all the time. A fixed list cannot keep up.

**Approach:** I collected 508 merchant names in 10 categories and added the noise banks add, such as city names, cut-off words and gateway prefixes. Two models vote: one looks at spelling, the other at meaning.

**Fair testing:** I held back 139 other merchants. The model is scored on names it has never seen.

| Method | Correct on unseen merchants |
|---|---|
| Keyword list | 55% |
| Meaning only | 72% |
| Spelling only | 81% |
| **Both together** | **82%** |

Spelling alone is close on this test. In the harder cross-validation test the gap is wider: 71% together against 56%.

**Knowing when to ask:** when the model is unsure, Sahayak asks you. For the 68% it accepts without asking, it is right 95% of the time.

### 2. Search with sources (RAG)
RAG means finding relevant text first, then having the AI answer from it. That keeps answers grounded, and each one shows its source.

Two searches run together. BM25 matches exact words, which suits names like "CIBIL". Embeddings match meaning, so "I got scammed" finds the article on fraudulent payments. Reciprocal Rank Fusion merges the two lists by position.

Over 40 test questions, the right article came first 88% of the time and was in the top four 93% of the time. It still misses questions such as "what if I lose my job", which should find the emergency fund article.

### 3. An agent with tools
A chatbot only writes text. An agent can also act. Ask "Am I over my food budget?" and the model asks to run `get_budgets`. Python does the calculation, and the model explains the result. The AI never does the sums, so it cannot invent your total.

The tools are: search articles, get spending, find payments, check budgets, set a budget, predict bills, read pasted messages, and work out a 50/30/20 split.

## The design

The logo's yellow is used like a highlighter pen. It marks the amount, merchant and date inside a message, and that is the one bold idea on the page. Everything else is calm slate. The typeface, Anek, comes from the Indian type foundry Ek Type.

Animation is used where it explains something: marking up a message, moving it into the ledger, drawing the spending line, and opening the new theme from the button you pressed. People who ask their device for less motion get almost none.

## Known limits

- The training names are real, but the message noise is synthetic. Real messages may score lower.
- Shopping is the weakest category. Only 11 of 24 unseen shopping examples were correct, because brand names like "Wakefit" say little about what they sell.
- Random letters can sometimes get a confident but wrong category.
- Messages must be in English. The assistant is told to reply in Hindi, Telugu or Hinglish, but this has not been measured.
- Repeated identical messages count once. Two real payments with exactly the same text would be merged.
- Refunds count as money in; they do not reduce spending.
- There are no accounts. Clearing your browser data loses access to your workspace.

## Questions you may be asked

**Why not let the LLM read the SMS?** Rules are exact, instant, free and private. LLMs are used where language is open-ended.

**Why remove LangChain and ChromaDB?** They solve problems this project does not have. 31 articles fit in memory, and a short loop is easier to test. I can explain every line.

**How do you know it works?** 112 automated tests, a scored model, a scored search, and minimum quality limits that fail the build if accuracy drops.

**What if the AI is tricked by text inside a message?** Tools can only reach the current person's data, and the model is told to treat merchant names as data. The damage is limited by design, not only by the prompt.

**How would you scale it?** Postgres for storage, Redis for rate limits, a vector database when the articles reach tens of thousands, and corrections from users as new training data.

## A two-minute demo

1. Start on the welcome page and let the message animation play.
2. Press **Try with sample data**. Point out the spending line and the alerts.
3. Open **Add messages**, press **Show an example**, and note that the OTP is refused.
4. Under **Payments**, filter by **Needs checking** and correct one. All its payments change.
5. In **Assistant**, ask "How am I doing on my budgets, and how can I cut food delivery?" Show the steps and open a source.
6. Finish on **How well it works**. Showing the mistakes is a strength.

## Ideas for later

- Collect consenting users' corrections and retrain on real data.
- Add an Android share target, so messages can be sent straight to Sahayak.
- Import bank statement PDFs.
- Read messages in Hindi and other Indian languages.
