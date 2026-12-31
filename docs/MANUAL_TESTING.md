# Manual testing

Allow about 20 minutes. Start with `powershell -ExecutionPolicy Bypass -File start.ps1` and open http://localhost:8000 in a private window, so you begin with no data.

## 1. First visit

| Do | Expect |
|---|---|
| Open the page | The welcome page. Three messages are highlighted and written into the ledger, once |
| Press **Try with sample data** | The overview opens with a total, a chart and "Added … sample payments" |
| Reload | The data is still there |

## 2. Overview

| Do | Expect |
|---|---|
| Move the mouse over the chart | A box shows both months for that day |
| Press Tab to reach the chart, then the arrow keys | The box moves one day at a time |
| Choose another month | The total rolls to the new value and everything updates |
| Press **Set limit** on Health, type `500`, press Enter | The bar turns red and Health appears under **Worth a look** |
| Press **Change limit** on Health, clear it and save | The limit disappears |
| Press a category name | Payments scrolls into view, filtered |
| Filter by **Needs checking** and choose a category | That merchant's other payments change too |
| Search `uber` | Only Uber payments show |
| Delete a payment | It slides away and the total drops |

## 3. Add messages

Paste this whole block:

```
Your HDFC Bank Account XXXX1234 has been debited with INR 725.00 on 03-Dec-26. Info: PARADISE BIRYANI. Available Bal: INR 9,340.50.

Dear customer, your A/c XX5678 is debited by Rs.310.00 on 04Dec26 trf to RAPIDO. Ref 634512345678. -SBI

Rs.500.00 received in your ICICI Bank A/c XXXX9012 from PhonePe on 05-Dec-26 via UPI.

482913 is your OTP for Rs.500 at AMAZON. Do not share it.

Rs 649 will be debited on 04-Jan-27 for NETFLIX
```

| Do | Expect |
|---|---|
| Wait a moment | Amounts, merchants and dates are marked. The OTP and the Netflix reminder are skipped with a reason |
| Press **Add 3 payments** | "Added 3 payments" and the overview opens |
| Paste the same block and add again | "Added 0 payments, 3 already saved" |
| Type `hello` | "No amount found" and the button stays disabled |

## 4. Assistant

| Ask | Expect |
|---|---|
| Where did my money go this month? | The total matches the overview |
| What bills are due next? | The list matches **Coming up** |
| Set my travel budget to 4000 | Confirmed, and the overview shows the new limit |
| Someone asked me to scan a QR to get a refund. Is it safe? | A warning with a source. Press the number to read the article |
| Paste one bank message | It is saved and described |

With an API key, also try:

| Ask | Expect |
|---|---|
| Mera food ka kharcha kitna hua? | An answer in Hinglish with your real total |
| And the month before? | It understands the follow-up |
| Which stock will double next week? | It declines to recommend one |
| A long question, then press **Stop** | It stops, and you can ask again |

## 5. When things go wrong

| Do | Expect |
|---|---|
| Stop the server, then ask a question | "Cannot reach the Sahayak server", with **Ask again** |
| Restart it and press **Ask again** | It works |
| Set `LLM_API_KEY=wrong` in `backend/.env`, restart, ask | "The AI provider rejected the API key." Restore the key afterwards |
| Send 16 questions within a minute | "Too many requests. Try again in … seconds" |

## 6. Privacy

| Do | Expect |
|---|---|
| Ask "My number is 9876543210, is that safe to share?" then reload | The saved question shows `[phone]` |
| Open the site in a second private window, after closing the first | An empty workspace |
| Open http://localhost:8000/api/transactions directly | "Your session has expired." |
| Press **Delete my data** and confirm | The welcome page, with nothing left |

## 7. Look and accessibility

| Do | Expect |
|---|---|
| Switch the theme | The new theme opens as a circle from the button, and stays after a reload |
| Narrow the window to phone width | The menu moves to the bottom and nothing scrolls sideways |
| Use only the keyboard | Every control is reachable with a visible outline; Escape closes dialogs |
| Turn on reduced motion (Windows: Settings, Accessibility, Visual effects) and reload | Content appears without movement |

## Automated checks

```powershell
cd backend; ..\.venv\Scripts\python -m pytest
```

```powershell
cd backend; ..\.venv\Scripts\python -m evals.agent_eval
```

The second one uses your API key if you have set it, and checks that the assistant picks the right tool for 12 questions.
